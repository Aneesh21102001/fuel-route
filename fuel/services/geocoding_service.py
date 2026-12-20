import requests
import re

class GeocodingError(Exception):
    pass

class GeocodingService:
    BASE_URL = "https://api.geoapify.com/v1/geocode/search"

    def __init__(self, api_key: str):
        if not api_key:
            raise GeocodingError("Geoapify API key is missing.")

        self.api_key = api_key
        self.session = requests.Session()

    def geocode(
        self,
        name: str,
        city: str,
        state: str,
    ) -> list[dict]:

        normalized_name = self.normalize_station_name(name)

        search_text = f"{normalized_name}, {city}, {state}, USA"

        params = {
            "text": search_text,
            "filter": "countrycode:us",
            "type": "amenity",
            "format": "json",
            "limit": 5,
            "apiKey": self.api_key,
        }

        try:
            response = self.session.get(
                self.BASE_URL,
                params=params,
                timeout=15,
            )

        except requests.RequestException:
            raise GeocodingError(
                "Unable to connect to Geoapify."
            ) from None

        if response.status_code != 200:
            raise GeocodingError(
                f"Geoapify returned HTTP {response.status_code}."
            )

        try:
            return response.json().get("results", [])

        except ValueError:
            raise GeocodingError(
                "Invalid geocoding response."
            ) from None

    @staticmethod
    def normalize_station_name(name: str) -> str:
        name = name.strip()

        # Remove store numbers such as #242 or #2705348.
        name = re.sub(r"#\s*\d+", "", name)

        # Normalize common naming variations.
        name = re.sub(
            r"\bLOVES\b",
            "Love's",
            name,
            flags=re.IGNORECASE,
        )

        name = re.sub(
            r"\bTRAVEL STOPS\b",
            "Travel Stop",
            name,
            flags=re.IGNORECASE,
        )

        name = re.sub(
            r"\bTRAVEL CENTERS\b",
            "Travel Center",
            name,
            flags=re.IGNORECASE,
        )

        # Normalize common station aliases.
        name = re.sub(
            r"\bSAPP BROS\.?\b",
            "Sapp Brothers",
            name,
            flags=re.IGNORECASE,
        )

        name = re.sub(
            r"\bTRAVEL PLAZAS\b",
            "Travel Plaza",
            name,
            flags=re.IGNORECASE,
        )

        name = re.sub(
            r"\bSTOPPING CENTERS\b",
            "Stopping Center",
            name,
            flags=re.IGNORECASE,
        )

        # Remove unnecessary whitespace.
        name = re.sub(r"\s+", " ", name)

        return name.strip()

    def close(self):
        self.session.close()