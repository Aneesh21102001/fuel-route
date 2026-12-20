from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from fuel.models import FuelStation
from fuel.services.batch_geocoding_service import (
    BatchGeocodingService,
)
from fuel.services.geocoding_service import GeocodingError
from fuel.services.station_validator import StationValidator

class Command(BaseCommand):
    help = "Batch geocode unresolved fuel stations"

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100)
        parser.add_argument("--offset", type=int, default=0)
        parser.add_argument("--job-id", type=str)
        parser.add_argument("--original", action="store_true")
        parser.add_argument(
            "--inspect",
            action="store_true",
            help="Inspect existing batch results without saving coordinates.",
        )
        parser.add_argument(
            "--strategy",
            choices=[
                "structured",
                "freeform",
                "address",
            ],
            default="structured",
            help="Geocoding search strategy.",
        )

    def handle(self, *args, **options):
        limit = options["limit"]
        offset = options["offset"]

        if options["inspect"] and not options["job_id"]:
            raise CommandError(
                "--inspect requires an existing --job-id."
            )

        if not 1 <= limit <= 1000 or offset < 0:
            raise CommandError("Invalid limit or offset.")

        if not settings.GEOAPIFY_API_KEY:
            raise CommandError("Geoapify API key is missing.")

        records = list(
            FuelStation.objects.order_by("opis_id")[
                offset:offset + limit
            ]
        )

        stations = {
            str(station.opis_id): station
            for station in records
            if station.latitude is None
            or station.longitude is None
        }

        if not stations:
            self.stdout.write("No unresolved stations in this batch.")
            return

        service = BatchGeocodingService(
            settings.GEOAPIFY_API_KEY
        )

        validator = StationValidator()

        try:
            if options["job_id"]:
                results = service.wait_for_results(
                    options["job_id"]
                )

            else:
                self.stdout.write(
                    f"Submitting {len(stations)} stations..."
                )

                self.stdout.write(
                    f"Strategy: {options['strategy']}"
                )

                status, data = service.submit(
                    list(stations.values()),
                    original_names=options["original"],
                    strategy=options["strategy"],
                )

                if status == 202:
                    job_id = data["id"]

                    self.stdout.write(f"Job ID: {job_id}")
                    self.stdout.write("Waiting for results...")

                    results = service.wait_for_results(job_id)

                else:
                    results = data.get("results", [])

            if options["inspect"]:

                inspected = 0

                for entry in results:

                    station = stations.get(
                        str(entry.get("id"))
                    )

                    if station is None:
                        continue

                    payload = entry.get("result") or {}

                    candidates = payload.get("results", [])

                    if "features" in payload:
                        candidates = [
                            feature.get("properties", {})
                            for feature in payload["features"]
                        ]

                    self.stdout.write(
                        f"\nStation: {station.name}"
                    )

                    self.stdout.write(
                        f"Address: {station.address}, "
                        f"{station.city}, {station.state}"
                    )

                    self.stdout.write(
                        f"Candidates returned: {len(candidates)}"
                    )

                    for candidate in candidates[:3]:

                        self.stdout.write(str({
                            "name": candidate.get("name"),
                            "formatted": candidate.get("formatted"),
                            "city": candidate.get("city"),
                            "state": candidate.get("state"),
                            "type": candidate.get("result_type"),
                            "confidence": candidate.get(
                                "rank", {}
                            ).get("confidence"),
                            "match_type": candidate.get(
                                "rank", {}
                            ).get("match_type"),
                        }))

                    match = validator.select_match(
                        station,
                        candidates,
                    )

                    self.stdout.write(
                        f"Validator accepted: {match is not None}"
                    )

                    inspected += 1

                    if inspected >= 10:
                        break

                return

            updated = []

            for entry in results:
                station = stations.get(str(entry.get("id")))

                if station is None:
                    continue

                payload = entry.get("result") or {}

                candidates = payload.get("results", [])

                # Support GeoJSON responses as well.
                if "features" in payload:
                    candidates = [
                        feature.get("properties", {})
                        for feature in payload["features"]
                    ]

                match = validator.select_match(
                    station,
                    candidates,
                )

                if match is None:
                    continue

                latitude, longitude, confidence = match

                station.latitude = latitude
                station.longitude = longitude

                updated.append(station)

            with transaction.atomic():
                FuelStation.objects.bulk_update(
                    updated,
                    ["latitude", "longitude"],
                    batch_size=500,
                )

            self.stdout.write(
                self.style.SUCCESS("Batch processing completed.")
            )

            self.stdout.write(f"Submitted: {len(stations)}")
            self.stdout.write(f"Resolved: {len(updated)}")
            self.stdout.write(
                f"Unresolved: {len(stations) - len(updated)}"
            )
            self.stdout.write(f"Next offset: {offset + limit}")

        except GeocodingError as error:
            raise CommandError(str(error)) from None

        finally:
            service.close()