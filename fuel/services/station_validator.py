import math
import re

from fuel.services.geocoding_service import GeocodingService

class StationValidator:

    MIN_CONFIDENCE = 0.8
    DUPLICATE_DISTANCE_METERS = 75

    @staticmethod
    def canonical_name(name):
        normalized = GeocodingService.normalize_station_name(
            name or ""
        ).casefold()

        aliases = {
            "sapp bros": "sapp brothers",
            "mr. fuel travel center": "mr fuel",
            "mr fuel travel center": "mr fuel",
        }

        for original, replacement in aliases.items():
            normalized = normalized.replace(
                original,
                replacement,
            )

        return re.sub(r"[^a-z0-9]", "", normalized)

    @staticmethod
    def normalize_city(city):
        return " ".join(
            (city or "").casefold().split()
        )

    @staticmethod
    def distance_meters(lat1, lon1, lat2, lon2):
        """Calculate geographic distance using Haversine."""

        earth_radius = 6371000

        lat1, lon1, lat2, lon2 = map(
            math.radians,
            [lat1, lon1, lat2, lon2],
        )

        delta_lat = lat2 - lat1
        delta_lon = lon2 - lon1

        a = (
            math.sin(delta_lat / 2) ** 2
            + math.cos(lat1)
            * math.cos(lat2)
            * math.sin(delta_lon / 2) ** 2
        )

        return (
            2
            * earth_radius
            * math.asin(math.sqrt(min(1.0, a)))
        )

    def get_candidate_name(self, result):

        name = result.get("name")

        if name:
            return self.canonical_name(name)

        # Some provider results contain the station
        # name only in the formatted address.
        formatted = result.get("formatted") or ""

        first_segment = formatted.split(",")[0].strip()

        # Remove a leading street/building number.
        first_segment = re.sub(
            r"^\d+[A-Za-z]?\s+",
            "",
            first_segment,
        )

        return self.canonical_name(first_segment)

    def select_match(self, station, results):

        expected_name = self.canonical_name(station.name)

        expected_city = self.normalize_city(station.city)

        expected_state = (
            station.state.strip().upper()
        )

        candidates = []

        if not expected_name:
            return None

        for result in results:

            # 1. Must be an amenity.
            if result.get("result_type") != "amenity":
                continue

            # 2. Must be within the USA.
            if (
                result.get("country_code") or ""
            ).lower() != "us":
                continue

            # 3. Must match the expected state.
            if (
                result.get("state_code") or ""
            ).upper() != expected_state:
                continue

            # 4. Must match the expected city.
            if self.normalize_city(
                result.get("city")
            ) != expected_city:
                continue

            # 5. Validate station identity.
            matched_name = self.get_candidate_name(
                result
            )

            if (
                not matched_name
                or matched_name != expected_name
            ):
                continue

            # 6. Validate coordinates.
            latitude = result.get("lat")
            longitude = result.get("lon")

            if not isinstance(latitude, (int, float)):
                continue

            if not isinstance(longitude, (int, float)):
                continue

            if not (-90 <= latitude <= 90):
                continue

            if not (-180 <= longitude <= 180):
                continue

            confidence = (
                (result.get("rank") or {}).get(
                    "confidence", 0
                ) or 0
            )

            candidates.append((
                latitude,
                longitude,
                confidence,
            ))

        if not candidates:
            return None

        # Select the highest-confidence candidate.
        best = max(
            candidates,
            key=lambda candidate: candidate[2],
        )

        if best[2] < self.MIN_CONFIDENCE:
            return None

        # Reject matches representing distinct locations.
        for candidate in candidates:

            distance = self.distance_meters(
                best[0],
                best[1],
                candidate[0],
                candidate[1],
            )

            if distance > self.DUPLICATE_DISTANCE_METERS:
                return None

        return best