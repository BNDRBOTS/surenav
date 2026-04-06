import { useEffect, useRef } from "react";
import L from "leaflet";

import type { Bounds, Coordinate, RouteResponse, Site } from "../types";

type MapViewProps = {
  defaultCenter: Coordinate;
  defaultZoom: number;
  sites: Site[];
  selectedSiteId: number | null;
  routeResponse: RouteResponse | null;
  selectedRouteId: string | null;
  origin: Coordinate | null;
  destination: Coordinate | null;
  onBoundsChange: (bounds: Bounds) => void;
  onMapPick: (coordinate: Coordinate) => void;
  onSiteSelect: (siteId: number) => void;
};

const routeColors: Record<string, string> = {
  fastest: "#6a8cff",
  balanced: "#58e3c3",
  minimum_exposure: "#f4c15d"
};

const tileUrl = import.meta.env.VITE_TILE_URL ?? "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const tileAttribution = import.meta.env.VITE_TILE_ATTRIBUTION ?? "&copy; OpenStreetMap contributors";

function siteColor(kind: Site["kind"]): string {
  switch (kind) {
    case "alpr":
      return "#8d7dff";
    case "traffic_camera":
      return "#4bd8ff";
    case "cctv":
      return "#6affb8";
    case "facial_recognition":
      return "#ff7bb8";
    case "checkpoint":
      return "#ffd66a";
    case "drone":
      return "#ff9d52";
    case "cell_site_simulator":
      return "#ff6767";
    case "gunshot_detector":
      return "#b3ff63";
    default:
      return "#c8d2e2";
  }
}

function siteStroke(site: Site, selected: boolean): string {
  if (selected) {
    return "#ffffff";
  }
  return site.verification_status === "verified" ? "#09121f" : "#8a94a6";
}

export function MapView({
  defaultCenter,
  defaultZoom,
  sites,
  selectedSiteId,
  routeResponse,
  selectedRouteId,
  origin,
  destination,
  onBoundsChange,
  onMapPick,
  onSiteSelect
}: MapViewProps) {
  const mapRef = useRef<L.Map | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const siteLayerRef = useRef<L.LayerGroup | null>(null);
  const routeLayerRef = useRef<L.LayerGroup | null>(null);
  const markerLayerRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) {
      return;
    }

    const map = L.map(containerRef.current, {
      zoomControl: false,
      attributionControl: true
    }).setView([defaultCenter.latitude, defaultCenter.longitude], defaultZoom);

    L.control.zoom({ position: "topright" }).addTo(map);

    L.tileLayer(tileUrl, {
      maxZoom: 19,
      attribution: tileAttribution
    }).addTo(map);

    const siteLayer = L.layerGroup().addTo(map);
    const routeLayer = L.layerGroup().addTo(map);
    const markerLayer = L.layerGroup().addTo(map);

    siteLayerRef.current = siteLayer;
    routeLayerRef.current = routeLayer;
    markerLayerRef.current = markerLayer;

    map.on("click", (event: L.LeafletMouseEvent) => {
      onMapPick({ latitude: event.latlng.lat, longitude: event.latlng.lng });
    });

    const emitBounds = () => {
      const bounds = map.getBounds();
      onBoundsChange({
        south: bounds.getSouth(),
        west: bounds.getWest(),
        north: bounds.getNorth(),
        east: bounds.getEast()
      });
    };

    emitBounds();
    map.on("moveend", emitBounds);

    mapRef.current = map;
    const observer = new ResizeObserver(() => map.invalidateSize());
    observer.observe(containerRef.current);

    return () => {
      observer.disconnect();
      map.remove();
      mapRef.current = null;
    };
  }, [defaultCenter.latitude, defaultCenter.longitude, defaultZoom, onBoundsChange, onMapPick]);

  useEffect(() => {
    const map = mapRef.current;
    const siteLayer = siteLayerRef.current;
    if (!map || !siteLayer) {
      return;
    }

    siteLayer.clearLayers();

    sites.forEach((site) => {
      const marker = L.circleMarker([site.latitude, site.longitude], {
        radius: selectedSiteId === site.id ? 9 : 7,
        weight: site.verification_status === "verified" ? 2.5 : 1.5,
        color: siteStroke(site, selectedSiteId === site.id),
        dashArray: site.verification_status === "verified" ? undefined : "4 4",
        fillColor: siteColor(site.kind),
        fillOpacity: site.verification_status === "verified" ? 0.88 : 0.52
      });
      marker.bindTooltip(`${site.label || site.kind.replaceAll("_", " ")} • ${site.display_status}`, { direction: "top" });
      marker.on("click", (event) => {
        L.DomEvent.stopPropagation(event);
        onSiteSelect(site.id);
      });
      marker.addTo(siteLayer);
    });
  }, [sites, selectedSiteId, onSiteSelect]);

  useEffect(() => {
    const routeLayer = routeLayerRef.current;
    if (!routeLayer) {
      return;
    }
    routeLayer.clearLayers();

    if (!routeResponse) {
      return;
    }

    routeResponse.routes.forEach((route) => {
      const latLngs = route.geometry.geometry.coordinates.map(([lng, lat]) => [lat, lng] as L.LatLngExpression);
      const selected = selectedRouteId === route.route_id;
      L.polyline(latLngs, {
        color: routeColors[route.profile] ?? "#9aa4b2",
        weight: selected ? 7 : 5,
        opacity: selected ? 0.95 : 0.65
      }).addTo(routeLayer);
    });
  }, [routeResponse, selectedRouteId]);

  useEffect(() => {
    const markerLayer = markerLayerRef.current;
    if (!markerLayer) {
      return;
    }
    markerLayer.clearLayers();

    if (origin) {
      L.circleMarker([origin.latitude, origin.longitude], {
        radius: 8,
        color: "#0d141f",
        weight: 2,
        fillColor: "#58e3c3",
        fillOpacity: 1
      })
        .bindTooltip("Origin", { direction: "top" })
        .addTo(markerLayer);
    }

    if (destination) {
      L.circleMarker([destination.latitude, destination.longitude], {
        radius: 8,
        color: "#0d141f",
        weight: 2,
        fillColor: "#f4c15d",
        fillOpacity: 1
      })
        .bindTooltip("Destination", { direction: "top" })
        .addTo(markerLayer);
    }
  }, [origin, destination]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !routeResponse || routeResponse.routes.length === 0) {
      return;
    }
    const selected = routeResponse.routes.find((route) => route.route_id === selectedRouteId) ?? routeResponse.routes[0];
    const latLngs = selected.geometry.geometry.coordinates.map(([lng, lat]) => [lat, lng] as L.LatLngExpression);
    if (latLngs.length > 1) {
      map.fitBounds(L.latLngBounds(latLngs), { padding: [48, 48], maxZoom: 15 });
    }
  }, [routeResponse, selectedRouteId]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedSiteId) {
      return;
    }
    const site = sites.find((entry) => entry.id === selectedSiteId) ?? routeResponse?.encountered_sites.find((entry) => entry.id === selectedSiteId);
    if (!site) {
      return;
    }
    map.flyTo([site.latitude, site.longitude], Math.max(map.getZoom(), 14), { duration: 0.8 });
  }, [selectedSiteId, sites, routeResponse]);

  return <div className="map-shell" ref={containerRef} aria-label="Map" />;
}
