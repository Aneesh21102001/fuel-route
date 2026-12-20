from decimal import Decimal
import json
from unittest.mock import AsyncMock, patch

from django.core.cache import cache

from trips.services.routing_service import (
    RoutingService,
    GeoPoint,
)

from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from trips.services.fuel_optimizer import (
    FuelOptimizer,
    FuelOptimizationError,
)
from trips.services.station_discovery_service import (
    StationCandidate,
)
from trips.services.routing_service import (
    RoutingError,
    LocationError,
)

class FuelOptimizerTests(SimpleTestCase):

    def setUp(self):
        self.optimizer = FuelOptimizer()

    @staticmethod
    def create_station(
        station_id,
        mile,
        price,
        detour=0,
    ):
        return StationCandidate(
            station_id=station_id,
            name=f"Test Station {station_id}",
            address="Test Address",
            city="Test City",
            state="TX",
            latitude=30.0,
            longitude=-97.0,
            price_per_gallon=Decimal(str(price)),
            route_mile=float(mile),
            distance_from_route_miles=float(detour),
        )

    def test_zero_distance(self):

        result = self.optimizer.optimize(
            distance_miles=0,
            candidates=[],
        )

        self.assertEqual(result.fuel_stops, ())
        self.assertEqual(
            result.remaining_fuel_gallons,
            Decimal("50"),
        )
        self.assertEqual(
            result.fuel_used_gallons,
            Decimal("0"),
        )

    def test_short_trip_requires_no_refueling(self):

        result = self.optimizer.optimize(
            distance_miles=100,
            candidates=[],
        )

        self.assertEqual(result.fuel_stops, ())
        self.assertEqual(
            result.fuel_used_gallons,
            Decimal("10"),
        )
        self.assertEqual(
            result.remaining_fuel_gallons,
            Decimal("40"),
        )
        self.assertEqual(
            result.refueling_cost_usd,
            Decimal("0"),
        )

    def test_exact_maximum_range(self):

        stations = [
            self.create_station(
                station_id=1,
                mile=100.05,
                price=3,
            ),
        ]

        result = self.optimizer.optimize(
            distance_miles=500,
            candidates=stations,
        )

        self.assertEqual(result.fuel_stops, ())
        self.assertEqual(
            result.remaining_fuel_gallons,
            Decimal("0"),
        )
        self.assertEqual(
            result.fuel_used_gallons,
            Decimal("50"),
        )

    def test_single_refueling_stop(self):

        stations = [
            self.create_station(1, 400, 3),
        ]

        result = self.optimizer.optimize(
            distance_miles=600,
            candidates=stations,
        )

        self.assertEqual(len(result.fuel_stops), 1)

        self.assertEqual(
            result.total_gallons_purchased,
            Decimal("10"),
        )

        self.assertEqual(
            result.refueling_cost_usd,
            Decimal("30"),
        )

        self.assertEqual(
            result.fuel_used_gallons,
            Decimal("60"),
        )

    def test_prefers_cheaper_reachable_station(self):

        stations = [
            self.create_station(1, 250, 4),
            self.create_station(2, 400, 3),
        ]

        result = self.optimizer.optimize(
            distance_miles=600,
            candidates=stations,
        )

        self.assertEqual(len(result.fuel_stops), 1)

        self.assertEqual(
            result.fuel_stops[0].station.station_id,
            2,
        )

        self.assertEqual(
            result.refueling_cost_usd,
            Decimal("30"),
        )

    def test_multiple_refueling_stops(self):

        stations = [
            self.create_station(1, 400, 3),
            self.create_station(2, 800, 4),
        ]

        result = self.optimizer.optimize(
            distance_miles=1200,
            candidates=stations,
        )

        self.assertEqual(len(result.fuel_stops), 2)

        self.assertEqual(
            result.total_gallons_purchased,
            Decimal("70"),
        )

        self.assertEqual(
            result.refueling_cost_usd,
            Decimal("240"),
        )

        self.assertEqual(
            result.remaining_fuel_gallons,
            Decimal("0"),
        )

    def test_partial_refueling_before_cheaper_station(self):

        stations = [
            self.create_station(1, 300, 4),
            self.create_station(2, 550, 2),
        ]

        result = self.optimizer.optimize(
            distance_miles=900,
            candidates=stations,
        )

        self.assertEqual(len(result.fuel_stops), 2)

        self.assertEqual(
            result.fuel_stops[0].gallons_purchased,
            Decimal("5"),
        )

        self.assertEqual(
            result.fuel_stops[1].gallons_purchased,
            Decimal("35"),
        )

        self.assertEqual(
            result.refueling_cost_usd,
            Decimal("90"),
        )

    def test_detour_fuel_consumption(self):

        stations = [
            self.create_station(
                station_id=1,
                mile=400,
                price=3,
                detour=5,
            ),
        ]

        result = self.optimizer.optimize(
            distance_miles=600,
            candidates=stations,
        )

        self.assertEqual(
            result.fuel_used_gallons,
            Decimal("61"),
        )

        self.assertEqual(
            result.total_gallons_purchased,
            Decimal("11"),
        )

        self.assertEqual(
            result.refueling_cost_usd,
            Decimal("33"),
        )

    def test_unreachable_destination(self):

        with self.assertRaises(FuelOptimizationError):

            self.optimizer.optimize(
                distance_miles=600,
                candidates=[],
            )

    def test_unreachable_fuel_station(self):

        stations = [
            self.create_station(1, 550, 2),
        ]

        with self.assertRaises(FuelOptimizationError):

            self.optimizer.optimize(
                distance_miles=700,
                candidates=stations,
            )

    def test_negative_route_distance(self):

        with self.assertRaises(ValueError):

            self.optimizer.optimize(
                distance_miles=-100,
                candidates=[],
            )

