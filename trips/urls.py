from django.urls import path

from trips.views import optimize_trip

urlpatterns = [
    path(
        "optimize/",
        optimize_trip,
        name="optimize_trip",
    ),
]