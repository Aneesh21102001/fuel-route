"use client";

import { useState } from "react";
import dynamic from "next/dynamic";
import { Fuel, AlertCircle } from "lucide-react";

import TripForm from "@/components/TripForm";
import TripSummary from "@/components/TripSummary";
import FuelStops from "@/components/FuelStops";

import { optimizeTrip } from "@/services/tripService";

import type {
  TripRequest,
  TripResult,
} from "@/types/trip";

const RouteMap = dynamic(
  () => import("@/components/RouteMap"),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-[420px] items-center justify-center rounded-2xl bg-white text-slate-500">
        Loading map...
      </div>
    ),
  }
);

export default function Home() {
  const [trip, setTrip] = useState<TripResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleOptimize(request: TripRequest) {
    setLoading(true);
    setError("");
    setTrip(null);

    try {
      const result = await optimizeTrip(request);
      setTrip(result);
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "Something went wrong."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="min-h-screen bg-slate-100 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center gap-3 px-5 py-5">
          <div className="rounded-xl bg-emerald-700 p-3 text-white">
            <Fuel className="h-6 w-6" />
          </div>

          <div>
            <h1 className="text-xl font-bold tracking-tight">
              FuelRoute
            </h1>

            <p className="text-sm text-slate-500">
              Intelligent fuel planning
            </p>
          </div>
        </div>
      </header>

      <div className="mx-auto max-w-7xl space-y-6 px-5 py-8">
        <TripForm
          loading={loading}
          onSubmit={handleOptimize}
        />

        {error && (
          <div
            role="alert"
            className="flex items-center gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-red-700"
          >
            <AlertCircle className="h-5 w-5 shrink-0" />
            {error}
          </div>
        )}

        {trip && (
          <>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-lg font-semibold">
                {trip.start} {"\u2192"} {trip.finish}
              </h2>

              <span className="text-sm text-slate-500">
                Computed in {trip.execution_time_seconds}s
              </span>
            </div>

            <TripSummary trip={trip} />

            <div className="grid items-start gap-6 lg:grid-cols-[2fr_1fr]">
              <RouteMap data={trip.map} />

              <FuelStops stops={trip.fuel_stops} />
            </div>

            <section className="rounded-2xl border border-slate-200 bg-white p-5">
              <h2 className="mb-4 font-semibold">
                Fuel cost breakdown
              </h2>

              <div className="grid gap-4 sm:grid-cols-3">
                <div>
                  <p className="text-sm text-slate-500">
                    Starting fuel value
                  </p>
                  <p className="text-xl font-semibold">
                    ${trip.fuel_summary.estimated_starting_fuel_cost_usd.toFixed(2)}
                  </p>
                </div>

                <div>
                  <p className="text-sm text-slate-500">
                    Refueling expenditure
                  </p>
                  <p className="text-xl font-semibold">
                    ${trip.fuel_summary.refueling_cost_usd.toFixed(2)}
                  </p>
                </div>

                <div>
                  <p className="text-sm text-slate-500">
                    Total fuel consumption
                  </p>
                  <p className="text-xl font-semibold">
                    {trip.fuel_summary.total_fuel_used_gallons} gal
                  </p>
                </div>
              </div>

              <p className="mt-4 text-xs text-slate-500">
                Initial price reference:{" "}
                {trip.fuel_summary.starting_fuel_price_source}
              </p>

              <ul className="mt-3 list-disc space-y-1 pl-4 text-xs text-slate-500">
                {trip.assumptions.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </section>
          </>
        )}
      </div>
    </main>
  );
}