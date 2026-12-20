from dataclasses import dataclass
from decimal import Decimal, ROUND_CEILING

from trips.services.station_discovery_service import StationCandidate

class FuelOptimizationError(Exception):
    pass

@dataclass(frozen=True)
class FuelStop:
    station: StationCandidate
    gallons_purchased: Decimal
    fuel_on_arrival: Decimal
    fuel_on_departure: Decimal
    cost_usd: Decimal

@dataclass(frozen=True)
class OptimizationResult:
    fuel_stops: tuple[FuelStop, ...]
    starting_fuel_gallons: Decimal
    total_gallons_purchased: Decimal
    fuel_used_gallons: Decimal
    remaining_fuel_gallons: Decimal
    refueling_cost_usd: Decimal

class FuelOptimizer:
    MPG = Decimal("10")
    TANK_CAPACITY = Decimal("50")
    FUEL_INCREMENT = Decimal("0.01")

    CAPACITY_UNITS = int(TANK_CAPACITY / FUEL_INCREMENT)

    def _fuel_units(self, miles: float) -> int:
        gallons = Decimal(str(miles)) / self.MPG

        return int(
            (gallons / self.FUEL_INCREMENT)
            .to_integral_value(
                rounding=ROUND_CEILING
            )
        )

    def _gallons(self, units: int) -> Decimal:
        return Decimal(units) * self.FUEL_INCREMENT

    def _travel(self, states, required_units):

        next_states = [None] * (self.CAPACITY_UNITS + 1)

        for fuel in range(
            required_units,
            self.CAPACITY_UNITS + 1,
        ):
            if states[fuel] is not None:
                next_states[fuel - required_units] = states[fuel]

        return next_states

    def _process_station(self, states, station):

        next_states = states.copy()

        detour_units = self._fuel_units(
            station.distance_from_route_miles
        )

        if detour_units > self.CAPACITY_UNITS:
            return next_states

        unit_price = (
            station.price_per_gallon
            * self.FUEL_INCREMENT
        )

        best_value = None
        best_fuel = None
        cursor = detour_units

        max_return_fuel = (
            self.CAPACITY_UNITS - detour_units
        )

        for return_fuel in range(max_return_fuel + 1):

            max_arrival_fuel = min(
                self.CAPACITY_UNITS,
                return_fuel + 2 * detour_units - 1,
            )

            while cursor <= max_arrival_fuel:

                state = states[cursor]

                if state is not None:
                    cost, _ = state

                    value = cost - cursor * unit_price

                    if best_value is None or value < best_value:
                        best_value = value
                        best_fuel = cursor

                cursor += 1

            if best_fuel is None:
                continue

            purchased_units = (
                return_fuel
                + 2 * detour_units
                - best_fuel
            )

            if purchased_units <= 0:
                continue

            previous_cost, previous_stops = states[best_fuel]

            purchase_cost = purchased_units * unit_price

            new_total_cost = (
                previous_cost + purchase_cost
            )

            current = next_states[return_fuel]

            if current is None or new_total_cost < current[0]:

                stop = FuelStop(
                    station=station,
                    gallons_purchased=self._gallons(
                        purchased_units
                    ),
                    fuel_on_arrival=self._gallons(
                        best_fuel - detour_units
                    ),
                    fuel_on_departure=self._gallons(
                        return_fuel + detour_units
                    ),
                    cost_usd=purchase_cost,
                )

                next_states[return_fuel] = (
                    new_total_cost,
                    previous_stops + (stop,),
                )

        return next_states

    def optimize(
        self,
        distance_miles: float,
        candidates: list[StationCandidate],
    ) -> OptimizationResult:

        # Validate input before any calculations.
        if distance_miles < 0:
            raise ValueError(
                "Route distance cannot be negative."
            )

        # Short-distance optimization.
        # A full tank is sufficient for journeys up to 500 miles.
        if distance_miles <= float(
            self.TANK_CAPACITY * self.MPG
        ):
            fuel_used = self._gallons(
                self._fuel_units(distance_miles)
            )

            return OptimizationResult(
                fuel_stops=(),
                starting_fuel_gallons=self.TANK_CAPACITY,
                total_gallons_purchased=Decimal("0"),
                fuel_used_gallons=fuel_used,
                remaining_fuel_gallons=(
                    self.TANK_CAPACITY - fuel_used
                ),
                refueling_cost_usd=Decimal("0"),
            )

        # Filter and sort valid candidate stations.
        stations = sorted(
            (
                station
                for station in candidates
                if 0 <= station.route_mile <= distance_miles
                and station.price_per_gallon > 0
                and station.distance_from_route_miles >= 0
            ),
            key=lambda station: station.route_mile,
        )

        # Initialize dynamic programming states.
        states = [None] * (self.CAPACITY_UNITS + 1)

        # Vehicle starts with a full tank.
        states[self.CAPACITY_UNITS] = (
            Decimal("0"),
            (),
        )

        previous_mile = 0.0

        for station in stations:

            segment_distance = (
                station.route_mile - previous_mile
            )

            states = self._travel(
                states,
                self._fuel_units(segment_distance),
            )

            if all(state is None for state in states):
                raise FuelOptimizationError(
                    "Insufficient fuel station coverage."
                )

            states = self._process_station(
                states,
                station,
            )

            previous_mile = station.route_mile

        # Travel from the final candidate to the destination.
        remaining_distance = (
            distance_miles - previous_mile
        )

        states = self._travel(
            states,
            self._fuel_units(remaining_distance),
        )

        # Find feasible destination states.
        feasible = [
            (fuel, state)
            for fuel, state in enumerate(states)
            if state is not None
        ]

        if not feasible:
            raise FuelOptimizationError(
                "Destination cannot be reached within "
                "the vehicle's fuel range using available stations."
            )

        # Minimize refueling cost, then remaining fuel.
        remaining_units, best_state = min(
            feasible,
            key=lambda item: (
                item[1][0],
                item[0],
            ),
        )

        total_cost, stops = best_state

        total_purchased = sum(
            (stop.gallons_purchased for stop in stops),
            Decimal("0"),
        )

        remaining_fuel = self._gallons(
            remaining_units
        )

        fuel_used = (
            self.TANK_CAPACITY
            + total_purchased
            - remaining_fuel
        )

        return OptimizationResult(
            fuel_stops=stops,
            starting_fuel_gallons=self.TANK_CAPACITY,
            total_gallons_purchased=total_purchased,
            fuel_used_gallons=fuel_used,
            remaining_fuel_gallons=remaining_fuel,
            refueling_cost_usd=total_cost,
        )