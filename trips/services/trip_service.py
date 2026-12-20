import asyncio
import time
import logging

from decimal import Decimal, ROUND_HALF_UP

from trips.services.fuel_optimizer import FuelOptimizationError

logger = logging.getLogger(__name__)

class TripService:

    def __init__(
        self,
        routing_service,
        discovery_service,
        fuel_optimizer,
        repository,
    ):
        self.routing_service = routing_service
        self.discovery_service = discovery_service
        self.fuel_optimizer = fuel_optimizer
        self.repository = repository

    @staticmethod
    def _money(value):
        return float(
            value.quantize(
                Decimal("0.01"),
                rounding=ROUND_HALF_UP,
            )
        )

    async def _get_starting_fuel_price(self, candidates):

        nearby = [
            station
            for station in candidates
            if station.route_mile <= 25
        ]

        if nearby:
            nearest = min(
                nearby,
                key=lambda station: (
                    station.route_mile
                    + station.distance_from_route_miles
                ),
            )

            return (
                nearest.price_per_gallon,
                f"Nearby station: {nearest.name}",
            )

        average_price = (
            await self.repository.get_average_price()
        )

        if average_price is None:
            raise FuelOptimizationError(
                "Fuel price data is unavailable."
            )

        return (
            Decimal(str(average_price)),
            "Dataset average fuel price",
        )

    async def plan_trip(self, start: str, finish: str):

        started = time.perf_counter()
        timings = {}

        # 1. Routing
        stage_started = time.perf_counter()

        route = await self.routing_service.get_route(
            start,
            finish,
        )

        timings["routing_seconds"] = round(
            time.perf_counter() - stage_started, 4
        )

        # 2. Station discovery
        stage_started = time.perf_counter()

        candidates = await self.discovery_service.find_candidates(
            route
        )

        timings["station_discovery_seconds"] = round(
            time.perf_counter() - stage_started, 4
        )

        # 3. Fuel optimization
        stage_started = time.perf_counter()

        result = await asyncio.to_thread(
            self.fuel_optimizer.optimize,
            route.distance_miles,
            candidates,
        )

        timings["optimization_seconds"] = round(
            time.perf_counter() - stage_started, 4
        )

        # 4. Starting fuel price
        stage_started = time.perf_counter()

        initial_price, price_source = (
            await self._get_starting_fuel_price(candidates)
        )

        timings["pricing_seconds"] = round(
            time.perf_counter() - stage_started, 4
        )

        # 5. Start measuring response construction
        stage_started = time.perf_counter()

        starting_fuel_used = min(
            result.starting_fuel_gallons,
            result.fuel_used_gallons,
        )

        initial_fuel_cost = (
            starting_fuel_used * initial_price
        )

        total_cost = (
            initial_fuel_cost
            + result.refueling_cost_usd
        )

        fuel_stops = []

        for stop in result.fuel_stops:

            station = stop.station

            fuel_stops.append({
                "station_id": station.station_id,
                "name": station.name,
                "address": station.address,
                "city": station.city,
                "state": station.state,
                "latitude": station.latitude,
                "longitude": station.longitude,
                "price_per_gallon": float(
                    station.price_per_gallon
                ),
                "route_mile": round(
                    station.route_mile, 2
                ),
                "distance_from_route_miles": round(
                    station.distance_from_route_miles, 2
                ),
                "arrival_fuel_gallons": float(
                    stop.fuel_on_arrival
                ),
                "gallons_purchased": float(
                    stop.gallons_purchased
                ),
                "departure_fuel_gallons": float(
                    stop.fuel_on_departure
                ),
                "cost_usd": self._money(
                    stop.cost_usd
                ),
            })

        detour_miles = sum(
            2 * stop.station.distance_from_route_miles
            for stop in result.fuel_stops
        )

        map_data = self._build_map(
            route,
            fuel_stops,
        )

        response = {
            "start": route.start.address,
            "finish": route.finish.address,
            "route_distance_miles": round(
                route.distance_miles, 2
            ),
            "estimated_detour_miles": round(
                detour_miles, 2
            ),
            "estimated_total_distance_miles": round(
                route.distance_miles + detour_miles, 2
            ),
            "duration_hours": round(
                route.duration_seconds / 3600, 2
            ),
            "vehicle": {
                "range_miles": 500,
                "miles_per_gallon": 10,
                "tank_capacity_gallons": 50,
            },
            "fuel_summary": {
                "starting_fuel_gallons": float(
                    result.starting_fuel_gallons
                ),
                "total_fuel_used_gallons": float(
                    result.fuel_used_gallons
                ),
                "total_gallons_purchased": float(
                    result.total_gallons_purchased
                ),
                "remaining_fuel_gallons": float(
                    result.remaining_fuel_gallons
                ),
                "starting_fuel_price_per_gallon": float(
                    initial_price
                ),
                "starting_fuel_price_source": price_source,
                "estimated_starting_fuel_cost_usd": (
                    self._money(initial_fuel_cost)
                ),
                "refueling_cost_usd": self._money(
                    result.refueling_cost_usd
                ),
                "estimated_total_fuel_cost_usd": (
                    self._money(total_cost)
                ),
            },
            "candidate_station_count": len(candidates),
            "fuel_stop_count": len(fuel_stops),
            "fuel_stops": fuel_stops,
            "map": map_data,
            "assumptions": [
                "Vehicle starts with a full tank.",
                "Station detours are estimated geometrically.",
                "Only resolved fuel stations are considered.",
                "Route duration excludes refueling stops.",
            ]
        }

        timings["response_build_seconds"] = round(
            time.perf_counter() - stage_started, 4
        )

        total_execution_time = round(
            time.perf_counter() - started, 4
        )

        response["execution_time_seconds"] = (
            total_execution_time
        )

        response["performance"] = timings

        logger.info(
            "Trip planned | distance=%.2f miles | "
            "candidates=%d | stops=%d | "
            "execution=%.4fs | timings=%s",
            route.distance_miles,
            len(candidates),
            len(fuel_stops),
            total_execution_time,
            timings,
        )

        return response

    @staticmethod
    def _build_map(route, fuel_stops):

        features = [
            {
                "type": "Feature",
                "geometry": route.geometry,
                "properties": {
                    "type": "route",
                },
            }
        ]

        for kind, location in [
            ("start", route.start),
            ("finish", route.finish),
        ]:
            features.append({
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [
                        location.longitude,
                        location.latitude,
                    ],
                },
                "properties": {
                    "type": kind,
                    "name": location.address,
                },
            })

        for station in fuel_stops:
            features.append({
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [
                        station["longitude"],
                        station["latitude"],
                    ],
                },
                "properties": {
                    **station,
                    "type": "fuel_stop",
                },
            })

        return {
            "type": "FeatureCollection",
            "features": features,
        }