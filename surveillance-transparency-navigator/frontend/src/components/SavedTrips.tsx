import type { SavedTrip } from "../store/preferences";

type SavedTripsProps = {
  trips: SavedTrip[];
  onLoad: (trip: SavedTrip) => void;
  onDelete: (tripId: string) => void;
};

export function SavedTrips({ trips, onLoad, onDelete }: SavedTripsProps) {
  return (
    <section className="panel">
      <div className="panel__header">
        <h2>Saved trips</h2>
        <span className="badge">{trips.length}</span>
      </div>
      {trips.length === 0 ? (
        <p className="muted">No saved trips yet. Save a route card to reuse it later.</p>
      ) : (
        <div className="stack-sm">
          {trips.map((trip) => (
            <article key={trip.id} className="saved-trip-card">
              <div>
                <strong>{trip.name}</strong>
                <p className="muted">
                  {trip.originLabel} → {trip.destinationLabel}
                </p>
              </div>
              <div className="row gap-sm wrap">
                <button type="button" className="secondary-button" onClick={() => onLoad(trip)}>
                  Load
                </button>
                <button type="button" className="ghost-button" onClick={() => onDelete(trip.id)}>
                  Delete
                </button>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
