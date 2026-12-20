import type {
  TripRequest,
  TripResult,
} from "@/types/trip";

export async function optimizeTrip(
  request: TripRequest
): Promise<TripResult> {
  const response = await fetch("/api/v1/trips/optimize", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(request),
  });

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    throw new Error(
      data?.error || "Unable to optimize the trip."
    );
  }

  if (!data) {
    throw new Error("Invalid response from the backend.");
  }

  return data as TripResult;
}