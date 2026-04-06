import { useId, useState } from "react";

type ImportModalProps = {
  open: boolean;
  busy: boolean;
  onClose: () => void;
  onSubmit: (format: "csv" | "geojson", text: string, file: File | null) => Promise<void>;
};

export function ImportModal({ open, busy, onClose, onSubmit }: ImportModalProps) {
  const [format, setFormat] = useState<"csv" | "geojson">("csv");
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const titleId = useId();

  if (!open) {
    return null;
  }

  const handleSubmit = async () => {
    if (!file && !text.trim()) {
      return;
    }
    await onSubmit(format, text, file);
    setText("");
    setFile(null);
  };

  return (
    <div className="modal-backdrop" role="presentation" onClick={onClose}>
      <section className="modal" role="dialog" aria-modal="true" aria-labelledby={titleId} onClick={(event) => event.stopPropagation()}>
        <div className="panel__header">
          <h2 id={titleId}>Import surveillance sites</h2>
          <button type="button" className="ghost-button" onClick={onClose}>
            Close
          </button>
        </div>
        <label className="field">
          <span>Format</span>
          <select value={format} onChange={(event) => setFormat(event.target.value as "csv" | "geojson")}>
            <option value="csv">CSV</option>
            <option value="geojson">GeoJSON</option>
          </select>
        </label>
        <label className="field">
          <span>Upload file</span>
          <input
            type="file"
            accept={format === "csv" ? ".csv,text/csv" : ".geojson,.json,application/geo+json,application/json"}
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
        </label>
        <label className="field">
          <span>Or paste content</span>
          <textarea
            value={text}
            onChange={(event) => setText(event.target.value)}
            rows={10}
            placeholder={format === "csv" ? "label,kind,latitude,longitude" : '{"type":"FeatureCollection","features":[]}'}
          />
        </label>
        <div className="row gap-sm end">
          <button type="button" className="ghost-button" onClick={onClose}>
            Cancel
          </button>
          <button type="button" className="primary-button" disabled={busy || (!file && !text.trim())} onClick={handleSubmit}>
            {busy ? "Importing…" : "Import"}
          </button>
        </div>
      </section>
    </div>
  );
}
