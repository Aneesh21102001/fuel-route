# FuelRoute

A fuel-cost-aware route planning application that calculates driving
routes across the United States and recommends cost-effective refueling
stops based on vehicle range, fuel consumption, and station-level prices.

The project was developed as a backend engineering coding assessment,
with an accompanying interactive frontend for visualizing trip results.

## Features

- Route planning between US locations.
- City-name, address, and ZIP-code inputs.
- Cost-effective refueling using dynamic programming.
- Support for multiple fuel stops and partial refueling.
- Maximum vehicle range of 500 miles.
- Fuel consumption calculated at 10 miles per gallon.
- Estimated off-route travel and fuel consumption.
- Interactive route and fuel station visualization.
- Asynchronous geocoding and routing requests.
- Two-level caching to reduce external API calls.
- Structured logging and performance instrumentation.
- 26 automated tests.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python 3.13.2, Django 6.1.4 |
| Frontend | Next.js 16.5.3, React 19, TypeScript |
| Styling | Tailwind CSS 4 |
| Database | SQLite |
| Routing and Geocoding | Geoapify |
| Map Visualization | Leaflet, React Leaflet |
| Spatial Processing | Shapely, PyProj |
| HTTP Communication | HTTPX, Requests |
| Caching | Django LocMemCache |
| Testing | Django Test Framework, unittest.mock |

## Architecture

The application separates HTTP request handling, trip orchestration,
external API communication, spatial processing, fuel optimization,
and database access.

```mermaid
flowchart TD
    A[Next.js Frontend] --> B[Django REST API]
    B --> C[Trip Service]
    C --> D[Routing Service]
    D --> E{Route Cache}
    E -->|Miss| F[Geocoding Cache]
    F --> G[Geoapify API]
    E -->|Hit| H[Route Result]
    G --> H
    H --> I[Station Discovery Service]
    I --> J[Fuel Station Repository]
    J --> K[(SQLite)]
    I --> L[Fuel Optimizer]
    L --> M[GeoJSON and Trip Summary]
    M --> A
```

### Project Structure

```text
FuelRoute/
├── config/
├── data/
│   ├── fuel-prices-for-be-assessment.csv
│   └── fuel_stations.json
├── fuel/
│   ├── management/
│   │   └── commands/
│   ├── migrations/
│   ├── services/
│   ├── models.py
│   └── repositories.py
├── trips/
│   ├── services/
│   │   ├── routing_service.py
│   │   ├── station_discovery_service.py
│   │   ├── fuel_optimizer.py
│   │   └── trip_service.py
│   ├── tests.py
│   ├── urls.py
│   └── views.py
├── frontend/
│   └── src/
│       ├── app/
│       ├── components/
│       ├── services/
│       └── types/
├── .env.example
├── .gitignore
├── manage.py
├── requirements.txt
└── README.md
```

## Installation

### Prerequisites

- Python 3.13
- Node.js compatible with the installed Next.js version
- npm
- Git
- A Geoapify API key

### Backend Setup

Create and activate a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Configure environment variables:

```powershell
Copy-Item .env.example .env
```

Update `.env` with your own Geoapify API key:

```env
GEOAPIFY_API_KEY=your_api_key_here
```

Initialize the database and load the preprocessed dataset:

```powershell
python manage.py migrate
python manage.py loaddata data/fuel_stations.json
```

The fixture contains fuel prices and available station coordinates,
allowing the application to run without repeating batch geocoding.

Start the Django server:

```powershell
python manage.py runserver
```

Backend URL:

```text
http://127.0.0.1:8000
```

### Frontend Setup

Open a separate terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Frontend URL:

```text
http://localhost:3000
```

Keep both the frontend and backend servers running.

### Frontend Environment Configuration

The frontend uses a Next.js rewrite to proxy API requests to Django.

An optional backend URL can be configured in `frontend/.env.local`:

```env
DJANGO_API_URL=http://127.0.0.1:8000
```

For non-local deployments, configure this variable with the deployed
Django backend URL before building the frontend.

If omitted, the backend URL defaults to localhost on port 8000.

## API Documentation

### Optimize a Trip

```http
POST /api/v1/trips/optimize/
Content-Type: application/json
```

Request:

```json
{
    "start": "New York",
    "finish": "Chicago"
}
```

The API returns:

- Resolved starting and destination addresses.
- Driving distance and duration.
- Estimated fuel station detours.
- Vehicle range and fuel consumption.
- Recommended fuel stations.
- Fuel purchased at each station.
- Estimated total fuel expenditure.
- GeoJSON route geometry and station markers.
- Execution time and service-level performance metrics.

Example using curl:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/trips/optimize/ \
    -H "Content-Type: application/json" \
    -d '{"start":"New York","finish":"Chicago"}'
```

## Postman Collection

A ready-to-import Postman collection is available at:

`postman/FuelRoute.postman_collection.json`

The collection includes short-distance, refueling, cross-country,
and invalid request scenarios with automated response assertions.

Import the collection into Postman and ensure the Django server
is running at `http://127.0.0.1:8000`.

### HTTP Status Codes

| Status | Description |
|---|---|
| 200 | Trip successfully optimized |
| 400 | Invalid input or unresolved location |
| 405 | Unsupported HTTP method |
| 422 | Insufficient fuel station coverage |
| 502 | External routing provider failure |
| 500 | Unexpected internal error |

## Fuel Optimization Algorithm

