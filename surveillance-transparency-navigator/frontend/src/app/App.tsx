import { useCallback, useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  ApiError,
  computeRoute,
  createSite,
  downloadExportGeoJSON,
  getHealth,
  hasAdminAccess,
  importSites,
  listSites,
  searchGeocode
} from "../api/client";
import { FiltersPanel } from "../components/FiltersPanel";
import { ImportModal } from "../components/ImportModal";
import { MapView } from "../components/MapView";
import { ReportComposer } from "../components/ReportComposer";
import { RouteResults } from "../components/RouteResults";
import { SavedTrips } from "../components/SavedTrips";
import { SearchPanel } from "../components/SearchPanel";
import { ToastRegion, type ToastItem } from "../components/ToastRegion";
import {
  defaultPreferences,
  loadPreferences,
  loadSavedTrips,
  savePreferences,
  saveSavedTrips,
  type AppPreferences,
  type SavedTrip
} from "../store/preferences";
import type { Bounds, Coordinate, GeocodeResult, RouteResponse, Site } from "../types";

function toastMessage(message: string, tone: ToastItem["tone"] = "info"): ToastItem {
  return {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    tone,
    message
  };
}

function useToasts() {
  const [items, setItems] = useState<ToastItem[]>([]);
  const push = useCallback((message: string, tone: ToastItem["tone"] = "info") => {
    setItems((current) => [...current, toastMessage(message, tone)]);
  }, []);
  const dismiss = useCallback((id: string) => {
    setItems((current) => current.filter((item) => item.id !== id));
  }, []);
  return { items, push, dismiss };
}

