import type { AppPreferences } from "../store/preferences";
import { SURVEILLANCE_KINDS } from "../types";

type FiltersPanelProps = {
  preferences: AppPreferences;
  search: string;
  onSearchChange: (value: string) => void;
  onPreferencesChange: (next: AppPreferences) => void;
  onRefresh: () => void;
  busy: boolean;
};

export function FiltersPanel({ preferences, search, onSearchChange, onPreferencesChange, onRefresh, busy }: FiltersPanelProps) {
  const toggleKind = (kind: string) => {
    const exists = preferences.activeKinds.includes(kind);
    const activeKinds = exists
      ? preferences.activeKinds.filter((item) => item !== kind)
      : [...preferences.activeKinds, kind];
    onPreferencesChange({ ...preferences, activeKinds });
  };

  return (
    <section className="panel">
      <div className="panel__header">
        <h2>Filters</h2>
        <button type="button" className="secondary-button" onClick={onRefresh} disabled={busy}>
          {busy ? "Refreshing…" : "Refresh map data"}
        </button>
      </div>

      <label className="field">
        <span>Search labels or notes</span>
        <input value={search} onChange={(event) => onSearchChange(event.target.value)} placeholder="ALPR, drone, checkpoint…" />
      </label>

      <div className="segmented">
        {[
          { value: "fastest", label: "Fastest" },
          { value: "balanced", label: "Balanced" },
          { value: "minimum_exposure", label: "Minimum exposure" }
        ].map((option) => (
          <button
            key={option.value}
            type="button"
            className={preferences.profile === option.value ? "segmented__item segmented__item--active" : "segmented__item"}
            onClick={() => onPreferencesChange({ ...preferences, profile: option.value as AppPreferences["profile"] })}
          >
            {option.label}
          </button>
        ))}
      </div>

      <div className="stack-sm">
        <div className="grid-2">
          <label className="field">
            <span>Corridor width</span>
            <input
              type="range"
              min={50}
              max={500}
              step={10}
              value={preferences.corridorM}
              onChange={(event) => onPreferencesChange({ ...preferences, corridorM: Number(event.target.value) })}
            />
            <small>{preferences.corridorM} m</small>
          </label>

          <label className="field">
            <span>Exposure radius</span>
            <input
              type="range"
              min={50}
              max={800}
              step={10}
              value={preferences.exposureRadiusM}
              onChange={(event) => onPreferencesChange({ ...preferences, exposureRadiusM: Number(event.target.value) })}
            />
            <small>{preferences.exposureRadiusM} m</small>
          </label>
        </div>

        <label className="field">
          <span>Maximum detour</span>
          <input
            type="range"
            min={0}
            max={1}
            step={0.05}
            value={preferences.maxDetourRatio}
            onChange={(event) => onPreferencesChange({ ...preferences, maxDetourRatio: Number(event.target.value) })}
          />
          <small>{Math.round(preferences.maxDetourRatio * 100)}%</small>
        </label>

        <div className="grid-2">
          <label className="check">
            <input
              type="checkbox"
              checked={preferences.verifiedOnly}
              onChange={(event) => onPreferencesChange({ ...preferences, verifiedOnly: event.target.checked })}
            />
            <span>Verified only</span>
          </label>
          <label className="check">
            <input
              type="checkbox"
              checked={preferences.includeAlternatives}
              onChange={(event) => onPreferencesChange({ ...preferences, includeAlternatives: event.target.checked })}
            />
            <span>Include alternatives</span>
          </label>
        </div>
      </div>

      <div className="stack-sm">
        <span className="field__label">Avoid these site types</span>
        <div className="chip-grid">
          {SURVEILLANCE_KINDS.map((kind) => {
            const active = preferences.activeKinds.includes(kind.value);
            return (
              <button
                key={kind.value}
                type="button"
                className={active ? "chip chip--active" : "chip"}
                onClick={() => toggleKind(kind.value)}
              >
                {kind.label}
              </button>
            );
          })}
        </div>
      </div>
    </section>
  );
}