The optimizer uses dynamic programming to minimize additional
refueling expenditure along a calculated driving route.

Vehicle assumptions:

- Maximum range: 500 miles
- Fuel efficiency: 10 MPG
- Tank capacity: 50 gallons
- Initial fuel level: full tank
- Fuel state resolution: 0.01 gallons

Each candidate station is evaluated in route order.

For every reachable fuel state, the optimizer evaluates possible
fuel purchases while accounting for remaining tank capacity,
station prices, travel consumption, and estimated station detours.

Partial refueling is supported. The vehicle may purchase only enough
fuel at an expensive station to reach a cheaper station later.

A prefix-minimum transition reduces repeated comparisons between
arrival and departure fuel states.

The algorithm performs O(N × C) state transitions, where N is the
number of candidate stations and C is the number of discrete fuel
states. Storing and copying fuel-stop histories introduces additional
overhead.

Trips within the initial vehicle range bypass dynamic programming,
since no additional fuel purchase is required.

The result is cost-optimal within the available candidate stations
and the discretized fuel model, rather than a guarantee of the
globally cheapest real-world journey.

## Fuel Cost Calculation

Required fuel is calculated using:

```text
Fuel consumption = Travel distance / 10 MPG
```

Estimated total trip fuel cost includes:

1. The estimated value of starting fuel used during the journey.
2. The actual calculated expenditure at recommended refueling stops.

The starting fuel price uses a nearby available dataset station
when possible, otherwise the dataset average.

The initial fuel value and additional refueling expenditure are
returned separately.

## External API Optimization

Two independent cache layers are used:

1. Geocoding cache: location text to resolved coordinates.
2. Routing cache: start and destination to route information.

| Request Scenario | External Calls |
|---|---:|
| New route with two new locations | 3 |
| New route with one cached location | 2 |
| New route with both locations cached | 1 |
| Previously calculated route | 0 |

The geocoding requests run concurrently.

Fuel station discovery and fuel optimization are calculated locally,
without additional routing provider requests.

Cache expiration is configured to 24 hours. Fuel optimization is
recalculated using the available station data instead of caching
the complete trip response.

## Performance Benchmarks

The following measurements were collected during local development.

| Route | First Request | Cached Request |
|---|---:|---:|
| New York to Philadelphia | 6.7834 s | 0.7911 s |
| New York to Chicago | 4.7185 s | 0.5194 s |
| Chicago to Philadelphia | 3.0017 s | 0.9116 s |

Average cached trip-service execution time: approximately 741 ms.

The first requests used three, two, and one external API calls,
respectively, depending on the availability of cached coordinates.

Repeated route requests used zero external routing or geocoding
calls.

These are individual local measurements, not load-testing results.
Network conditions and hardware may affect execution time.

Reported service timings exclude complete HTTP serialization,
network transport to the client, and frontend map rendering.

## Fuel Station Dataset

The application uses the fuel price CSV provided with the assessment.

During import:

- Non-US records were excluded.
- Duplicate station records were consolidated.
- Conflicting station prices were reconciled.
- Station coordinates were enriched through offline batch geocoding.

Current fixture snapshot:

| Metric | Count |
|---|---:|
| Unique US fuel stations | 6,626 |
| Resolved station coordinates | 244 |
| Geocoding coverage | 3.68% |

Only stations with resolved coordinates are considered during
spatial discovery and fuel optimization.

The dataset can be enriched further using the included management
commands and the existing station validation pipeline.

### Regenerate the Database Fixture

```powershell
python manage.py dumpdata fuel.fuelstation --indent 2 --output data/fuel_stations.json
```

## Automated Testing

Run the test suite:

```powershell
python manage.py test trips -v 2
```

| Test Category | Tests |
|---|---:|
| Fuel optimization | 11 |
| API endpoint behavior | 13 |
| Routing and caching | 2 |
| Total | 26 |

Latest recorded result:

```text
Ran 26 tests in 2.245s

OK
```

Tests cover:

- Short-distance and maximum-range trips.
- Single and multiple refueling stops.
- Selection of cheaper reachable stations.
- Partial refueling.
- Detour fuel consumption.
- Unreachable destinations.
- Invalid request payloads.
- Routing provider failures.
- HTTP error handling.
- Cache reuse and normalized cache keys.

External dependencies are mocked where appropriate, allowing
automated tests to execute without consuming API credits.

## Design Decisions and Limitations

- The vehicle starts with a full tank.
- The optimizer minimizes fuel expenditure along the selected route;
  it does not optimize over all possible driving routes.
- Station detours are estimated geometrically rather than using
  separate driving routes for each station.
- Fuel consumption is discretized conservatively.
- The model does not account for traffic, terrain, fuel price changes,
  or a mandatory minimum fuel reserve.
- Station coverage is incomplete because many source records contain
  highway-exit descriptions that cannot be reliably geocoded.
- A feasible recommendation may be unavailable when resolved station
  coverage is insufficient.
- Django's local-memory cache is process-specific and cleared on restart.
  Redis could be used for a shared production cache.

The application is an assessment prototype and should not be treated
as a verified real-world navigation or emergency refueling system.

## Data and Map Attribution

- Fuel price dataset: supplied with the coding assessment.
- Routing and geocoding: Geoapify.
- Map data: OpenStreetMap contributors.
- Interactive map rendering: Leaflet.

API keys are configured through environment variables and are not
committed to the repository.