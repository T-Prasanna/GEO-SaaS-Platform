"use client";
import { useState } from "react";
import Image from "next/image";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type AuditResult = {
  url: string;
  title: string;
  meta_description: string;
  headings: string[];
  image_urls: string[];
  json_ld_recommendation: object;
  schema_type: string;
  geo_readiness_score: number;
  geo_readiness_notes: string[];
};

function ScoreRing({ score }: { score: number }) {
  const color = score >= 80 ? "#22c55e" : score >= 50 ? "#f59e0b" : "#ef4444";
  const label = score >= 80 ? "Excellent" : score >= 50 ? "Needs Work" : "Poor";
  const r = 54;
  const circ = 2 * Math.PI * r;
  const dash = (score / 100) * circ;
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 24 }}>
      <div style={{ position: "relative", width: 130, height: 130 }}>
        <svg width="130" height="130" style={{ transform: "rotate(-90deg)" }}>
          <circle cx="65" cy="65" r={r} fill="none" stroke="#ede9fe" strokeWidth="10" />
          <circle cx="65" cy="65" r={r} fill="none" stroke={color} strokeWidth="10"
            strokeDasharray={`${dash} ${circ}`} strokeLinecap="round"
            style={{ transition: "stroke-dasharray 1s ease" }}
          />
        </svg>
        <div style={{ position: "absolute", inset: 0, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center" }}>
          <span style={{ fontSize: 28, fontWeight: 800, color }}>{score}</span>
          <span style={{ fontSize: 11, color: "#94a3b8", fontWeight: 500 }}>/ 100</span>
        </div>
      </div>
      <div>
        <div style={{ fontSize: 20, fontWeight: 700, color: "#0f172a" }}>GEO Readiness</div>
        <div style={{ display: "inline-block", marginTop: 6, padding: "3px 12px", borderRadius: 20, background: color + "22", color, fontSize: 13, fontWeight: 600 }}>{label}</div>
      </div>
    </div>
  );
}

export default function Home() {
  const [url, setUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<AuditResult | null>(null);
  const [error, setError] = useState("");

  async function runAudit() {
    setError(""); setResult(null); setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/audit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Audit failed");
      setResult(data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Unknown error");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ height: "100vh", display: "flex", flexDirection: "column", overflow: "hidden" }}>

      {/* Hero */}
      <div className="hero">
        <div className="hero-badge"><span>⚡</span> Powered by GEO Intelligence</div>
        <h1>GEO Audit Tool</h1>
        <p>Analyze any webpage for AI search citation readiness and get instant JSON-LD schema recommendations.</p>
        <div className="search-box">
          <input className="search-input" type="url" placeholder="https://example.com/page"
            value={url} onChange={(e) => setUrl(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && !loading && url && runAudit()}
          />
          <button className="audit-btn" onClick={runAudit} disabled={loading || !url}>
            {loading ? "Auditing…" : "Run Audit →"}
          </button>
        </div>
      </div>

      {/* Scrollable Results */}
      <div className="page-body">
        <div className="container">

          {error && <div className="error-box"><span>⚠️</span> {error}</div>}

          {loading && (
            <div className="loading-wrap">
              <div className="spinner" />
              <div className="loading-text">Analyzing page for GEO readiness…</div>
            </div>
          )}

          {result && !loading && (
            <div className="grid">

              <div className="card score-card">
                <ScoreRing score={result.geo_readiness_score} />
                <div className="score-notes">
                  {result.geo_readiness_notes.map((n, i) => (
                    <div className="score-note" key={i}>{n}</div>
                  ))}
                </div>
              </div>

              <div className="card">
                <div className="card-title"><span>📄</span> Page Information</div>
                <div className="info-row">
                  <span className="info-label">URL</span>
                  <span className="info-value"><a href={result.url} target="_blank" rel="noreferrer">{result.url}</a></span>
                </div>
                <div className="info-row">
                  <span className="info-label">Title</span>
                  <span className="info-value">{result.title || <em style={{ color: "#94a3b8" }}>Not found</em>}</span>
                </div>
                <div className="info-row">
                  <span className="info-label">Meta Description</span>
                  <span className="info-value">{result.meta_description || <em style={{ color: "#94a3b8" }}>Not found</em>}</span>
                </div>
                <div className="info-row">
                  <span className="info-label">Schema Type</span>
                  <span className="info-value"><span className="schema-badge">⬡ {result.schema_type}</span></span>
                </div>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 20 }}>
                <div className="card">
                  <div className="card-title"><span>🔤</span> Headings ({result.headings.length})</div>
                  {result.headings.length === 0
                    ? <p style={{ color: "#94a3b8", fontSize: 13 }}>No headings detected</p>
                    : <ul className="headings-list">
                        {result.headings.map((h, i) => (
                          <li className="heading-item" key={i}>
                            <span className="heading-num">{i + 1}</span>{h}
                          </li>
                        ))}
                      </ul>
                  }
                </div>
                <div className="card">
                  <div className="card-title"><span>🖼️</span> Images ({result.image_urls.length})</div>
                  {result.image_urls.length === 0
                    ? <p style={{ color: "#94a3b8", fontSize: 13 }}>No images detected</p>
                    : <div className="images-grid">
                        {result.image_urls.map((src, i) => (
                          <div className="img-wrap" key={i}>
                            <Image src={src} alt="" width={120} height={72} style={{ objectFit: "cover", display: "block" }} />
                          </div>
                        ))}
                      </div>
                  }
                </div>
              </div>

              <div className="card">
                <div className="card-title"><span>🧩</span> Recommended JSON-LD — {result.schema_type}</div>
                <p className="jsonld-hint">
                  Copy and paste this inside a <code>&lt;script type=&quot;application/ld+json&quot;&gt;</code> tag in your page <code>&lt;head&gt;</code> to improve AI citation readiness.
                </p>
                <pre className="jsonld-pre">{JSON.stringify(result.json_ld_recommendation, null, 2)}</pre>
              </div>

            </div>
          )}
        </div>
      </div>

    </div>
  );
}