@override_settings(GEOAPIFY_API_KEY="test-api-key")
class TripAPITests(SimpleTestCase):

    def setUp(self):
        self.url = reverse("optimize_trip")

        self.valid_payload = {
            "start": "New York",
            "finish": "Chicago",
        }

    def post_json(self, payload):
        return self.client.post(
            self.url,
            data=json.dumps(payload),
            content_type="application/json",
        )

    def test_successful_trip_request(self):

        mock_result = {
            "start": "New York, NY",
            "finish": "Chicago, IL",
            "route_distance_miles": 791.84,
            "fuel_stop_count": 1,
            "execution_time_seconds": 0.5,
        }

        with patch(
            "trips.views.TripService.plan_trip",
            new_callable=AsyncMock,
        ) as mock_plan:

            mock_plan.return_value = mock_result

            response = self.post_json(
                self.valid_payload
            )

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), mock_result)

            mock_plan.assert_awaited_once_with(
                "New York",
                "Chicago",
            )

    def test_missing_start_location(self):

        response = self.post_json({
            "finish": "Chicago",
        })

        self.assertEqual(response.status_code, 400)

    def test_missing_finish_location(self):

        response = self.post_json({
            "start": "New York",
        })

        self.assertEqual(response.status_code, 400)

    def test_empty_location(self):

        response = self.post_json({
            "start": "   ",
            "finish": "Chicago",
        })

        self.assertEqual(response.status_code, 400)

    def test_invalid_location_type(self):

        response = self.post_json({
            "start": 123,
            "finish": "Chicago",
        })

        self.assertEqual(response.status_code, 400)

    def test_invalid_json(self):

        response = self.client.post(
            self.url,
            data='{invalid json',
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)

        self.assertEqual(
            response.json()["error"],
            "Invalid JSON request body.",
        )

    def test_json_array_instead_of_object(self):

        response = self.post_json([
            "New York",
            "Chicago",
        ])

        self.assertEqual(response.status_code, 400)

        self.assertEqual(
            response.json()["error"],
            "Expected a JSON object.",
        )

    def test_unsupported_http_method(self):

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        self.assertEqual(response.headers["Allow"], "POST")

    def test_location_error(self):

        with patch(
            "trips.views.TripService.plan_trip",
            new_callable=AsyncMock,
        ) as mock_plan:

            mock_plan.side_effect = LocationError(
                "Location must be within the USA."
            )

            response = self.post_json(
                self.valid_payload
            )

        self.assertEqual(response.status_code, 400)

    def test_insufficient_fuel_station_coverage(self):

        with patch(
            "trips.views.TripService.plan_trip",
            new_callable=AsyncMock,
        ) as mock_plan:

            mock_plan.side_effect = FuelOptimizationError(
                "Insufficient fuel station coverage."
            )

            response = self.post_json(
                self.valid_payload
            )

        self.assertEqual(response.status_code, 422)

    def test_routing_provider_failure(self):

        with patch(
            "trips.views.TripService.plan_trip",
            new_callable=AsyncMock,
        ) as mock_plan:

            mock_plan.side_effect = RoutingError(
                "Routing provider unavailable."
            )

            response = self.post_json(
                self.valid_payload
            )

        self.assertEqual(response.status_code, 502)

    def test_unexpected_internal_error(self):

        with patch(
            "trips.views.TripService.plan_trip",
            new_callable=AsyncMock,
        ) as mock_plan:

            mock_plan.side_effect = RuntimeError(
                "Unexpected internal failure"
            )

            response = self.post_json(
                self.valid_payload
            )

        self.assertEqual(response.status_code, 500)

        self.assertEqual(
            response.json()["error"],
            "An unexpected error occurred.",
        )

    def test_location_whitespace_is_removed(self):

        with patch(
            "trips.views.TripService.plan_trip",
            new_callable=AsyncMock,
        ) as mock_plan:

            mock_plan.return_value = {
                "fuel_stop_count": 1,
            }

            response = self.post_json({
                "start": "  New York  ",
                "finish": "  Chicago  ",
            })

            self.assertEqual(response.status_code, 200)

            mock_plan.assert_awaited_once_with(
                "New York",
                "Chicago",
            )

