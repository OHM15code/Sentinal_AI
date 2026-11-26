import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { ArrowRight } from "lucide-react";
import LegalAssistantChat from "./LegalAssistantChat";

/* ── Confidence Bar ──────────────────────────────────────────────────── */
function ConfidenceBar({ value }) {
  const pct = Math.round((value ?? 0) * 100);
  return (
    <div>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          fontSize: 12,
          color: "#525252",
          marginBottom: 6,
        }}
      >
        <span className="mono-label">STATISTICAL ALIGNMENT CONFIDENCE</span>
        <span
          className="tabular-nums"
          style={{ fontWeight: 700, color: "#111111", fontSize: 14 }}
        >
          {pct}%
        </span>
      </div>
      <div
        style={{
          height: 6,
          background: "#e5e5e5",
          overflow: "hidden",
        }}
      >
        <div
          style={{
            height: "100%",
            width: `${pct}%`,
            background: "#111111",
            transition: "width 0.5s ease-out",
          }}
        />
      </div>
    </div>
  );
}

/* ── Predict Only Card ───────────────────────────────────────────────── */
function PredictCard({ data, incident, onGenerateComplaint }) {
  const pct = Math.round((data.confidence ?? 0) * 100);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
      <div
        className="card fade-up"
        style={{
          background: "#ffffff",
          border: "1px solid #e5e5e5",
          borderRadius: 0,
        }}
      >
        <div
          style={{
            padding: "14px 20px",
            background: "#f7f7f7",
            borderBottom: "1px solid #111111",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: 10,
          }}
        >
          <div>
            <div className="mono-label">[ OFFICIAL CASE CLASSIFICATION RECORD ]</div>
            <div style={{ fontSize: 15, fontWeight: 700, color: "#111111", marginTop: 2 }}>
              Primary Offence Classification (BNS)
            </div>
          </div>

          <span className={pct >= 80 ? "chip chip-navy" : "chip chip-slate"}>
            {pct >= 80 ? "HIGH CONFIDENCE" : "MODERATE CONFIDENCE"}
          </span>
        </div>

        <div style={{ padding: 20 }}>
          <div style={{ marginBottom: 18 }}>
            <div className="mono-label" style={{ marginBottom: 6 }}>
              IDENTIFIED PRIMARY CRIME CATEGORY
            </div>
            <div
              style={{
                fontSize: 26,
                fontWeight: 700,
                color: "#111111",
                letterSpacing: "-0.02em",
                textTransform: "uppercase",
              }}
            >
              {data.predicted_primary_type}
            </div>
          </div>

          <ConfidenceBar value={data.confidence} />

          {onGenerateComplaint && (
            <div
              style={{
                marginTop: 18,
                paddingTop: 16,
                borderTop: "1px solid #e5e5e5",
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                flexWrap: "wrap",
                gap: 12,
              }}
            >
              <div style={{ fontSize: 12, color: "#525252" }}>
                Transfer this classification and incident parameters into a formal complaint draft.
              </div>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() =>
                  onGenerateComplaint({
                    predictedCrime: data.predicted_primary_type,
                    confidence: data.confidence,
                    incident,
                  })
                }
              >
                <span>GENERATE POLICE COMPLAINT</span>
                <ArrowRight size={14} />
              </button>
            </div>
          )}
        </div>
      </div>

      <LegalAssistantChat
        predictedCrime={data.predicted_primary_type}
        confidence={data.confidence}
        incident={incident}
      />
    </div>
  );
}

