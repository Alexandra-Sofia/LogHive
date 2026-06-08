import { useState } from "react";
import { api } from "../client";

const LOG_SETS = ["ACCESS", "HDFS_DATAXCEIVER", "HDFS_NAMESYSTEM"];
const LEVELS = ["CRITICAL", "WARNING", "INFO", "DEBUG"];
const HTTP_METHODS = ["GET", "POST", "PUT", "DELETE", "HEAD", "OPTIONS", "PATCH"];
const DATAX_ACTIONS = ["receiving", "received", "served"];
const NAMESYS_ACTIONS = ["replicate", "update"];

const STRONG_LEVELS = new Set(["CRITICAL", "WARNING"]);

function tierForLevel(level) {
  return STRONG_LEVELS.has(level) ? "strong" : "eventual";
}

function TierIndicator({ level }) {
  const tier = tierForLevel(level);
  const isStrong = tier === "strong";
  return (
    <div className="row" style={{ marginBottom: 16 }}>
      <span className="field-label">ROUTED TO</span>
      <span className={`badge ${isStrong ? "badge-amber" : "badge-green"}`} style={{ marginLeft: 8 }}>
        {tier.toUpperCase()} REPLICA SET
      </span>
      <span style={{ color: "var(--text-dim)", fontSize: 11, marginLeft: 8 }}>
        {isStrong ? "writeConcern: majority" : "writeConcern: 1"}
      </span>
    </div>
  );
}

export default function LogSubmit() {
  const [logSet, setLogSet] = useState("ACCESS");
  const [level, setLevel] = useState("INFO");
  const [ts, setTs] = useState(new Date().toISOString().slice(0, 19));
  const [sourceIp, setSourceIp] = useState("10.0.0.1");
  const [destIp, setDestIp] = useState("");
  const [blockId, setBlockId] = useState("");
  const [sizeBytes, setSizeBytes] = useState("");
  const [method, setMethod] = useState("GET");
  const [resource, setResource] = useState("/api/v1/logs");
  const [status, setStatus] = useState(200);
  const [actionType, setActionType] = useState("receiving");
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState(null);

  function buildPayload() {
    const base = {
      ts: new Date(ts).toISOString(),
      level,
      sourceIp: sourceIp || null,
      destIp: destIp || null,
      blockId: blockId ? Number(blockId) : null,
      sizeBytes: sizeBytes ? Number(sizeBytes) : null,
    };

    if (logSet === "ACCESS") {
      return {
        ...base,
        logSet: "ACCESS",
        access: { method, resource, status: Number(status), remoteName: "-", authUser: "-", referrer: "-", userAgent: "loghive-ui/1.0" },
      };
    }
    if (logSet === "HDFS_DATAXCEIVER") {
      return { ...base, logSet: "HDFS_DATAXCEIVER", actionType };
    }
    return { ...base, logSet: "HDFS_NAMESYSTEM", actionType };
  }

  async function handleSubmit() {
    setSubmitting(true);
    setResult(null);
    try {
      const payload = buildPayload();
      const res = await api.insertLog(payload);
      setResult({ ok: true, detail: `Inserted id=${res.id} → ${res.tier} replica set` });
    } catch (e) {
      setResult({ ok: false, detail: e.message });
    } finally {
      setSubmitting(false);
    }
  }

  const namesysActions = NAMESYS_ACTIONS;
  const dataxActions = DATAX_ACTIONS;

  return (
    <div>
      <div className="view-title">INGEST LOG</div>

      <div className="card">
        <TierIndicator level={level} />

        <div className="grid-3">
          <div className="field-group">
            <label className="field-label">LOG SET</label>
            <select className="field-select" value={logSet} onChange={e => { setLogSet(e.target.value); setActionType(e.target.value === "HDFS_NAMESYSTEM" ? "replicate" : "receiving"); }}>
              {LOG_SETS.map(s => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>
          <div className="field-group">
            <label className="field-label">LEVEL</label>
            <select className="field-select" value={level} onChange={e => setLevel(e.target.value)}>
              {LEVELS.map(l => <option key={l} value={l}>{l}</option>)}
            </select>
          </div>
          <div className="field-group">
            <label className="field-label">TIMESTAMP</label>
            <input className="field-input" type="datetime-local" value={ts} onChange={e => setTs(e.target.value)} />
          </div>
        </div>

        <div className="grid-2">
          <div className="field-group">
            <label className="field-label">SOURCE IP</label>
            <input className="field-input" value={sourceIp} onChange={e => setSourceIp(e.target.value)} placeholder="10.0.0.1" />
          </div>
          {logSet !== "ACCESS" && (
            <div className="field-group">
              <label className="field-label">DEST IP</label>
              <input className="field-input" value={destIp} onChange={e => setDestIp(e.target.value)} placeholder="10.0.0.2" />
            </div>
          )}
        </div>

        {logSet !== "ACCESS" && (
          <div className="grid-2">
            <div className="field-group">
              <label className="field-label">BLOCK ID</label>
              <input className="field-input" type="number" value={blockId} onChange={e => setBlockId(e.target.value)} placeholder="12345678" />
            </div>
            <div className="field-group">
              <label className="field-label">SIZE BYTES</label>
              <input className="field-input" type="number" value={sizeBytes} onChange={e => setSizeBytes(e.target.value)} placeholder="optional" />
            </div>
          </div>
        )}

        {logSet === "ACCESS" && (
          <div className="grid-3">
            <div className="field-group">
              <label className="field-label">METHOD</label>
              <select className="field-select" value={method} onChange={e => setMethod(e.target.value)}>
                {HTTP_METHODS.map(m => <option key={m} value={m}>{m}</option>)}
              </select>
            </div>
            <div className="field-group">
              <label className="field-label">RESOURCE</label>
              <input className="field-input" value={resource} onChange={e => setResource(e.target.value)} />
            </div>
            <div className="field-group">
              <label className="field-label">STATUS</label>
              <input className="field-input" type="number" value={status} onChange={e => setStatus(e.target.value)} />
            </div>
          </div>
        )}

        {logSet === "HDFS_DATAXCEIVER" && (
          <div className="field-group" style={{ maxWidth: 200 }}>
            <label className="field-label">ACTION TYPE</label>
            <select className="field-select" value={actionType} onChange={e => setActionType(e.target.value)}>
              {dataxActions.map(a => <option key={a} value={a}>{a}</option>)}
            </select>
          </div>
        )}

        {logSet === "HDFS_NAMESYSTEM" && (
          <div className="field-group" style={{ maxWidth: 200 }}>
            <label className="field-label">ACTION TYPE</label>
            <select className="field-select" value={actionType} onChange={e => setActionType(e.target.value)}>
              {namesysActions.map(a => <option key={a} value={a}>{a}</option>)}
            </select>
          </div>
        )}

        <div className="divider" />

        <button className="btn btn-primary" onClick={handleSubmit} disabled={submitting}>
          {submitting ? "INSERTING..." : "INSERT LOG"}
        </button>

        {result && (
          <div className={`result-block ${result.ok ? "ok" : "error"}`} style={{ marginTop: 12 }}>
            {result.ok ? "✓ " : "✗ "}{result.detail}
          </div>
        )}
      </div>
    </div>
  );
}

