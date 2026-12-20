"use client";

import { useState } from "react";
import type { FormEvent } from "react";
import { MapPin, Route, LoaderCircle } from "lucide-react";
import type { TripRequest } from "@/types/trip";

interface TripFormProps {
  loading: boolean;
  onSubmit: (request: TripRequest) => Promise<void>;
}

export default function TripForm({
  loading,
  onSubmit,
}: TripFormProps) {
  const [start, setStart] = useState("");
  const [finish, setFinish] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    await onSubmit({
      start: start.trim(),
      finish: finish.trim(),
    });
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
    >
      <h2 className="mb-5 text-xl font-semibold text-slate-900">
        Plan your journey
      </h2>

      <div className="grid gap-4 md:grid-cols-2">
        <div>
          <label
            htmlFor="start"
            className="mb-2 block text-sm font-medium text-slate-600"
          >
            Starting location
          </label>

          <div className="flex items-center gap-3 rounded-xl border border-slate-300 px-4 focus-within:ring-2 focus-within:ring-emerald-500">
            <MapPin className="h-5 w-5 text-emerald-600" />

            <input
              id="start"
              required
              value={start}
              onChange={(event) => setStart(event.target.value)}
              placeholder="New York, NY"
              className="w-full bg-transparent py-3 text-slate-900 outline-none"
            />
          </div>
        </div>

        <div>
          <label
            htmlFor="finish"
            className="mb-2 block text-sm font-medium text-slate-600"
          >
            Destination
          </label>

          <div className="flex items-center gap-3 rounded-xl border border-slate-300 px-4 focus-within:ring-2 focus-within:ring-emerald-500">
            <MapPin className="h-5 w-5 text-rose-500" />

            <input
              id="finish"
              required
              value={finish}
              onChange={(event) => setFinish(event.target.value)}
              placeholder="Chicago, IL"
              className="w-full bg-transparent py-3 text-slate-900 outline-none"
            />
          </div>
        </div>
      </div>

      <button
        type="submit"
        disabled={loading || !start.trim() || !finish.trim()}
        className="mt-5 flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-700 px-5 py-3 font-semibold text-white transition hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {loading ? (
          <LoaderCircle className="h-5 w-5 animate-spin" />
        ) : (
          <Route className="h-5 w-5" />
        )}

        {loading ? "Optimizing route..." : "Optimize route"}
      </button>
    </form>
  );
}