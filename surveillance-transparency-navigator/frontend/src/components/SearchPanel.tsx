import type { Coordinate, GeocodeResult } from "../types";

type SearchPanelProps = {
  originText: string;
  destinationText: string;
  origin: Coordinate | null;
  destination: Coordinate | null;
  originOptions: GeocodeResult[];
  destinationOptions: GeocodeResult[];
  busy: boolean;
  routeBusy: boolean;
  onOriginTextChange: (value: string) => void;
  onDestinationTextChange: (value: string) => void;
  onResolveOrigin: () => Promise<void>;
  onResolveDestination: () => Promise<void>;
  onSelectOrigin: (result: GeocodeResult) => void;
  onSelectDestination: (result: GeocodeResult) => void;
  onSwap: () => void;
  onUseMyLocation: () => Promise<void>;
  onComputeRoute: () => Promise<void>;
  onClear: () => void;
};

function CoordinateBadge({ value }: { value: Coordinate | null }) {
  if (!value) {
    return <span className="badge">Unresolved</span>;
  }
  return (
    <span className="badge badge--active">
      {value.latitude.toFixed(5)}, {value.longitude.toFixed(5)}
    </span>
  );
}

export function SearchPanel(props: SearchPanelProps) {
  const {
    originText,
    destinationText,
    origin,
    destination,
    originOptions,
    destinationOptions,
    busy,
    routeBusy,
    onOriginTextChange,
    onDestinationTextChange,
    onResolveOrigin,
    onResolveDestination,
    onSelectOrigin,
    onSelectDestination,
    onSwap,
    onUseMyLocation,
    onComputeRoute,
    onClear
  } = props;

  return (
    <section className="panel">
      <div className="panel__header">
        <h2>Route planner</h2>
        <div className="row gap-sm">
          <button type="button" className="ghost-button" onClick={onSwap}>
            Swap
          </button>
          <button type="button" className="ghost-button" onClick={onClear}>
            Clear
          </button>
        </div>
      </div>

      <div className="stack-sm">
        <label className="field">
          <span>Origin</span>
          <div className="field__row">
            <input value={originText} onChange={(event) => onOriginTextChange(event.target.value)} placeholder="Enter a start address" />
            <button type="button" className="secondary-button" onClick={onResolveOrigin} disabled={busy || originText.trim().length < 2}>
              Resolve
            </button>
          </div>
        </label>
        <CoordinateBadge value={origin} />
        {originOptions.length > 0 && (
          <div className="option-list">
            {originOptions.map((item) => (
              <button key={`${item.label}-${item.latitude}-${item.longitude}`} type="button" className="option-list__item" onClick={() => onSelectOrigin(item)}>
                {item.label}
              </button>
            ))}
          </div>
        )}

        <label className="field">
          <span>Destination</span>
          <div className="field__row">
            <input value={destinationText} onChange={(event) => onDestinationTextChange(event.target.value)} placeholder="Enter a destination" />
            <button type="button" className="secondary-button" onClick={onResolveDestination} disabled={busy || destinationText.trim().length < 2}>
              Resolve
            </button>
          </div>
        </label>
        <CoordinateBadge value={destination} />
        {destinationOptions.length > 0 && (
          <div className="option-list">
            {destinationOptions.map((item) => (
              <button key={`${item.label}-${item.latitude}-${item.longitude}`} type="button" className="option-list__item" onClick={() => onSelectDestination(item)}>
                {item.label}
              </button>
            ))}
          </div>
        )}

        <div className="row gap-sm wrap">
          <button type="button" className="secondary-button" onClick={onUseMyLocation}>
            Use my location
          </button>
          <button type="button" className="primary-button" onClick={onComputeRoute} disabled={routeBusy || !origin || !destination}>
            {routeBusy ? "Computing…" : "Compute route"}
          </button>
        </div>
      </div>
    </section>
  );
}
