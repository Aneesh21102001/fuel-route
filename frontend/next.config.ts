import type { NextConfig } from "next";

const backendUrl = (
  process.env.DJANGO_API_URL ||
  "http://127.0.0.1:8000"
).replace(/\/+$/, "");

const nextConfig: NextConfig = {
  async rewrites() {
    return [
      {
        // Proxy the frontend endpoint to Django's
        // trailing-slash API route.
        source: "/api/v1/trips/optimize",
        destination: `${backendUrl}/api/v1/trips/optimize/`,
      },
    ];
  },
};

export default nextConfig;