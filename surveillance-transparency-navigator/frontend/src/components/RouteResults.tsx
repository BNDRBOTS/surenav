import type { RouteResponse } from "../types";
import { formatDistance, formatDuration } from "../utils/format";

type RouteResultsProps = {
  response: RouteResponse | null;
  selectedRouteId: string | null;
  onSelectRoute: (routeId: string) => void;
  onSaveRoute: (routeId: string) => void;
  onSelectEncounteredSite: (siteId: number) => void;
};

export function RouteResults({
  response,
  selectedRouteId,
  onSelectRoute,
  onSaveRoute,
  onSelectEncounteredSite
}: RouteResultsProps) {
  return (
    <section className="panel">
      <div className="panel__header">
        <h2>Routes</h2>
        {response && <span className="badge">{response.routes.length}</span>}
      </div>
      {!response ? (
        <p className="muted">Resolve an origin and destination, then compute a route.</p>
      ) : (
        <div className="stack-sm">
          {response.routes.map((route) => (
            <article
              key={route.route_id}
              className={selectedRouteId === route.route_id ? "route-card route-card--active" : "route-card"}
            >
              <div className="row between start">
                <div>
                  <strong>{route.label}</strong>
                  <p className="muted">
                    {formatDistance(route.distance_m)} • {formatDuration(route.duration_s)}
                  </p>
                </div>
                <span className="badge badge--active">Exposure {route.exposure_score.toFixed(1)}</span>
              </div>
              <div className="metric-grid">
                <div>
                  <span className="metric-grid__label">Encountered</span>
                  <strong>{route.encountered_count}</strong>
                </div>
                <div>
                  <span className="metric-grid__label">Profile</span>
                  <strong>{route.profile.replaceAll("_", " ")}</strong>
                </div>
              </div>
              {route.warnings.length > 0 && (
                <div className="notice">
                  {route.warnings.map((warning) => (
                    <p key={warning}>{warning}</p>
                  ))}
                </div>
              )}
              <div className="row gap-sm wrap">
                <button type="button" className="primary-button" onClick={() => onSelectRoute(route.route_id)}>
                  Show on map
                </button>
                <button type="button" className="secondary-button" onClick={() => onSaveRoute(route.route_id)}>
                  Save route
                </button>
              </div>
            </article>
          ))}

          {response.encountered_sites.length > 0 && (
            <section className="encounter-list">
              <h3>Sites along returned routes</h3>
              <div className="stack-xs">
                {response.encountered_sites.map((site) => (
                  <button key={site.id} type="button" className="encounter-list__item" onClick={() => onSelectEncounteredSite(site.id)}>
                    <span>{site.label || site.kind.replaceAll("_", " ")}</span>
                    <span className="muted">
                      {site.kind.replaceAll("_", " ")} • {site.display_status} • severity {site.severity}
                    </span>
                  </button>
                ))}
              </div>
            </section>
          )}
        </div>
      )}
    </section>
  );
}
