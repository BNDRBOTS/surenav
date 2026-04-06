import { useEffect } from "react";

export type ToastItem = {
  id: string;
  tone: "info" | "success" | "error";
  message: string;
};

type ToastRegionProps = {
  items: ToastItem[];
  onDismiss: (id: string) => void;
};

export function ToastRegion({ items, onDismiss }: ToastRegionProps) {
  useEffect(() => {
    const timers = items.map((item) =>
      window.setTimeout(() => {
        onDismiss(item.id);
      }, 4200)
    );
    return () => {
      timers.forEach((timer) => window.clearTimeout(timer));
    };
  }, [items, onDismiss]);

  return (
    <div className="toast-region" aria-live="polite" aria-atomic="true">
      {items.map((item) => (
        <div key={item.id} className={`toast toast--${item.tone}`}>
          <span>{item.message}</span>
          <button type="button" className="ghost-button" onClick={() => onDismiss(item.id)} aria-label="Dismiss message">
            ✕
          </button>
        </div>
      ))}
    </div>
  );
}
