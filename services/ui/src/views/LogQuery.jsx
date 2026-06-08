import { useState } from "react";
import { api } from "../client";

const TIERS = ["strong", "eventual"];

function StalenessTag({ staleness }) {
  if (!staleness) return null;
  const ms = staleness.staleness_ms;
  const tier = staleness.tier;
  const isStrong = tier === "strong";
  return (
    <div className="row" style={{ marginTop: 10, gap: 8 }}>
      <span className={`badge ${isStrong ? "badge-amber" : "badge-green"}`}>{tier.toUpperCase()}</span>
      {ms !== null && ms !== undefined ? (
        <span style={{ color: "var(--text-secondary)", fontSize: 11 }}>
          max staleness: <span style={{ color: isStrong ? "var(--amber)" : "var(--green)" }}>{ms.toFixed(1)} ms</span>
        </span>
      ) : (
        <span style={{ color: "var(--text-dim)", fontSize: 11 }}>no staleness data</span>
      )}
      <span style={{ color: "var(--text-dim)", fontSize: 11 }}>served at {new Date(staleness.served_at).toISOString()}</span>
    </div>
  );
}

function QueryPanel({ title, children, onRun, loading, result }) {
  return (
    <div className="card section-gap">
      <div className="card-label">{title}</div>
      <div style={{ marginTop: 10 }}>{children}</div>
      <button className="btn btn-primary" style={{ marginTop: 12 }} onClick={onRun} disabled={loading}>
        {loading ? "QUERYING..." : "RUN QUERY"}
      </button>
      {result && (
        <>
          <StalenessTag staleness={result.staleness} />
          <div className="result-block" style={{ marginTop: 8 }}>
            {JSON.stringify(result.results, null, 2)}
          </div>
        </>
      )}
    </div>
  );
}

export default function LogQuery() {
  const today = new Date().toISOString().slice(0, 10);
  const weekAgo = new Date(Date.now() - 7 * 86400000).toISOString().slice(0, 16);
  const now = new Date().toISOString().slice(0, 16);

  const [q1Tier, setQ1Tier] = useState("strong");
  const [q1Start, setQ1Start] = useState(weekAgo);
  const [q1End, setQ1End] = useState(now);
  const [q1Loading, setQ1Loading] = useState(false);
  const [q1Result, setQ1Result] = useState(null);

  const [q2Tier, setQ2Tier] = useState("eventual");
  const [q2LogSet, setQ2LogSet] = useState("ACCESS");
  const [q2Start, setQ2Start] = useState(weekAgo);
  const [q2End, setQ2End] = useState(now);
  const [q2Loading, setQ2Loading] = useState(false);
  const [q2Result, setQ2Result] = useState(null);

  const [q7Tier, setQ7Tier] = useState("strong");
  const [q7Day, setQ7Day] = useState(today);
  const [q7Loading, setQ7Loading] = useState(false);
  const [q7Result, setQ7Result] = useState(null);

  async function runQ1() {
    setQ1Loading(true);
    try {
      const res = await api.logsPerType({ start: new Date(q1Start).toISOString(), end: new Date(q1End).toISOString(), tier: q1Tier });
      setQ1Result(res);
    } catch (e) {
      setQ1Result({ results: [], staleness: null, error: e.message });
    } finally {
      setQ1Loading(false);
    }
  }

  async function runQ2() {
    setQ2Loading(true);
    try {
      const res = await api.requestsPerDay({ logSet: q2LogSet, start: new Date(q2Start).toISOString(), end: new Date(q2End).toISOString(), tier: q2Tier });
      setQ2Result(res);
    } catch (e) {
      setQ2Result({ results: [], staleness: null, error: e.message });
    } finally {
      setQ2Loading(false);
    }
  }

  async function runQ7() {
    setQ7Loading(true);
    try {
      const res = await api.topUpvotedLogs({ day: q7Day, tier: q7Tier });
      setQ7Result(res);
    } catch (e) {
      setQ7Result({ results: [], staleness: null, error: e.message });
    } finally {
      setQ7Loading(false);
    }
  }

  return (
    <div>
      <div className="view-title">QUERY LOGS</div>

      <QueryPanel title="Q1 · LOGS PER ACTION TYPE" onRun={runQ1} loading={q1Loading} result={q1Result}>
        <div className="grid-3">
          <div className="field-group">
            <label className="field-label">TIER</label>
            <select className="field-select" value={q1Tier} onChange={e => setQ1Tier(e.target.value)}>
              {TIERS.map(t => <option key={t} value={t}>{t.toUpperCase()}</option>)}
            </select>
          </div>
          <div className="field-group">
            <label className="field-label">START</label>
            <input className="field-input" type="datetime-local" value={q1Start} onChange={e => setQ1Start(e.target.value)} />
          </div>
          <div className="field-group">
            <label className="field-label">END</label>
            <input className="field-input" type="datetime-local" value={q1End} onChange={e => setQ1End(e.target.value)} />
          </div>
        </div>
      </QueryPanel>

      <QueryPanel title="Q2 · REQUESTS PER DAY" onRun={runQ2} loading={q2Loading} result={q2Result}>
        <div className="grid-3">
          <div className="field-group">
            <label className="field-label">TIER</label>
            <select className="field-select" value={q2Tier} onChange={e => setQ2Tier(e.target.value)}>
              {TIERS.map(t => <option key={t} value={t}>{t.toUpperCase()}</option>)}
            </select>
          </div>
          <div className="field-group">
            <label className="field-label">LOG SET</label>
            <select className="field-select" value={q2LogSet} onChange={e => setQ2LogSet(e.target.value)}>
              {["ACCESS", "HDFS_DATAXCEIVER", "HDFS_NAMESYSTEM"].map(s => <option key={s} value={s}>{s}</option>)}
            </select>
          </div>
          <div className="field-group">
            <label className="field-label">START</label>
            <input className="field-input" type="datetime-local" value={q2Start} onChange={e => setQ2Start(e.target.value)} />
          </div>
        </div>
        <div className="field-group" style={{ maxWidth: 220 }}>
          <label className="field-label">END</label>
          <input className="field-input" type="datetime-local" value={q2End} onChange={e => setQ2End(e.target.value)} />
        </div>
      </QueryPanel>

      <QueryPanel title="Q7 · TOP UPVOTED LOGS" onRun={runQ7} loading={q7Loading} result={q7Result}>
        <div className="grid-2">
          <div className="field-group">
            <label className="field-label">TIER</label>
            <select className="field-select" value={q7Tier} onChange={e => setQ7Tier(e.target.value)}>
              {TIERS.map(t => <option key={t} value={t}>{t.toUpperCase()}</option>)}
            </select>
          </div>
          <div className="field-group">
            <label className="field-label">DAY (YYYY-MM-DD)</label>
            <input className="field-input" type="date" value={q7Day} onChange={e => setQ7Day(e.target.value)} />
          </div>
        </div>
      </QueryPanel>
    </div>
  );
}

