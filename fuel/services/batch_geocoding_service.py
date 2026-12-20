import time
import requests
from fuel.services.geocoding_service import (
    GeocodingService,
    GeocodingError,
)

class BatchGeocodingService(GeocodingService):
    BATCH_URL = "https://api.geoapify.com/v1/batch"

    def _request(self, method, **kwargs):
        try:
            response = self.session.request(
                method,
                self.BATCH_URL,
                timeout=30,
                **kwargs,
            )
        except requests.RequestException:
            raise GeocodingError(
                "Batch geocoding request failed."
            ) from None

        if response.status_code not in (200, 202):
            raise GeocodingError(
                f"Batch API returned HTTP {response.status_code}."
            )

        try:
            return response.status_code, response.json()
        except ValueError:
            raise GeocodingError(
                "Invalid batch response."
            ) from None

    def _build_station_params(
    self,
    station,
    strategy,
    original_names=False,
    ):
        name = (
            station.name
            if original_names
            else self.normalize_station_name(station.name)
        )

        if strategy == "structured":

            return {
                "name": name,
                "city": station.city,
                "state": station.state,
            }

        if strategy == "freeform":

            return {
                "text": (
                    f"{name}, "
                    f"{station.city}, "
                    f"{station.state}, USA"
                ),
                "type": "amenity",
            }

        if strategy == "address":

            return {
                "text": (
                    f"{name}, "
                    f"{station.address}, "
                    f"{station.city}, "
                    f"{station.state}, USA"
                ),
                "type": "amenity",
            }

        raise GeocodingError(
            f"Unsupported geocoding strategy: {strategy}"
        )

    def submit(
        self,
        stations,
        original_names=False,
        strategy="structured",
    ):
        inputs = []

        for station in stations:

            inputs.append({
                "id": str(station.opis_id),
                "params": self._build_station_params(
                    station,
                    strategy,
                    original_names,
                ),
            })

        payload = {
            "api": "/v1/geocode/search",
            "priority": 0.5,
            "params": {
                "filter": "countrycode:us",
                "bias": "countrycode:us",
                "format": "json",
                "limit": 5,
            },
            "inputs": inputs,
        }

        return self._request(
            "POST",
            params={"apiKey": self.api_key},
            json=payload,
        )

    def wait_for_results(self, job_id):
        for _ in range(120):

            status, data = self._request(
                "GET",
                params={
                    "id": job_id,
                    "apiKey": self.api_key,
                },
            )

            if status == 200:
                return data.get("results", [])

            time.sleep(60)

        raise GeocodingError(
            f"Batch job is still pending. Job ID: {job_id}"
        )