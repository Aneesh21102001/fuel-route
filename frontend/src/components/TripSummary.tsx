import { Route, Wallet, Fuel, Clock } from "lucide-react";
import type { TripResult } from "@/types/trip";

export default function TripSummary({
  trip,
}: {
  trip: TripResult;
}) {
  const metrics = [
    {
      label: "Total distance",
      value: `${trip.estimated_total_distance_miles.toFixed(2)} mi`,
      icon: Route,
    },
    {
      label: "Estimated fuel cost",
      value: `$${trip.fuel_summary.estimated_total_fuel_cost_usd.toFixed(2)}`,
      icon: Wallet,
    },
    {
      label: "Fuel stops",
      value: `${trip.fuel_stop_count}`,
      icon: Fuel,
    },
    {
      label: "Driving duration",
      value: `${trip.duration_hours.toFixed(2)} hrs`,
      icon: Clock,
    },
  ];

  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      {metrics.map((metric) => (
        <div
          key={metric.label}
          className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
        >
          <div className="mb-4 flex items-center justify-between gap-2">
            <p className="text-sm text-slate-500">
              {metric.label}
            </p>

            <metric.icon className="h-5 w-5 text-emerald-600" />
          </div>

          <p className="text-2xl font-bold tracking-tight text-slate-900">
            {metric.value}
          </p>
        </div>
      ))}
    </div>
  );
}