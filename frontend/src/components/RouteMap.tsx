"use client";

import L from "leaflet";
import { MapContainer, TileLayer, GeoJSON } from "react-leaflet";
import type { FeatureCollection } from "geojson";

interface RouteMapProps {
  data: FeatureCollection;
}

export default function RouteMap({ data }: RouteMapProps) {
  const bounds = L.geoJSON(data).getBounds();

  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="flex items-center justify-between border-b border-slate-200 p-4">
        <h2 className="font-semibold text-slate-900">
          Route map
        </h2>

        <div className="flex gap-3 text-xs text-slate-500">
          <span className="flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-blue-600" />
            Route
          </span>

          <span className="flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-emerald-600" />
            Fuel stop
          </span>
        </div>
      </div>

      <MapContainer
        bounds={bounds}
        boundsOptions={{ padding: [40, 40] }}
        scrollWheelZoom={true}
        className="z-0 h-[420px] w-full"
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors | <a href="https://www.geoapify.com/">Geoapify</a>'
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <GeoJSON
          data={data}
          style={{
            color: "#2563eb",
            weight: 5,
            opacity: 0.85,
          }}
          pointToLayer={(feature, latlng) => {
            const type = feature.properties?.type;

            const color =
              type === "fuel_stop"
                ? "#059669"
                : type === "finish"
                  ? "#dc2626"
                  : "#2563eb";

            return L.circleMarker(latlng, {
              radius: 9,
              color: "#ffffff",
              weight: 3,
              fillColor: color,
              fillOpacity: 1,
            });
          }}
          onEachFeature={(feature, layer) => {
            const properties = feature.properties;

            if (!properties || properties.type === "route") {
              return;
            }

            const content = document.createElement("div");

            const heading = document.createElement("strong");
            heading.textContent = properties.name;

            content.appendChild(heading);

            if (properties.type === "fuel_stop") {
              const details = document.createElement("p");

              details.textContent =
                `$${properties.price_per_gallon}/gal | ` +
                `${properties.gallons_purchased} gallons | ` +
                `$${properties.cost_usd} total`;

              content.appendChild(details);
            }

            layer.bindPopup(content);
          }}
        />
      </MapContainer>
    </div>
  );
}