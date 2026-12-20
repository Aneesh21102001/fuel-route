import random
import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from fuel.models import FuelStation
from fuel.services.geocoding_service import (
    GeocodingService,
    GeocodingError,
)

class Command(BaseCommand):
    help = "Test geocoding accuracy for fuel stations"

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=10,
        )

    def handle(self, *args, **options):
        limit = options["limit"]

        if not 1 <= limit <= 50:
            raise CommandError("Limit must be between 1 and 50.")

        if not settings.GEOAPIFY_API_KEY:
            raise CommandError("GEOAPIFY_API_KEY is missing.")

        service = GeocodingService(
            api_key=settings.GEOAPIFY_API_KEY
        )

        stations = list(
            FuelStation.objects.order_by("opis_id")
        )

        samples = random.Random(42).sample(
            stations,
            min(limit, len(stations)),
        )

        matched = 0
        unmatched = 0

        try:
            for station in samples:
                self.stdout.write(
                    f"\nStation: {station.name}"
                )

                self.stdout.write(
                    f"Address: {station.address}, "
                    f"{station.city}, {station.state}"
                )

                results = service.geocode(
                    name=station.name,
                    city=station.city,
                    state=station.state,
                )

                if not results:
                    unmatched += 1

                    self.stdout.write(
                        self.style.WARNING("No results found.")
                    )

                else:
                    matched += 1

                    for result in results:
                        confidence = result.get(
                            "rank", {}
                        ).get("confidence", 0)

                        self.stdout.write(
                            f"Matched name: {result.get('name')}"
                        )

                        self.stdout.write(
                            f"Matched city: {result.get('city')}"
                        )

                        self.stdout.write(
                            f"Matched state: {result.get('state_code')}"
                        )

                        self.stdout.write(
                            f"Result: {result.get('formatted')}"
                        )

                        self.stdout.write(
                            f"Coordinates: "
                            f"{result.get('lat')}, "
                            f"{result.get('lon')}"
                        )

                        self.stdout.write(
                            f"Type: {result.get('result_type')}"
                        )

                        self.stdout.write(
                            f"Confidence: {confidence}"
                        )

                time.sleep(0.5)

        except GeocodingError as error:
            raise CommandError(str(error)) from None

        finally:
            service.close()

        self.stdout.write("\n--- Geocoding Summary ---")
        self.stdout.write(f"Processed: {len(samples)}")
        self.stdout.write(f"Results returned: {matched}")
        self.stdout.write(f"No results: {unmatched}")