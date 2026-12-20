import asyncio

from dataclasses import dataclass
from decimal import Decimal

from pyproj import Transformer
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree

from fuel.repositories import FuelStationRepository
from trips.services.routing_service import RouteResult

@dataclass(frozen=True)
class StationCandidate:
    station_id: int
    name: str
    address: str
    city: str
    state: str
    latitude: float
    longitude: float
    price_per_gallon: Decimal
    route_mile: float
    distance_from_route_miles: float

class StationDiscoveryService:
    METERS_PER_MILE = 1609.344

    def __init__(self, repository: FuelStationRepository):
        self.repository = repository

        self.transformer = Transformer.from_crs(
            "EPSG:4326",
            "EPSG:5070",
            always_xy=True,
        )

    async def find_candidates(
        self,
        route: RouteResult,
        corridor_miles: float = 5.0,
    ) -> list[StationCandidate]:

        if corridor_miles <= 0:
            raise ValueError("Corridor must be positive.")

        stations = await self.repository.get_resolved_stations()

        return await asyncio.to_thread(
            self._search,
            route,
            stations,
            corridor_miles,
        )

    def _build_route_segments(self, geometry):

        geometry_type = geometry["type"]

        if geometry_type == "LineString":
            lines = [geometry["coordinates"]]

        elif geometry_type == "MultiLineString":
            lines = geometry["coordinates"]

        else:
            raise ValueError(
                f"Unsupported geometry: {geometry_type}"
            )

        segments = []
        cumulative_distances = []

        total_length = 0.0

        for line in lines:
            projected = [
                self.transformer.transform(lon, lat)
                for lon, lat in line
            ]

            for start, finish in zip(
                projected,
                projected[1:],
            ):
                segment = LineString([start, finish])

                if segment.length == 0:
                    continue

                cumulative_distances.append(total_length)
                segments.append(segment)

                total_length += segment.length

        return segments, cumulative_distances, total_length

    def _search(self, route, stations, corridor_miles):

        segments, offsets, total_length = (
            self._build_route_segments(route.geometry)
        )

        if not segments or total_length == 0:
            return []

        tree = STRtree(segments)

        corridor_meters = (
            corridor_miles * self.METERS_PER_MILE
        )

        candidates = []

        for station in stations:

            x, y = self.transformer.transform(
                station.longitude,
                station.latitude,
            )

            point = Point(x, y)

            segment_index = int(tree.nearest(point))

            nearest_segment = segments[segment_index]

            distance_from_route = nearest_segment.distance(
                point
            )

            if distance_from_route > corridor_meters:
                continue

            distance_along_segment = nearest_segment.project(
                point
            )

            distance_along_route = (
                offsets[segment_index]
                + distance_along_segment
            )

            # Scale geometry distance to the routing API's
            # reported driving distance.
            route_mile = (
                distance_along_route
                / total_length
                * route.distance_miles
            )

            candidates.append(
                StationCandidate(
                    station_id=station.opis_id,
                    name=station.name,
                    address=station.address,
                    city=station.city,
                    state=station.state,
                    latitude=station.latitude,
                    longitude=station.longitude,
                    price_per_gallon=station.retail_price,
                    route_mile=route_mile,
                    distance_from_route_miles=(
                        distance_from_route
                        / self.METERS_PER_MILE
                    ),
                )
            )

        return sorted(
            candidates,
            key=lambda station: station.route_mile,
        )