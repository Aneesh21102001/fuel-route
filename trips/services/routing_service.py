import asyncio
from dataclasses import dataclass
import httpx
import logging
import hashlib
import json

from django.core.cache import cache

logger = logging.getLogger(__name__)

class RoutingError(Exception):
    pass

class LocationError(RoutingError):
    pass

@dataclass(frozen=True)
class GeoPoint:
    latitude: float
    longitude: float
    address: str

@dataclass(frozen=True)
class RouteResult:
    start: GeoPoint
    finish: GeoPoint
    distance_miles: float
    duration_seconds: float
    geometry: dict

class RoutingService:
    BASE_URL = "https://api.geoapify.com/v1"

    GEOCODING_CACHE_TTL = 86400
    ROUTING_CACHE_TTL = 86400

    @staticmethod
    def _cache_key(namespace: str, *values: str) -> str:

        normalized_values = [
            " ".join(value.strip().casefold().split())
            for value in values
        ]

        payload = json.dumps(normalized_values)

        digest = hashlib.sha256(
            payload.encode("utf-8")
        ).hexdigest()

        return f"fuelroute:v1:{namespace}:{digest}"

    def __init__(self, api_key: str):
        if not api_key:
            raise RoutingError("API key is missing.")

        self.api_key = api_key

    async def _request(self, client, endpoint, params):
        try:
            response = await client.get(
                f"{self.BASE_URL}/{endpoint}",
                params={
                    **params,
                    "apiKey": self.api_key,
                },
            )

        except httpx.RequestError:
            raise RoutingError(
                "Unable to connect to the routing provider."
            ) from None

        if response.status_code != 200:
            raise RoutingError(
                f"Routing provider returned HTTP "
                f"{response.status_code}."
            )

        try:
            return response.json()

        except ValueError:
            raise RoutingError(
                "Invalid routing provider response."
            ) from None

    async def _geocode_uncached(self, client, location: str) -> GeoPoint:
        location = location.strip()

        if not location:
            raise LocationError("Location cannot be empty.")

        params = {
            "text": location,
            "filter": "countrycode:us",
            "bias": "countrycode:us",
            "format": "json",
            "lang": "en",
            "limit": 5,
        }

        # Handle standalone city names.
        if "," not in location and not any(
            char.isdigit() for char in location
        ):
            params["type"] = "city"

        data = await self._request(
            client,
            "geocode/search",
            params,
        )

        results = data.get("results", [])

        if not results:
            raise LocationError(
                f"Unable to locate '{location}' within the USA."
            )

        # Keep only valid, sufficiently specific US locations.
        candidates = [
            result
            for result in results
            if result.get("country_code") == "us"
            and result.get("result_type") not in (
                "country",
                "state",
                "county",
            )
            and result.get("lat") is not None
            and result.get("lon") is not None
        ]

        if not candidates:
            raise LocationError(
                f"Please provide a city or a more specific "
                f"address for '{location}'."
            )

        # Normalize the input for case-insensitive matching.
        normalized_location = " ".join(
            location.casefold().split()
        )

        # Prefer exact city-name matches.
        exact_city_matches = [
            result
            for result in candidates
            if result.get("result_type") == "city"
            and normalized_location in (
                " ".join(
                    (result.get("city") or "")
                    .casefold().split()
                ),
                " ".join(
                    (result.get("name") or "")
                    .casefold().split()
                ),
            )
        ]

        if exact_city_matches:
            # Preserve the provider's relevance ordering.
            result = exact_city_matches[0]

        else:
            # For detailed addresses, retain confidence validation.
            confident_matches = [
                candidate
                for candidate in candidates
                if candidate.get("rank", {}).get(
                    "confidence", 0
                ) >= 0.5
            ]

            if not confident_matches:
                raise LocationError(
                    f"Unable to confidently identify '{location}'. "
                    "Try a more specific location."
                )

            result = confident_matches[0]

        logger.debug(
            "Geocoded location '%s' to '%s' (confidence=%s)",
            location,
            result.get("formatted"),
            result.get("rank", {}).get("confidence"),
        )

        return GeoPoint(
            latitude=result["lat"],
            longitude=result["lon"],
            address=result["formatted"],
        )

    async def geocode(
    self, client, location: str
    ) -> GeoPoint:

        key = self._cache_key("geocode", location)

        cached_point = await cache.aget(key)

        if cached_point is not None:

            logger.info("Geocoding cache hit")

            return cached_point

        logger.info("Geocoding cache miss")

        point = await self._geocode_uncached(
            client,
            location,
        )

        await cache.aset(
            key,
            point,
            timeout=self.GEOCODING_CACHE_TTL,
        )

        return point

    async def _get_route_uncached(
        self,
        start: str,
        finish: str,
    ) -> RouteResult:

        async with httpx.AsyncClient(timeout=30.0) as client:

            start_point, finish_point = await asyncio.gather(
                self.geocode(client, start),
                self.geocode(client, finish),
            )

            waypoints = (
                f"{start_point.latitude},"
                f"{start_point.longitude}|"
                f"{finish_point.latitude},"
                f"{finish_point.longitude}"
            )

            data = await self._request(
                client,
                "routing",
                {
                    "waypoints": waypoints,
                    "mode": "drive",
                    "units": "imperial",
                    "format": "geojson",
                },
            )

            features = data.get("features", [])

            if not features:
                raise RoutingError("No driving route found.")

            route = features[0]
            properties = route["properties"]

            return RouteResult(
                start=start_point,
                finish=finish_point,
                distance_miles=properties["distance"],
                duration_seconds=properties["time"],
                geometry=route["geometry"],
            )

    async def get_route(
    self,
    start: str,
    finish: str,
    ) -> RouteResult:

        key = self._cache_key(
            "route",
            start,
            finish,
        )

        cached_route = await cache.aget(key)

        if cached_route is not None:

            logger.info("Routing cache hit")

            return cached_route

        logger.info("Routing cache miss")

        route = await self._get_route_uncached(
            start,
            finish,
        )

        await cache.aset(
            key,
            route,
            timeout=self.ROUTING_CACHE_TTL,
        )

        return route