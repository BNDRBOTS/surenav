export type Coordinate = {
  latitude: number;
  longitude: number;
};

export type Bounds = {
  south: number;
  west: number;
  north: number;
  east: number;
};

export type VerificationStatus = "pending" | "verified" | "rejected";

export type Site = {
  id: number;
  label: string;
  kind:
    | "alpr"
    | "cctv"
    | "traffic_camera"
    | "facial_recognition"
    | "drone"
    | "gunshot_detector"
    | "cell_site_simulator"
    | "checkpoint"
    | "other";
  latitude: number;
  longitude: number;
  severity: number;
  direction_deg: number | null;
  radius_m: number;
  confidence: number;
  verified: boolean;
  verification_status: VerificationStatus;
  verification_note: string;
  display_status: string;
  moderated_at: string | null;
  active: boolean;
  source_url: string | null;
  notes: string;
  external_ref: string | null;
  created_from_import: boolean;
  created_at: string;
  updated_at: string;
};

export type SitesEnvelope = {
  items: Site[];
  total: number;
};

export type GeocodeResult = {
  label: string;
  latitude: number;
  longitude: number;
  importance: number;
  source: string;
};

export type GeocodeEnvelope = {
  items: GeocodeResult[];
};

export type RouteSummary = {
  route_id: string;
  label: string;
  profile: "fastest" | "balanced" | "minimum_exposure";
  distance_m: number;
  duration_s: number;
  exposure_score: number;
  encountered_count: number;
  geometry: GeoJSON.Feature<GeoJSON.LineString>;
  bounds: Bounds;
  warnings: string[];
};

export type RouteResponse = {
  routes: RouteSummary[];
  encountered_sites: Site[];
  used_cached_graph: boolean;
  graph_bounds: Bounds;
};

export type ImportResult = {
  inserted: number;
  updated: number;
  skipped: number;
  errors: Array<{ row: number; reason: string }>;
};

export type HealthResponse = {
  status: string;
  default_center: Coordinate;
  default_zoom: number;
};

export const SURVEILLANCE_KINDS: Array<{ value: Site["kind"]; label: string }> = [
  { value: "alpr", label: "ALPR" },
  { value: "traffic_camera", label: "Traffic camera" },
  { value: "cctv", label: "CCTV" },
  { value: "facial_recognition", label: "Facial recognition" },
  { value: "drone", label: "Drone" },
  { value: "gunshot_detector", label: "Gunshot detector" },
  { value: "cell_site_simulator", label: "Cell-site simulator" },
  { value: "checkpoint", label: "Checkpoint" },
  { value: "other", label: "Other" }
];
