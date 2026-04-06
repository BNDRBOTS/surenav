import { useMemo, useState } from "react";
import { z } from "zod";

import type { Coordinate } from "../types";
import { SURVEILLANCE_KINDS } from "../types";

const reportSchema = z.object({
  label: z.string().trim().max(200).optional(),
  kind: z.enum(["alpr","cctv","traffic_camera","facial_recognition","drone","gunshot_detector","cell_site_simulator","checkpoint","other"]),
  severity: z.number().int().min(1).max(5),
  confidence: z.number().int().min(1).max(5),
  notes: z.string().max(5000).optional(),
  source_url: z.string().trim().url().optional().or(z.literal("")),
  radius_m: z.number().min(1).max(2000),
  direction_deg: z.number().min(0).max(359.99).optional().nullable()
});

type ReportComposerProps = {
  pickedPoint: Coordinate | null;
  busy: boolean;
  onSubmit: (payload: {
    label: string;
    kind: "alpr" | "cctv" | "traffic_camera" | "facial_recognition" | "drone" | "gunshot_detector" | "cell_site_simulator" | "checkpoint" | "other";
    latitude: number;
    longitude: number;
    severity: number;
    confidence: number;
    notes: string;
    source_url?: string;
    radius_m: number;
    direction_deg?: number | null;
  }) => Promise<void>;
};

export function ReportComposer({ pickedPoint, busy, onSubmit }: ReportComposerProps) {
  const [form, setForm] = useState({
    label: "",
    kind: "alpr",
    severity: 3,
    confidence: 3,
    notes: "",
    source_url: "",
    radius_m: 75,
    direction_deg: ""
  });

  const validation = useMemo(
    () =>
      reportSchema.safeParse({
        ...form,
        direction_deg: form.direction_deg === "" ? null : Number(form.direction_deg)
      }),
    [form]
  );

  const handleSubmit = async () => {
    if (!pickedPoint || !validation.success) {
      return;
    }
    const payload = {
      ...validation.data,
      label: validation.data.label ?? "",
      notes: validation.data.notes ?? "",
      latitude: pickedPoint.latitude,
      longitude: pickedPoint.longitude
    };
    await onSubmit(payload);
    setForm({
      label: "",
      kind: "alpr",
      severity: 3,
      confidence: 3,
      notes: "",
      source_url: "",
      radius_m: 75,
      direction_deg: ""
    });
  };

  return (
    <section className="panel">
      <div className="panel__header">
        <h2>Report a site</h2>
        <span className={`badge ${pickedPoint ? "badge--active" : ""}`}>{pickedPoint ? "Point selected" : "Pick point on map"}</span>
      </div>
      <p className="muted">Reports are created as pending. They do not become verified from this form.</p>
      <div className="stack-sm">
        <label className="field">
          <span>Label</span>
          <input value={form.label} onChange={(event) => setForm((current) => ({ ...current, label: event.target.value }))} placeholder="Intersection camera near 7th Ave" />
        </label>

        <label className="field">
          <span>Type</span>
          <select value={form.kind} onChange={(event) => setForm((current) => ({ ...current, kind: event.target.value as typeof current.kind }))}>
            {SURVEILLANCE_KINDS.map((kind) => (
              <option key={kind.value} value={kind.value}>
                {kind.label}
              </option>
            ))}
          </select>
        </label>

        <div className="grid-2">
          <label className="field">
            <span>Severity</span>
            <input type="number" min={1} max={5} value={form.severity} onChange={(event) => setForm((current) => ({ ...current, severity: Number(event.target.value) }))} />
          </label>
          <label className="field">
            <span>Confidence</span>
            <input type="number" min={1} max={5} value={form.confidence} onChange={(event) => setForm((current) => ({ ...current, confidence: Number(event.target.value) }))} />
          </label>
        </div>

        <div className="grid-2">
          <label className="field">
            <span>Radius (m)</span>
            <input type="number" min={1} max={2000} value={form.radius_m} onChange={(event) => setForm((current) => ({ ...current, radius_m: Number(event.target.value) }))} />
          </label>
          <label className="field">
            <span>Direction (deg)</span>
            <input type="number" min={0} max={359.99} value={form.direction_deg} onChange={(event) => setForm((current) => ({ ...current, direction_deg: event.target.value }))} placeholder="Optional" />
          </label>
        </div>

        <label className="field">
          <span>Source URL</span>
          <input value={form.source_url} onChange={(event) => setForm((current) => ({ ...current, source_url: event.target.value }))} placeholder="https://…" />
        </label>

        <label className="field">
          <span>Notes</span>
          <textarea rows={4} value={form.notes} onChange={(event) => setForm((current) => ({ ...current, notes: event.target.value }))} placeholder="What should other drivers know?" />
        </label>

        {!validation.success && <p className="muted">{validation.error.issues[0]?.message ?? "Invalid report."}</p>}

        <button type="button" className="primary-button" onClick={handleSubmit} disabled={busy || !pickedPoint || !validation.success}>
          {busy ? "Submitting…" : "Submit pending report"}
        </button>
      </div>
    </section>
  );
}
