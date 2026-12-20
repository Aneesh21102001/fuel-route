import type { FeatureCollection } from "geojson";

export interface TripRequest {
  start: string;
  finish: string;
}

export interface FuelStop {
  station_id: number;
  name: string;
  address: string;
  city: string;
  state: string;
  latitude: number;
  longitude: number;
  price_per_gallon: number;
  route_mile: number;
  distance_from_route_miles: number;
  arrival_fuel_gallons: number;
  gallons_purchased: number;
  departure_fuel_gallons: number;
  cost_usd: number;
}

export interface FuelSummary {
  starting_fuel_gallons: number;
  total_fuel_used_gallons: number;
  total_gallons_purchased: number;
  remaining_fuel_gallons: number;
  starting_fuel_price_per_gallon: number;
  starting_fuel_price_source: string;
  estimated_starting_fuel_cost_usd: number;
  refueling_cost_usd: number;
  estimated_total_fuel_cost_usd: number;
}

export interface TripResult {
  start: string;
  finish: string;
  route_distance_miles: number;
  estimated_detour_miles: number;
  estimated_total_distance_miles: number;
  duration_hours: number;
  candidate_station_count: number;
  fuel_stop_count: number;
  fuel_stops: FuelStop[];
  fuel_summary: FuelSummary;
  map: FeatureCollection;
  assumptions: string[];
  execution_time_seconds: number;
}