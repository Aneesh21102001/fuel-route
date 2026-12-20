import csv

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from statistics import median

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from fuel.models import FuelStation

class Command(BaseCommand):
    help = "Import US fuel station prices from a CSV file"

    US_STATES = frozenset("""
        AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA
        KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ
        NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT
        VA WA WV WI WY DC
    """.split())

    def add_arguments(self, parser):
        parser.add_argument(
            "file_path",
            type=str,
            help="Path to the fuel prices CSV file",
        )

    def handle(self, *args, **options):
        file_path = Path(options["file_path"])

        if not file_path.is_file():
            raise CommandError(f"File not found: {file_path}")

        stations = {}
        station_prices = defaultdict(set)

        total_rows = 0
        skipped_rows = 0

        with file_path.open(
            encoding="utf-8-sig",
            newline="",
        ) as csv_file:

            reader = csv.DictReader(csv_file)

            for row in reader:
                total_rows += 1

                state = row["State"].strip().upper()

                if state not in self.US_STATES:
                    skipped_rows += 1
                    continue

                opis_id = int(row["OPIS Truckstop ID"])
                price = Decimal(row["Retail Price"])

                if opis_id not in stations:
                    stations[opis_id] = FuelStation(
                        opis_id=opis_id,
                        name=row["Truckstop Name"].strip(),
                        address=row["Address"].strip(),
                        city=row["City"].strip(),
                        state=state,
                        rack_id=int(row["Rack ID"]),
                    )

                station_prices[opis_id].add(price)

        for opis_id, station in stations.items():
            station.retail_price = median(
                station_prices[opis_id]
            ).quantize(
                Decimal("0.00000001"),
                rounding=ROUND_HALF_UP,
            )

        with transaction.atomic():
            FuelStation.objects.bulk_create(
                list(stations.values()),
                batch_size=500,
                update_conflicts=True,
                unique_fields=["opis_id"],
                update_fields=[
                    "name",
                    "address",
                    "city",
                    "state",
                    "rack_id",
                    "retail_price",
                ],
            )

        conflicting_prices = sum(
            len(prices) > 1
            for prices in station_prices.values()
        )

        self.stdout.write(
            self.style.SUCCESS(
                "Fuel station import completed successfully."
            )
        )

        self.stdout.write(f"Total rows: {total_rows}")
        self.stdout.write(f"Skipped rows: {skipped_rows}")
        self.stdout.write(f"Unique US stations: {len(stations)}")
        self.stdout.write(
            f"Stations with conflicting prices: {conflicting_prices}"
        )