import type {
  GeocodeEnvelope,
  HealthResponse,
  ImportResult,
  RouteResponse,
  Site,
  SitesEnvelope
} from "../types";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api";
const ADMIN_API_KEY = import.meta.env.VITE_ADMIN_API_KEY ?? "";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

function withAdmin(init?: RequestInit): RequestInit {
  if (!ADMIN_API_KEY) {
    return init ?? {};
  }
  return {
    ...init,
    headers: {
      ...(init?.headers ?? {}),
      "X-Admin-Key": ADMIN_API_KEY
    }
  };
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      Accept: "application/json",
      ...(init?.headers ?? {})
    },
    ...init
  });

  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    try {
      const payload = await response.json();
      message = payload.detail || payload.message || message;
    } catch {
      const text = await response.text();
      if (text) {
        message = text;
      }
    }
    throw new ApiError(message, response.status);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export async function getHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/health");
}

export async function searchGeocode(query: string): Promise<GeocodeEnvelope> {
  return request<GeocodeEnvelope>(`/geocode/search?q=${encodeURIComponent(query)}`);
}

export async function reverseGeocode(latitude: number, longitude: number): Promise<GeocodeEnvelope> {
  return request<GeocodeEnvelope>(`/geocode/reverse?latitude=${latitude}&longitude=${longitude}`);
}

export async function listSites(params: {
  bounds?: { south: number; west: number; north: number; east: number };
  kinds?: string[];
  verifiedOnly?: boolean;
  search?: string;
  limit?: number;
}): Promise<SitesEnvelope> {
  const search = new URLSearchParams();
  if (params.bounds) {
    search.set("south", String(params.bounds.south));
    search.set("west", String(params.bounds.west));
    search.set("north", String(params.bounds.north));
    search.set("east", String(params.bounds.east));
  }
  if (params.kinds?.length) {
    params.kinds.forEach((kind) => search.append("kinds", kind));
  }
  if (params.verifiedOnly) {
    search.set("verified_only", "true");
  }
  if (params.search?.trim()) {
    search.set("search", params.search.trim());
  }
  search.set("limit", String(params.limit ?? 1000));
  return request<SitesEnvelope>(`/sites?${search.toString()}`);
}

export type CreateSitePayload = {
  label?: string;
  kind: Site["kind"];
  latitude: number;
  longitude: number;
  severity: number;
  direction_deg?: number | null;
  confidence: number;
  notes: string;
  source_url?: string;
  radius_m: number;
};

export async function createSite(payload: CreateSitePayload): Promise<Site> {
  return request<Site>("/sites", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(payload)
  });
}

export async function importSites(format: "csv" | "geojson", rawText: string, file: File | null): Promise<ImportResult> {
  const formData = new FormData();
  formData.append("format", format);
  if (file) {
    formData.append("file", file);
  } else {
    formData.append("raw_text", rawText);
  }
  return request<ImportResult>("/sites/import", withAdmin({ method: "POST", body: formData }));
}

export async function downloadExportGeoJSON(): Promise<Blob> {
  const response = await fetch(`${API_BASE_URL}/sites/export/geojson`);
  if (!response.ok) {
    throw new ApiError("Export failed.", response.status);
  }
  return response.blob();
}

export async function deleteSite(siteId: number): Promise<void> {
  return request<void>(`/sites/${siteId}`, withAdmin({ method: "DELETE" }));
}

export async function computeRoute(payload: {
  origin: { latitude: number; longitude: number };
  destination: { latitude: number; longitude: number };
  profile: "fastest" | "balanced" | "minimum_exposure";
  avoid_kinds: string[];
  corridor_m: number;
  exposure_radius_m: number;
  max_detour_ratio: number;
  include_alternatives: boolean;
  verified_only: boolean;
}): Promise<RouteResponse> {
  return request<RouteResponse>("/routes/compute", {
    method: "POST",
    headers: {
      "Content-Type": "application/json"
    },
    body: JSON.stringify(payload)
  });
}

export function hasAdminAccess(): boolean {
  return Boolean(ADMIN_API_KEY);
}
