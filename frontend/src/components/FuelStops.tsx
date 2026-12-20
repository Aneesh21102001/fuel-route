import { Fuel } from "lucide-react";
import type { FuelStop } from "@/types/trip";

export default function FuelStops({
  stops,
}: {
  stops: FuelStop[];
}) {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <h2 className="mb-5 text-lg font-semibold text-slate-900">
        Recommended fuel stops
      </h2>

      {stops.length === 0 && (
        <p className="text-sm text-slate-500">
          No refueling stops required.
        </p>
      )}

      <div className="space-y-4">
        {stops.map((stop, index) => (
          <div
            key={stop.station_id}
            className="rounded-xl border border-slate-200 p-4"
          >
            <div className="mb-4 flex items-start gap-3">
              <div className="rounded-xl bg-emerald-50 p-3">
                <Fuel className="h-5 w-5 text-emerald-600" />
              </div>

              <div>
                <p className="text-xs text-slate-500">
                  Stop {index + 1}
                </p>

                <h3 className="font-semibold text-slate-900">
                  {stop.name}
                </h3>

                <p className="text-sm text-slate-500">
                  {stop.city}, {stop.state}
                </p>
              </div>
            </div>

            <div className="space-y-2 text-sm">
              {[
                ["Route position", `${stop.route_mile} mi`],
                [
                  "Fuel price",
                  `$${stop.price_per_gallon.toFixed(3)}/gal`,
                ],
                [
                  "Fuel purchased",
                  `${stop.gallons_purchased.toFixed(2)} gal`,
                ],
              ].map(([label, value]) => (
                <div key={label} className="flex justify-between gap-3">
                  <span className="text-slate-500">{label}</span>
                  <span className="font-medium text-slate-900">
                    {value}
                  </span>
                </div>
              ))}

              <div className="flex justify-between border-t border-slate-200 pt-3">
                <span className="text-slate-500">Refueling cost</span>

                <span className="font-bold text-emerald-700">
                  ${stop.cost_usd.toFixed(2)}
                </span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}