/* ── Full Comprehensive Assessment Panel ─────────────────────────────── */
function FullResultsPanel({ data, incident, onGenerateComplaint }) {
  const [tab, setTab] = useState("legal");
  const pred = data.prediction ?? {};
  const expl = data.explanation ?? {};
  const kp = data.keypoints ?? {};
  const pct = Math.round((pred.confidence ?? 0) * 100);

  const tabs = [
    { id: "legal", label: "01 LEGAL ASSISTANT" },
    { id: "report", label: "02 INTELLIGENCE REPORT" },
    { id: "explanation", label: "03 LEGAL RATIONALE" },
    { id: "keypoints", label: "04 KEY FACTORS" },
  ];

  return (
    <div
      className="card fade-up"
      style={{
        background: "#ffffff",
        border: "1px solid #e5e5e5",
        borderRadius: 0,
      }}
    >
      {/* Summary Header */}
      <div
        style={{
          padding: "16px 20px",
          background: "#f7f7f7",
          borderBottom: "1px solid #e5e5e5",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: 10,
            marginBottom: 14,
          }}
        >
          <div>
            <div className="mono-label">[ STATUTORY INCIDENT ASSESSMENT COMPLETED ]</div>
            <div style={{ fontSize: 15, fontWeight: 700, color: "#111111", marginTop: 2 }}>
              Case Assessment Summary
            </div>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
            <span className="chip chip-slate">VERIFIED</span>
            {onGenerateComplaint && (
              <button
                type="button"
                className="btn btn-primary-sm"
                onClick={() =>
                  onGenerateComplaint({
                    predictedCrime: pred.predicted_primary_type,
                    confidence: pred.confidence,
                    incident,
                    explanationSummary: expl.decision_summary,
                  })
                }
              >
                <span>GENERATE COMPLAINT</span>
                <ArrowRight size={13} />
              </button>
            )}
          </div>
        </div>

        {/* 3 Metric Cards */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))",
            gap: 12,
          }}
        >
          <div style={{ background: "#ffffff", padding: "12px 14px", border: "1px solid #e5e5e5" }}>
            <div className="mono-label">CLASSIFIED OFFENCE</div>
            <div style={{ fontSize: 17, fontWeight: 700, color: "#111111", marginTop: 4 }}>
              {pred.predicted_primary_type ?? "—"}
            </div>
          </div>

          <div style={{ background: "#ffffff", padding: "12px 14px", border: "1px solid #e5e5e5" }}>
            <div className="mono-label">CONFIDENCE SCORE</div>
            <div className="tabular-nums" style={{ fontSize: 17, fontWeight: 700, color: "#111111", marginTop: 4 }}>
              {pct}% ({pct >= 80 ? "High" : "Moderate"})
            </div>
          </div>

          <div style={{ background: "#ffffff", padding: "12px 14px", border: "1px solid #e5e5e5" }}>
            <div className="mono-label">RISK ASSESSMENT</div>
            <div
              style={{
                fontSize: 14,
                fontWeight: 600,
                color: expl.risk_assessment?.toLowerCase().includes("high")
                  ? "#991b1b"
                  : "#111111",
                marginTop: 4,
              }}
            >
              {expl.risk_assessment ?? "Standard Threat Profile"}
            </div>
          </div>
        </div>
      </div>

      {/* Navigation Tabs */}
      <div
        style={{
          display: "flex",
          borderBottom: "1px solid #e5e5e5",
          background: "#ffffff",
          overflowX: "auto",
          padding: "0 20px",
          gap: 24,
        }}
      >
        {tabs.map(({ id, label }) => {
          const active = tab === id;
          return (
            <button
              key={id}
              type="button"
              onClick={() => setTab(id)}
              style={{
                padding: "12px 0",
                fontFamily: "var(--font-mono)",
                fontSize: 11,
                fontWeight: active ? 600 : 400,
                letterSpacing: "0.06em",
                color: active ? "#111111" : "#737373",
                background: "transparent",
                border: "none",
                borderBottom: active ? "2px solid #111111" : "2px solid transparent",
                cursor: "pointer",
                whiteSpace: "nowrap",
              }}
            >
              {label}
            </button>
          );
        })}
      </div>

      {/* Tab Contents */}
      <div style={{ padding: 20 }}>
        {tab === "legal" && (
          <LegalAssistantChat
            predictedCrime={pred.predicted_primary_type}
            confidence={pred.confidence}
            incident={incident}
          />
        )}

        {tab === "report" && (
          <div
            className="ia-prose"
            style={{
              background: "#f7f7f7",
              padding: 20,
              border: "1px solid #e5e5e5",
            }}
          >
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {data.formatted_report}
            </ReactMarkdown>
          </div>
        )}

        {tab === "explanation" && (
          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            <div style={{ background: "#f7f7f7", border: "1px solid #e5e5e5", padding: 16 }}>
              <div className="mono-label" style={{ color: "#111111", marginBottom: 6 }}>
                [ STATUTORY DECISION SUMMARY ]
              </div>
              <div style={{ fontSize: 13, color: "#262626", lineHeight: "20px" }}>
                {expl.decision_summary}
              </div>
            </div>

            {expl.primary_contributing_factors?.length > 0 && (
              <div>
                <div className="mono-label" style={{ color: "#111111", marginBottom: 8 }}>
                  [ KEY CONTRIBUTING ATTRIBUTES ]
                </div>
                <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                  {expl.primary_contributing_factors.map((f, i) => (
                    <div
                      key={i}
                      style={{
                        padding: "10px 14px",
                        background: "#ffffff",
                        border: "1px solid #e5e5e5",
                        fontSize: 13,
                        color: "#262626",
                      }}
                    >
                      {f}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {tab === "keypoints" && (
          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            {kp.key_takeaways?.length > 0 && (
              <div style={{ background: "#f7f7f7", border: "1px solid #e5e5e5", padding: 16 }}>
                <div className="mono-label" style={{ color: "#111111", marginBottom: 8 }}>
                  [ EXECUTIVE INVESTIGATION TAKEAWAYS ]
                </div>
                <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13, color: "#262626", lineHeight: "20px" }}>
                  {kp.key_takeaways.map((t, i) => (
                    <li key={i} style={{ marginBottom: 4 }}>
                      {t}
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {kp.keypoints?.length > 0 && (
              <div style={{ overflowX: "auto" }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th style={{ width: 140 }}>Category</th>
                      <th>Incident Detail</th>
                      <th>Classification Influence</th>
                    </tr>
                  </thead>
                  <tbody>
                    {kp.keypoints.map((item, i) => (
                      <tr key={i}>
                        <td>
                          <span className="chip chip-navy">{item.category}</span>
                        </td>
                        <td style={{ fontWeight: 600, color: "#111111" }}>{item.detail}</td>
                        <td style={{ color: "#525252" }}>{item.influence_on_prediction}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

/* ── Main Export ─────────────────────────────────────────────────────── */
export default function ResultsPanel({ results, incident, onGenerateComplaint }) {
  const { action, data } = results;
  return (
    <>
      {action === "predict" && (
        <PredictCard data={data} incident={incident} onGenerateComplaint={onGenerateComplaint} />
      )}
      {action === "full" && (
        <FullResultsPanel data={data} incident={incident} onGenerateComplaint={onGenerateComplaint} />
      )}
      {action === "keypoints" && (
        <FullResultsPanel
          data={{ prediction: {}, explanation: {}, keypoints: data, formatted_report: data.formatted_report }}
          incident={incident}
          onGenerateComplaint={onGenerateComplaint}
        />
      )}
    </>
  );
}
