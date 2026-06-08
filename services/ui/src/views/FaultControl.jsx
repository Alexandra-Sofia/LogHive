import { useState } from "react";
import { injector } from "../client";

const TARGETS = ["strong", "eventual"];
const POD_INDEXES = [0, 1, 2];
const SCENARIOS = [
  { id: "A", label: "A — Kill secondary (eventual)", desc: "Kill pod index 1 on target replica set. Measures staleness under degraded set." },
  { id: "B", label: "B — Network delay on primary", desc: "Apply 500ms delay on pod index 0. Measures write latency under strong consistency." },
  { id: "C", label: "C — Primary failover (strong)", desc: "Kill pod index 0 on strong replica set. Measures re-election time and availability gap." },
];

function ResultBox({ result }) {
  if (!result) return null;
  const cls = result.ok ? "ok" : "error";
  return (
    <div className={`result-block ${cls}`} style={{ marginTop: 12 }}>
      {result.ok ? "✓ " : "✗ "}{result.detail || JSON.stringify(result)}
    </div>
  );
}

function Section({ title, children }) {
  return (
    <div className="card section-gap">
      <div className="card-label">{title}</div>
      <div style={{ marginTop: 10 }}>{children}</div>
    </div>
  );
}

export default function FaultControl() {
  const [killing, setKilling] = useState(false);
  const [killResult, setKillResult] = useState(null);
  const [killTarget, setKillTarget] = useState("eventual");
  const [killIndex, setKillIndex] = useState(1);
  const [killAction, setKillAction] = useState("kill");

  const [delaying, setDelaying] = useState(false);
  const [delayResult, setDelayResult] = useState(null);
  const [delayTarget, setDelayTarget] = useState("strong");
  const [delayIndex, setDelayIndex] = useState(0);
  const [delayMs, setDelayMs] = useState(500);
  const [jitterMs, setJitterMs] = useState(50);

  const [dropping, setDropping] = useState(false);
  const [dropResult, setDropResult] = useState(null);
  const [dropTarget, setDropTarget] = useState("eventual");
  const [dropPercent, setDropPercent] = useState(30);

  const [scenarioRunning, setScenarioRunning] = useState(false);
  const [scenarioResult, setScenarioResult] = useState(null);
  const [selectedScenario, setSelectedScenario] = useState("A");
  const [scenarioTarget, setScenarioTarget] = useState("eventual");

  async function handleKill() {
    setKilling(true);
    setKillResult(null);
    try {
      const res = await injector.killPod({ target: killTarget, pod_index: killIndex, action: killAction });
      setKillResult(res);
    } catch (e) {
      setKillResult({ ok: false, detail: e.message });
    } finally {
      setKilling(false);
    }
  }

  async function handleDelay() {
    setDelaying(true);
    setDelayResult(null);
    try {
      const res = await injector.networkDelay({ target: delayTarget, pod_index: delayIndex, delay_ms: Number(delayMs), jitter_ms: Number(jitterMs) });
      setDelayResult(res);
    } catch (e) {
      setDelayResult({ ok: false, detail: e.message });
    } finally {
      setDelaying(false);
    }
  }

  async function handleClearDelay() {
    setDelaying(true);
    try {
      const res = await injector.networkDelay({ target: delayTarget, pod_index: delayIndex, delay_ms: 0, jitter_ms: 0 });
      setDelayResult(res);
    } catch (e) {
      setDelayResult({ ok: false, detail: e.message });
    } finally {
      setDelaying(false);
    }
  }

  async function handleDrop() {
    setDropping(true);
    setDropResult(null);
    try {
      const res = await injector.dropRequests({ target: dropTarget, drop_percent: Number(dropPercent) });
      setDropResult(res);
    } catch (e) {
      setDropResult({ ok: false, detail: e.message });
    } finally {
      setDropping(false);
    }
  }

  async function handleClearDrop() {
    setDropping(true);
    try {
      const res = await injector.dropRequests({ target: dropTarget, drop_percent: 0 });
      setDropResult(res);
    } catch (e) {
      setDropResult({ ok: false, detail: e.message });
    } finally {
      setDropping(false);
    }
  }

  async function handleScenario() {
    setScenarioRunning(true);
    setScenarioResult(null);
    try {
      const res = await injector.scenario({ scenario: selectedScenario, target: scenarioTarget });
      setScenarioResult(res);
    } catch (e) {
      setScenarioResult({ ok: false, detail: e.message });
    } finally {
      setScenarioRunning(false);
    }
  }

  return (
    <div>
      <div className="view-title">FAULT CONTROL</div>

      <Section title="POD KILL / RESTART">
        <div className="grid-3">
          <div className="field-group">
            <label className="field-label">TARGET</label>
            <select className="field-select" value={killTarget} onChange={e => setKillTarget(e.target.value)}>
              {TARGETS.map(t => <option key={t} value={t}>{t.toUpperCase()}</option>)}
            </select>
          </div>
          <div className="field-group">
            <label className="field-label">POD INDEX</label>
            <select className="field-select" value={killIndex} onChange={e => setKillIndex(Number(e.target.value))}>
              {POD_INDEXES.map(i => <option key={i} value={i}>{i} {i === 0 ? "(primary)" : "(secondary)"}</option>)}
            </select>
          </div>
          <div className="field-group">
            <label className="field-label">ACTION</label>
            <select className="field-select" value={killAction} onChange={e => setKillAction(e.target.value)}>
              <option value="kill">KILL</option>
              <option value="restart">RESTART</option>
            </select>
          </div>
        </div>
        <button className="btn btn-danger" onClick={handleKill} disabled={killing}>
          {killing ? "EXECUTING..." : "EXECUTE"}
        </button>
        <ResultBox result={killResult} />
      </Section>

      <Section title="NETWORK DELAY">
        <div className="grid-3" style={{ marginBottom: 12 }}>
          <div className="field-group">
            <label className="field-label">TARGET</label>
            <select className="field-select" value={delayTarget} onChange={e => setDelayTarget(e.target.value)}>
              {TARGETS.map(t => <option key={t} value={t}>{t.toUpperCase()}</option>)}
            </select>
          </div>
          <div className="field-group">
            <label className="field-label">POD INDEX</label>
            <select className="field-select" value={delayIndex} onChange={e => setDelayIndex(Number(e.target.value))}>
              {POD_INDEXES.map(i => <option key={i} value={i}>{i} {i === 0 ? "(primary)" : "(secondary)"}</option>)}
            </select>
          </div>
          <div className="field-group">
            <label className="field-label">DELAY (ms)</label>
            <input className="field-input" type="number" min={0} max={5000} value={delayMs} onChange={e => setDelayMs(e.target.value)} />
          </div>
        </div>
        <div className="field-group" style={{ maxWidth: 200, marginBottom: 12 }}>
          <label className="field-label">JITTER (ms)</label>
          <input className="field-input" type="number" min={0} max={1000} value={jitterMs} onChange={e => setJitterMs(e.target.value)} />
        </div>
        <div className="row">
          <button className="btn btn-danger" onClick={handleDelay} disabled={delaying}>
            {delaying ? "APPLYING..." : "APPLY DELAY"}
          </button>
          <button className="btn btn-ghost" onClick={handleClearDelay} disabled={delaying}>CLEAR</button>
        </div>
        <ResultBox result={delayResult} />
      </Section>

      <Section title="REQUEST DROP">
        <div className="grid-2" style={{ marginBottom: 12 }}>
          <div className="field-group">
            <label className="field-label">TARGET</label>
            <select className="field-select" value={dropTarget} onChange={e => setDropTarget(e.target.value)}>
              {TARGETS.map(t => <option key={t} value={t}>{t.toUpperCase()}</option>)}
            </select>
          </div>
          <div className="field-group">
            <label className="field-label">DROP %</label>
            <input className="field-input" type="number" min={0} max={100} value={dropPercent} onChange={e => setDropPercent(e.target.value)} />
          </div>
        </div>
        <div className="row">
          <button className="btn btn-danger" onClick={handleDrop} disabled={dropping}>
            {dropping ? "APPLYING..." : "APPLY DROP"}
          </button>
          <button className="btn btn-ghost" onClick={handleClearDrop} disabled={dropping}>CLEAR</button>
        </div>
        <ResultBox result={dropResult} />
      </Section>

      <Section title="EXPERIMENT SCENARIOS">
        {SCENARIOS.map(s => (
          <div
            key={s.id}
            onClick={() => setSelectedScenario(s.id)}
            className="row"
            style={{
              padding: "10px",
              marginBottom: 6,
              borderRadius: "var(--radius-sm)",
              border: `1px solid ${selectedScenario === s.id ? "var(--amber-dim)" : "var(--border)"}`,
              background: selectedScenario === s.id ? "var(--amber-glow)" : "transparent",
              cursor: "pointer",
            }}
          >
            <div>
              <div style={{ color: selectedScenario === s.id ? "var(--amber)" : "var(--text-primary)", fontSize: 12, marginBottom: 2 }}>{s.label}</div>
              <div style={{ color: "var(--text-dim)", fontSize: 11 }}>{s.desc}</div>
            </div>
          </div>
        ))}
        <div className="row" style={{ marginTop: 12 }}>
          <div className="field-group" style={{ marginBottom: 0, flex: 1 }}>
            <label className="field-label">TARGET TIER</label>
            <select className="field-select" value={scenarioTarget} onChange={e => setScenarioTarget(e.target.value)}>
              {TARGETS.map(t => <option key={t} value={t}>{t.toUpperCase()}</option>)}
            </select>
          </div>
          <button
            className="btn btn-primary"
            style={{ marginTop: 16 }}
            onClick={handleScenario}
            disabled={scenarioRunning}
          >
            {scenarioRunning ? "RUNNING..." : `RUN SCENARIO ${selectedScenario}`}
          </button>
        </div>
        <ResultBox result={scenarioResult} />
      </Section>
    </div>
  );
}