export default function App() {
  const queryClient = useQueryClient();
  const toasts = useToasts();
  const adminAccess = hasAdminAccess();

  const [preferences, setPreferences] = useState<AppPreferences>(() => loadPreferences());
  const [savedTrips, setSavedTrips] = useState<SavedTrip[]>(() => loadSavedTrips());
  const [mapBounds, setMapBounds] = useState<Bounds | null>(null);
  const [searchText, setSearchText] = useState("");
  const [originText, setOriginText] = useState("");
  const [destinationText, setDestinationText] = useState("");
  const [origin, setOrigin] = useState<Coordinate | null>(preferences.lastOrigin);
  const [destination, setDestination] = useState<Coordinate | null>(preferences.lastDestination);
  const [originOptions, setOriginOptions] = useState<GeocodeResult[]>([]);
  const [destinationOptions, setDestinationOptions] = useState<GeocodeResult[]>([]);
  const [routeResponse, setRouteResponse] = useState<RouteResponse | null>(null);
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null);
  const [selectedSiteId, setSelectedSiteId] = useState<number | null>(null);
  const [pickedPoint, setPickedPoint] = useState<Coordinate | null>(null);
  const [importOpen, setImportOpen] = useState(false);

  useEffect(() => {
    savePreferences({
      ...preferences,
      lastOrigin: origin,
      lastDestination: destination
    });
  }, [preferences, origin, destination]);

  useEffect(() => {
    saveSavedTrips(savedTrips);
  }, [savedTrips]);

  useEffect(() => {
    document.documentElement.dataset.theme = preferences.theme;
  }, [preferences.theme]);

  const healthQuery = useQuery({
    queryKey: ["health"],
    queryFn: getHealth
  });

  const sitesQuery = useQuery({
    queryKey: ["sites", mapBounds, preferences.activeKinds, preferences.verifiedOnly, searchText],
    enabled: Boolean(mapBounds),
    queryFn: () =>
      listSites({
        bounds: mapBounds ?? undefined,
        kinds: preferences.activeKinds,
        verifiedOnly: preferences.verifiedOnly,
        search: searchText,
        limit: 2000
      })
  });

  const routeMutation = useMutation({
    mutationFn: computeRoute,
    onSuccess: (response) => {
      setRouteResponse(response);
      setSelectedRouteId(response.routes[0]?.route_id ?? null);
      toasts.push(`Computed ${response.routes.length} route option${response.routes.length === 1 ? "" : "s"}.`, "success");
    },
    onError: (error) => {
      const message = error instanceof ApiError ? error.message : "Route computation failed.";
      toasts.push(message, "error");
    }
  });

  const reportMutation = useMutation({
    mutationFn: createSite,
    onSuccess: (site) => {
      setSelectedSiteId(site.id);
      queryClient.invalidateQueries({ queryKey: ["sites"] });
      toasts.push("Site submitted as pending review.", "success");
    },
    onError: (error) => {
      const message = error instanceof ApiError ? error.message : "Report submission failed.";
      toasts.push(message, "error");
    }
  });

  const importMutation = useMutation({
    mutationFn: ({ format, text, file }: { format: "csv" | "geojson"; text: string; file: File | null }) =>
      importSites(format, text, file),
    onSuccess: (result) => {
      queryClient.invalidateQueries({ queryKey: ["sites"] });
      setImportOpen(false);
      toasts.push(
        `Import complete: ${result.inserted} inserted, ${result.updated} updated, ${result.skipped} skipped.`,
        result.skipped > 0 ? "info" : "success"
      );
    },
    onError: (error) => {
      const message = error instanceof ApiError ? error.message : "Import failed.";
      toasts.push(message, "error");
    }
  });

  const sites = sitesQuery.data?.items ?? [];

  const selectedSite = useMemo<Site | null>(() => {
    if (!selectedSiteId) {
      return null;
    }
    return (
      sites.find((item) => item.id === selectedSiteId) ??
      routeResponse?.encountered_sites.find((item) => item.id === selectedSiteId) ??
      null
    );
  }, [selectedSiteId, sites, routeResponse]);

  const handlePreferencesChange = (next: AppPreferences) => {
    setPreferences(next);
  };

  const resolveGeocode = async (value: string, setter: (items: GeocodeResult[]) => void) => {
    if (value.trim().length < 2) {
      toasts.push("Enter at least two characters to search.", "error");
      return;
    }
    try {
      const result = await searchGeocode(value.trim());
      setter(result.items);
      if (result.items.length === 0) {
        toasts.push("No matching addresses found.", "info");
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : "Address search failed.";
      toasts.push(message, "error");
    }
  };

  const handleUseMyLocation = async () => {
    if (!navigator.geolocation) {
      toasts.push("Geolocation is not available in this browser.", "error");
      return;
    }
    await new Promise<void>((resolve) => {
      navigator.geolocation.getCurrentPosition(
        (position) => {
          const coordinate = {
            latitude: position.coords.latitude,
            longitude: position.coords.longitude
          };
          setOrigin(coordinate);
          setOriginText("Current location");
          setOriginOptions([]);
          setPickedPoint(coordinate);
          resolve();
        },
        (error) => {
          toasts.push(error.message || "Unable to access your location.", "error");
          resolve();
        },
        { enableHighAccuracy: true, timeout: 12000, maximumAge: 15000 }
      );
    });
  };

  const handleComputeRoute = async () => {
    if (!origin || !destination) {
      toasts.push("Resolve both origin and destination first.", "error");
      return;
    }
    await routeMutation.mutateAsync({
      origin,
      destination,
      profile: preferences.profile,
      avoid_kinds: preferences.activeKinds,
      corridor_m: preferences.corridorM,
      exposure_radius_m: preferences.exposureRadiusM,
      max_detour_ratio: preferences.maxDetourRatio,
      include_alternatives: preferences.includeAlternatives,
      verified_only: preferences.verifiedOnly
    });
  };

  const handleClear = () => {
    setOriginText("");
    setDestinationText("");
    setOrigin(null);
    setDestination(null);
    setOriginOptions([]);
    setDestinationOptions([]);
    setRouteResponse(null);
    setSelectedRouteId(null);
  };

  const handleSaveRoute = (routeId: string) => {
    if (!origin || !destination) {
      toasts.push("There is no active route to save.", "error");
      return;
    }
    const route = routeResponse?.routes.find((item) => item.route_id === routeId);
    const name = `${originText || "Origin"} → ${destinationText || "Destination"}`;
    const nextTrip: SavedTrip = {
      id: `${Date.now()}-${routeId}`,
      name,
      originLabel: originText || `${origin.latitude.toFixed(5)}, ${origin.longitude.toFixed(5)}`,
      destinationLabel: destinationText || `${destination.latitude.toFixed(5)}, ${destination.longitude.toFixed(5)}`,
      origin,
      destination,
      profile: route?.profile ?? preferences.profile,
      activeKinds: [...preferences.activeKinds],
      corridorM: preferences.corridorM,
      exposureRadiusM: preferences.exposureRadiusM,
      maxDetourRatio: preferences.maxDetourRatio,
      verifiedOnly: preferences.verifiedOnly,
      includeAlternatives: preferences.includeAlternatives,
      savedAt: new Date().toISOString()
    };
    setSavedTrips((current) => [nextTrip, ...current].slice(0, 20));
    toasts.push("Route saved.", "success");
  };

  const handleLoadTrip = (trip: SavedTrip) => {
    setOrigin(trip.origin);
    setDestination(trip.destination);
    setOriginText(trip.originLabel);
    setDestinationText(trip.destinationLabel);
    setPreferences((current) => ({
      ...current,
      profile: trip.profile,
      activeKinds: trip.activeKinds,
      corridorM: trip.corridorM,
      exposureRadiusM: trip.exposureRadiusM,
      maxDetourRatio: trip.maxDetourRatio,
      verifiedOnly: trip.verifiedOnly,
      includeAlternatives: trip.includeAlternatives
    }));
    setRouteResponse(null);
    setSelectedRouteId(null);
    toasts.push("Saved trip loaded.", "success");
  };

  const handleExport = async () => {
    try {
      const blob = await downloadExportGeoJSON();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "surveillance-sites.geojson";
      anchor.click();
      URL.revokeObjectURL(url);
      toasts.push("GeoJSON export downloaded.", "success");
    } catch {
      toasts.push("Export failed.", "error");
    }
  };

  const sidebarStats = {
    visibleSites: sites.length,
    encounteredSites: routeResponse?.encountered_sites.length ?? 0
  };

  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <p className="eyebrow">Route around surveillance when you want to</p>
          <h1>Surveillance Transparency Navigator</h1>
        </div>
        <div className="row gap-sm wrap">
          <button
            type="button"
            className="ghost-button"
            onClick={() =>
              handlePreferencesChange({
                ...preferences,
                theme: preferences.theme === "dark" ? "light" : "dark"
              })
            }
          >
            {preferences.theme === "dark" ? "Light mode" : "Dark mode"}
          </button>
          {adminAccess && (
            <button type="button" className="secondary-button" onClick={() => setImportOpen(true)}>
              Import
            </button>
          )}
          <button type="button" className="secondary-button" onClick={handleExport}>
            Export
          </button>
        </div>
      </header>

      <main className="app-layout">
        <aside className="sidebar">
          <SearchPanel
            originText={originText}
            destinationText={destinationText}
            origin={origin}
            destination={destination}
            originOptions={originOptions}
            destinationOptions={destinationOptions}
            busy={false}
            routeBusy={routeMutation.isPending}
            onOriginTextChange={setOriginText}
            onDestinationTextChange={setDestinationText}
            onResolveOrigin={() => resolveGeocode(originText, setOriginOptions)}
            onResolveDestination={() => resolveGeocode(destinationText, setDestinationOptions)}
            onSelectOrigin={(result) => {
              setOrigin({ latitude: result.latitude, longitude: result.longitude });
              setOriginText(result.label);
              setOriginOptions([]);
            }}
            onSelectDestination={(result) => {
              setDestination({ latitude: result.latitude, longitude: result.longitude });
              setDestinationText(result.label);
              setDestinationOptions([]);
            }}
            onSwap={() => {
              setOriginText(destinationText);
              setDestinationText(originText);
              setOrigin(destination);
              setDestination(origin);
              setOriginOptions([]);
              setDestinationOptions([]);
            }}
            onUseMyLocation={handleUseMyLocation}
            onComputeRoute={handleComputeRoute}
            onClear={handleClear}
          />

          <FiltersPanel
            preferences={preferences}
            search={searchText}
            onSearchChange={setSearchText}
            onPreferencesChange={handlePreferencesChange}
            onRefresh={() => {
              queryClient.invalidateQueries({ queryKey: ["sites"] });
              toasts.push("Map data refreshed.", "success");
            }}
            busy={sitesQuery.isFetching}
          />

          <RouteResults
            response={routeResponse}
            selectedRouteId={selectedRouteId}
            onSelectRoute={setSelectedRouteId}
            onSaveRoute={handleSaveRoute}
            onSelectEncounteredSite={setSelectedSiteId}
          />

          <ReportComposer
            pickedPoint={pickedPoint}
            busy={reportMutation.isPending}
            onSubmit={async (payload) => {
              await reportMutation.mutateAsync(payload);
            }}
          />

          <SavedTrips
            trips={savedTrips}
            onLoad={handleLoadTrip}
            onDelete={(tripId) => setSavedTrips((current) => current.filter((trip) => trip.id !== tripId))}
          />

          <section className="panel">
            <div className="panel__header">
              <h2>Selection</h2>
              <span className="badge">{sidebarStats.visibleSites} visible</span>
            </div>
            {selectedSite ? (
              <div className="stack-sm">
                <strong>{selectedSite.label || selectedSite.kind.replaceAll("_", " ")}</strong>
                <p className="muted">
                  {selectedSite.kind.replaceAll("_", " ")} • severity {selectedSite.severity} • confidence {selectedSite.confidence}
                </p>
                <p className="muted">Status: {selectedSite.display_status}</p>
                <p>{selectedSite.notes || "No notes attached."}</p>
                {selectedSite.verification_note && selectedSite.verification_note !== "Awaiting review" && <p className="muted">{selectedSite.verification_note}</p>}
                {selectedSite.source_url && (
                  <a href={selectedSite.source_url} target="_blank" rel="noreferrer" className="inline-link">
                    Open source link
                  </a>
                )}
              </div>
            ) : (
              <p className="muted">
                Click a map point to stage a new report, or click an existing marker to inspect it.
              </p>
            )}
          </section>
        </aside>

        <section className="map-panel">
          <div className="map-panel__toolbar">
            <span className="badge badge--active">Visible sites {sidebarStats.visibleSites}</span>
            <span className="badge">Encountered {sidebarStats.encounteredSites}</span>
            <span className="badge">{preferences.verifiedOnly ? "Verified routes" : "All reports in routes"}</span>
            {healthQuery.data && <span className="badge">Default zoom {healthQuery.data.default_zoom.toFixed(1)}</span>}
          </div>
          <MapView
            defaultCenter={
              healthQuery.data?.default_center ?? {
                latitude: defaultPreferences.lastOrigin?.latitude ?? 39.5,
                longitude: defaultPreferences.lastOrigin?.longitude ?? -98.35
              }
            }
            defaultZoom={healthQuery.data?.default_zoom ?? 4.2}
            sites={sites}
            selectedSiteId={selectedSiteId}
            routeResponse={routeResponse}
            selectedRouteId={selectedRouteId}
            origin={origin}
            destination={destination}
            onBoundsChange={setMapBounds}
            onMapPick={(coordinate) => {
              setPickedPoint(coordinate);
              setSelectedSiteId(null);
            }}
            onSiteSelect={setSelectedSiteId}
          />
        </section>
      </main>

      <ImportModal
        open={importOpen}
        busy={importMutation.isPending}
        onClose={() => setImportOpen(false)}
        onSubmit={async (format, text, file) => {
          await importMutation.mutateAsync({ format, text, file });
        }}
      />

      <ToastRegion items={toasts.items} onDismiss={toasts.dismiss} />
    </div>
  );
}