@override_settings(
    CACHES={
        "default": {
            "BACKEND": (
                "django.core.cache.backends.locmem.LocMemCache"
            ),
            "LOCATION": "fuelroute-test-cache",
        }
    }
)
class RoutingCacheTests(SimpleTestCase):

    def setUp(self):
        cache.clear()
        self.service = RoutingService("test-api-key")

    def tearDown(self):
        cache.clear()

    @staticmethod
    def mock_provider_response(client, endpoint, params):

        if endpoint == "geocode/search":

            location = params["text"]

            return {
                "results": [
                    {
                        "name": location,
                        "city": location,
                        "country_code": "us",
                        "result_type": "city",
                        "lat": 40.0,
                        "lon": -75.0,
                        "formatted": f"{location}, USA",
                        "rank": {
                            "confidence": 1,
                            "confidence_city_level": 1,
                        },
                    }
                ]
            }

        if endpoint == "routing":

            return {
                "features": [
                    {
                        "properties": {
                            "distance": 100.0,
                            "time": 7200,
                        },
                        "geometry": {
                            "type": "MultiLineString",
                            "coordinates": [
                                [
                                    [-75.0, 40.0],
                                    [-76.0, 41.0],
                                ]
                            ],
                        },
                    }
                ]
            }

        raise AssertionError(
            f"Unexpected endpoint: {endpoint}"
        )

    async def test_two_level_cache_reduces_api_calls(self):

        with patch.object(
            self.service,
            "_request",
            new_callable=AsyncMock,
        ) as mock_request:

            mock_request.side_effect = (
                self.mock_provider_response
            )

            # Cold request: 3 external calls.
            await self.service.get_route(
                "New York",
                "Philadelphia",
            )

            self.assertEqual(mock_request.await_count, 3)

            mock_request.reset_mock()

            # Repeated journey: 0 external calls.
            await self.service.get_route(
                "New York",
                "Philadelphia",
            )

            self.assertEqual(mock_request.await_count, 0)

            mock_request.reset_mock()

            # One cached location: 2 external calls.
            await self.service.get_route(
                "New York",
                "Chicago",
            )

            self.assertEqual(mock_request.await_count, 2)

            mock_request.reset_mock()

            # Both locations cached: 1 external call.
            await self.service.get_route(
                "Chicago",
                "Philadelphia",
            )

            self.assertEqual(mock_request.await_count, 1)

            mock_request.reset_mock()

            # Normalized cache keys: 0 external calls.
            await self.service.get_route(
                "  NEW YORK  ",
                "philadelphia",
            )

            self.assertEqual(mock_request.await_count, 0)

    async def test_failed_geocoding_is_not_cached(self):

        point = GeoPoint(
            latitude=40.0,
            longitude=-75.0,
            address="New York, USA",
        )

        with patch.object(
            self.service,
            "_geocode_uncached",
            new_callable=AsyncMock,
        ) as mock_geocode:

            mock_geocode.side_effect = [
                LocationError("Unable to resolve location"),
                point,
            ]

            with self.assertRaises(LocationError):
                await self.service.geocode(
                    None,
                    "New York",
                )

            result = await self.service.geocode(
                None,
                "New York",
            )

            self.assertEqual(result, point)
            self.assertEqual(mock_geocode.await_count, 2)

            # The successful result should now be cached.
            await self.service.geocode(
                None,
                "New York",
            )

            self.assertEqual(mock_geocode.await_count, 2)