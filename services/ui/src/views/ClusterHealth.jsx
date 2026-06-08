import { usePoller } from "../hooks/usePoller";
import { api, injector } from "../client";

function TierCard({ label, accent, count, loading }) {
  return (
    <div className="card" style={{ borderColor: loading ? undefined : accent }}>
      <div className="card-label">{label} REPLICA SET</div>
      <div className="stat-value" style={{ color: loading ? "var(--text-dim)" : accent }}>
        {loading ? "..." : count?.toLocaleString() ?? "—"}
      </div>
      <div className="stat-unit">log documents</div>
    </div>
  );
}

function ServiceRow({ name, status }) {
  const ok = status === "ok";
  return (
    <div className="row" style={{ padding: "6px 0", borderBottom: "1px solid var(--border)" }}>
      <span style={{ color: "var(--text-secondary)", minWidth: 160 }}>{name}</span>
      <span className={`badge ${ok ? "badge-green" : "badge-red"}`}>
        {ok ? "HEALTHY" : "UNREACHABLE"}
      </span>
    </div>
  );
}

export default function ClusterHealth() {
  const { data: counts, loading: countsLoading } = usePoller(api.debugCount, 6000);
  const { data: apiHealth } = usePoller(api.health, 8000);
  const { data: injHealth } = usePoller(injector.health, 8000);

  const services = [
    { name: "loghive-api", status: apiHealth?.ok ? "ok" : "error" },
    { name: "loghive-injector", status: injHealth?.ok ? "ok" : "error" },
  ];

  return (
    <div>
      <div className="view-title">CLUSTER HEALTH</div>

      <div className="grid-2" style={{ marginBottom: 20 }}>
        <TierCard
          label="STRONG"
          accent="var(--amber)"
          count={counts?.strong}
          loading={countsLoading}
        />
        <TierCard
          label="EVENTUAL"
          accent="var(--green)"
          count={counts?.eventual}
          loading={countsLoading}
        />
      </div>

      <div className="card section-gap">
        <div className="card-label">SERVICE STATUS</div>
        {services.map((s) => (
          <ServiceRow key={s.name} name={s.name} status={s.status} />
        ))}
      </div>

      <div className="card section-gap">
        <div className="card-label">CONSISTENCY TIERS</div>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginTop: 8 }}>
          <div>
            <div style={{ color: "var(--amber)", fontSize: 11, marginBottom: 4 }}>STRONG</div>
            <div style={{ color: "var(--text-secondary)", fontSize: 12 }}>writeConcern: majority</div>
            <div style={{ color: "var(--text-secondary)", fontSize: 12 }}>readConcern: majority</div>
            <div style={{ color: "var(--text-dim)", fontSize: 11, marginTop: 6 }}>CRITICAL · WARNING</div>
          </div>
          <div>
            <div style={{ color: "var(--green)", fontSize: 11, marginBottom: 4 }}>EVENTUAL</div>
            <div style={{ color: "var(--text-secondary)", fontSize: 12 }}>writeConcern: 1</div>
            <div style={{ color: "var(--text-secondary)", fontSize: 12 }}>readConcern: local</div>
            <div style={{ color: "var(--text-dim)", fontSize: 11, marginTop: 6 }}>INFO · DEBUG</div>
          </div>
        </div>
      </div>
    </div>
  );
}

