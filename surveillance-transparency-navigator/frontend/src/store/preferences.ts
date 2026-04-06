import type { Coordinate } from "../types";

export type AppPreferences = {
  theme: "dark" | "light";
  profile: "fastest" | "balanced" | "minimum_exposure";
  corridorM: number;
  exposureRadiusM: number;
  maxDetourRatio: number;
  verifiedOnly: boolean;
  includeAlternatives: boolean;
  activeKinds: string[];
  lastOrigin: Coordinate | null;
  lastDestination: Coordinate | null;
};

export type SavedTrip = {
  id: string;
  name: string;
  originLabel: string;
  destinationLabel: string;
  origin: Coordinate;
  destination: Coordinate;
  profile: AppPreferences["profile"];
  activeKinds: string[];
  corridorM: number;
  exposureRadiusM: number;
  maxDetourRatio: number;
  verifiedOnly: boolean;
  includeAlternatives: boolean;
  savedAt: string;
};

const PREFS_KEY = "stn.preferences.v2";
const SAVED_TRIPS_KEY = "stn.saved-trips.v2";

export const defaultPreferences: AppPreferences = {
  theme: "dark",
  profile: "balanced",
  corridorM: 180,
  exposureRadiusM: 220,
  maxDetourRatio: 0.35,
  verifiedOnly: true,
  includeAlternatives: true,
  activeKinds: ["alpr", "traffic_camera", "cctv", "facial_recognition", "checkpoint"],
  lastOrigin: null,
  lastDestination: null
};

export function loadPreferences(): AppPreferences {
  try {
    const raw = localStorage.getItem(PREFS_KEY);
    if (!raw) {
      return defaultPreferences;
    }
    return { ...defaultPreferences, ...JSON.parse(raw) };
  } catch {
    return defaultPreferences;
  }
}

export function savePreferences(next: AppPreferences): void {
  localStorage.setItem(PREFS_KEY, JSON.stringify(next));
}

export function loadSavedTrips(): SavedTrip[] {
  try {
    const raw = localStorage.getItem(SAVED_TRIPS_KEY);
    return raw ? (JSON.parse(raw) as SavedTrip[]) : [];
  } catch {
    return [];
  }
}

export function saveSavedTrips(items: SavedTrip[]): void {
  localStorage.setItem(SAVED_TRIPS_KEY, JSON.stringify(items));
}
