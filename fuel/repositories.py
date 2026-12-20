from fuel.models import FuelStation
from django.db.models import Avg

class FuelStationRepository:

    async def get_resolved_stations(self):
        queryset = FuelStation.objects.filter(
            latitude__isnull=False,
            longitude__isnull=False,
        )

        return [
            station
            async for station in queryset
        ]

    async def get_average_price(self):
        result = await FuelStation.objects.aaggregate(
            average_price=Avg("retail_price")
        )

        return result["average_price"]