import json
import logging

from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from fuel.repositories import FuelStationRepository

from trips.services.routing_service import (
    RoutingService,
    RoutingError,
    LocationError,
)
from trips.services.station_discovery_service import (
    StationDiscoveryService,
)
from trips.services.fuel_optimizer import (
    FuelOptimizer,
    FuelOptimizationError,
)
from trips.services.trip_service import TripService

logger = logging.getLogger(__name__)

@csrf_exempt
async def optimize_trip(request):

    if request.method != "POST":
        return JsonResponse(
            {"error": "Only POST requests are supported."},
            status=405,
            headers={"Allow": "POST"},
        )

    try:
        payload = json.loads(request.body)

    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse(
            {"error": "Invalid JSON request body."},
            status=400,
        )

    if not isinstance(payload, dict):
        return JsonResponse(
            {"error": "Expected a JSON object."},
            status=400,
        )

    start = payload.get("start")
    finish = payload.get("finish")

    if (
        not isinstance(start, str)
        or not isinstance(finish, str)
        or not start.strip()
        or not finish.strip()
    ):
        return JsonResponse(
            {"error": "Start and finish locations are required."},
            status=400,
        )

    try:
        repository = FuelStationRepository()

        service = TripService(
            routing_service=RoutingService(
                settings.GEOAPIFY_API_KEY
            ),
            discovery_service=StationDiscoveryService(
                repository
            ),
            fuel_optimizer=FuelOptimizer(),
            repository=repository,
        )

        result = await service.plan_trip(
            start.strip(),
            finish.strip(),
        )

        return JsonResponse(result)

    except LocationError as error:
        return JsonResponse(
            {"error": str(error)},
            status=400,
        )

    except FuelOptimizationError as error:
        return JsonResponse(
            {"error": str(error)},
            status=422,
        )

    except RoutingError as error:
        logger.warning("Routing error: %s", error)

        return JsonResponse(
            {"error": str(error)},
            status=502,
        )

    except Exception:
        logger.exception("Unexpected trip planning error")

        return JsonResponse(
            {"error": "An unexpected error occurred."},
            status=500,
        )