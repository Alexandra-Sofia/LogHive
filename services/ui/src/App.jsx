import { useState } from "react";
import ClusterHealth from "./views/ClusterHealth";
import FaultControl from "./views/FaultControl";
import LogSubmit from "./views/LogSubmit";
import LogQuery from "./views/LogQuery";
import "./App.css";

const VIEWS = [
  { id: "health", label: "CLUSTER HEALTH" },
  { id: "fault", label: "FAULT CONTROL" },
  { id: "submit", label: "INGEST LOG" },
  { id: "query", label: "QUERY LOGS" },
];

export default function App() {
  const [activeView, setActiveView] = useState("health");

  return (
    <div className="app">
      <header className="app-header">
        <div className="app-logo">
          <span className="logo-hex">⬡</span>
          <span className="logo-text">LOGHIVE</span>
          <span className="logo-sub">distributed log store</span>
        </div>
        <nav className="app-nav">
          {VIEWS.map((v) => (
            <button
              key={v.id}
              className={`nav-btn ${activeView === v.id ? "active" : ""}`}
              onClick={() => setActiveView(v.id)}
            >
              {v.label}
            </button>
          ))}
        </nav>
        <div className="app-status">
          <span className="status-dot" />
          <span className="status-label">LIVE</span>
        </div>
      </header>

      <main className="app-main">
        {activeView === "health" && <ClusterHealth />}
        {activeView === "fault" && <FaultControl />}
        {activeView === "submit" && <LogSubmit />}
        {activeView === "query" && <LogQuery />}
      </main>

      <footer className="app-footer">
        <span>LOGHIVE v1.0.0</span>
        <span>M125 · CLOUD COMPUTING · UNIVERSITY OF ATHENS</span>
        <span>kind + terraform + helm</span>
      </footer>
    </div>
  );
}

