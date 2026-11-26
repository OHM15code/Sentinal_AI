import { useState, useEffect } from "react";
import { api } from "./api";
import Masthead from "./components/Masthead";
import IncidentForm from "./components/IncidentForm";
import ResultsPanel from "./components/ResultsPanel";
import LegalAssistantChat from "./components/LegalAssistantChat";
import ComplaintGenerator from "./components/ComplaintGenerator";
import CrimeIntelligenceDashboard from "./components/CrimeIntelligence/CrimeIntelligenceDashboard";
import Footer from "./components/Footer";
import { DEFAULT_INCIDENT } from "./constants";
import { AlertTriangle, ArrowUpRight } from "lucide-react";

export default function App() {
  const [incident, setIncident] = useState(DEFAULT_INCIDENT);
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(false);
  const [activeAction, setActiveAction] = useState(null);
  const [results, setResults] = useState(null);
  const [error, setError] = useState(null);
  const [activeTab, setActiveTab] = useState("form");
  const [lastPrediction, setLastPrediction] = useState(null);
  const [complaintPrefill, setComplaintPrefill] = useState(null);

  const handleOpenComplaintGenerator = (prefill = null) => {
    if (prefill) {
      setComplaintPrefill({ ...prefill, stamp: Date.now() });
    }
    setActiveTab("complaint");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  useEffect(() => {
    const checkHealth = () =>
      api.health().then(setHealth).catch(() => setHealth(null));
    checkHealth();
    const id = setInterval(checkHealth, 15000);
    return () => clearInterval(id);
  }, []);

  const runAction = async (action) => {
    setLoading(true);
    setActiveAction(action);
    setError(null);
    try {
      let data;
      if (action === "predict") {
        data = await api.predict(incident);
        setLastPrediction({
          crime: data.predicted_primary_type,
          confidence: data.confidence,
        });
        if (
          incident.latitude >= 6 &&
          incident.latitude <= 37.6 &&
          incident.longitude >= 68 &&
          incident.longitude <= 97.6
        ) {
          api
            .recordSentinelIncident({
              crime_category: data.predicted_primary_type,
              month: incident.month,
              day_of_week: incident.day_of_week,
              hour: incident.hour,
              latitude: incident.latitude,
              longitude: incident.longitude,
              locality: incident.location_description,
              domestic: Boolean(incident.domestic),
              description_summary: incident.description,
              data_source: "sentinel_record",
            })
            .catch(() => {});
        }
      } else if (action === "full") {
        data = await api.predictAndExplain(incident);
        setLastPrediction({
          crime: data.prediction?.predicted_primary_type,
          confidence: data.prediction?.confidence,
        });
        if (
          data.prediction?.predicted_primary_type &&
          incident.latitude >= 6 &&
          incident.latitude <= 37.6 &&
          incident.longitude >= 68 &&
          incident.longitude <= 97.6
        ) {
          api
            .recordSentinelIncident({
              crime_category: data.prediction.predicted_primary_type,
              month: incident.month,
              day_of_week: incident.day_of_week,
              hour: incident.hour,
              latitude: incident.latitude,
              longitude: incident.longitude,
              locality: incident.location_description,
              domestic: Boolean(incident.domestic),
              description_summary: incident.description,
              data_source: "sentinel_record",
            })
            .catch(() => {});
        }
      } else if (action === "keypoints") {
        data = await api.extractKeypoints(incident);
      }
      setResults({ action, data });
      setActiveTab("results");
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const MODULES = [
    {
      index: "01",
      caption: "[ COMPLAINT GENERATOR ]",
      title: "FIR & Complaint Drafting",
      description:
        "Generate structured police complaints and Section 173 BNSS FIR applications from incident parameters.",
      actionLabel: "OPEN MODULE",
      onClick: () => handleOpenComplaintGenerator(null),
    },
    {
      index: "02",
      caption: "[ LEGAL ASSISTANT ]",
      title: "Indian Legal Consultation",
      description:
        "Statutory guidance grounded in Bharatiya Nyaya Sanhita, BNSS, BSA 2023, and the IT Act.",
      actionLabel: "CONSULT DESK",
      onClick: () => {
        setActiveTab("legal");
        window.scrollTo({ top: 0, behavior: "smooth" });
      },
    },
    {
      index: "03",
      caption: "[ CRIME INTELLIGENCE ]",
      title: "Geospatial Hotspot Analysis",
      description:
        "DBSCAN spatial clustering, density heatmaps, and temporal crime trend diagnostics.",
      actionLabel: "EXPLORE DATA",
      onClick: () => {
        setActiveTab("intelligence");
        window.scrollTo({ top: 0, behavior: "smooth" });
      },
    },
  ];

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        minHeight: "100vh",
        background: "#ffffff",
        color: "#111111",
        fontFamily: "var(--font-sans)",
      }}
    >
      <Masthead
        health={health}
        activeTab={activeTab}
        onSelectTab={setActiveTab}
      />

      <main
        id="main-content"
        style={{
          flex: 1,
          width: "100%",
          maxWidth: 1200,
          margin: "0 auto",
          padding: "32px 24px 64px",
          display: "flex",
          flexDirection: "column",
          gap: 40,
        }}
      >
        {/* ── Error Banner ─────────────────────────────────────────────── */}
        {error && (
          <div
            className="fade-up"
            style={{
              padding: "12px 16px",
              background: "#fafafa",
              border: "1px solid #e5e5e5",
              borderLeft: "3px solid #991b1b",
              fontSize: 13,
              color: "#991b1b",
              display: "flex",
              gap: 10,
              alignItems: "center",
            }}
          >
            <AlertTriangle size={16} style={{ flexShrink: 0 }} />
            <div>
              <span className="mono-label" style={{ color: "#991b1b", marginRight: 8 }}>
                [ SYSTEM ERROR ]
              </span>
              {error}
            </div>
          </div>
        )}

        {/* ── TAB 1: Incident Assessment Form & Case Results ───────────── */}
        {activeTab === "form" && (
          <div style={{ display: "flex", flexDirection: "column", gap: 48 }}>
            {/* Editorial Hero */}
            <section style={{ paddingTop: 16, paddingBottom: 8 }}>
              <h1
                style={{
                  margin: 0,
                  fontSize: "clamp(3.25rem, 8vw, 6.25rem)",
                  fontWeight: 700,
                  lineHeight: 0.9,
                  letterSpacing: "-0.045em",
                  textTransform: "uppercase",
                  color: "#111111",
                }}
              >
                SENTINEL AI
                <br />
                CRIME
                <br />
                INTELLIGENCE
                <br />
                PORTAL
              </h1>
            </section>

            {/* Editorial [ MANDATE ] Row */}
            <section className="editorial-split" style={{ paddingBottom: 16 }}>
              <div>
                <span className="mono-label">[ MANDATE ]</span>
              </div>
              <div>
                <p
                  style={{
                    margin: 0,
                    fontSize: 13,
                    lineHeight: "20px",
                    color: "#262626",
                    maxWidth: 440,
                  }}
                >
                  Sentinel AI provides deterministic offence classification,
                  statutory mapping under BNS, BNSS, and BSA 2023, geospatial
                  hotspot detection, and formal complaint drafting. Financial
                  cyber fraud must be reported via helpline 1930 within one
                  hour.
                </p>
              </div>
            </section>

            {/* 3-Column No-Image Module Grid */}
            <section
              style={{
                borderTop: "1px solid #e5e5e5",
                paddingTop: 24,
              }}
            >
              <div className="editorial-three">
                {MODULES.map((mod) => (
                  <div
                    key={mod.index}
                    style={{ display: "flex", flexDirection: "column", gap: 10 }}
                  >
                    <button
                      type="button"
                      onClick={mod.onClick}
                      style={{
                        background: "#f7f7f7",
                        border: "1px solid #e5e5e5",
                        padding: "24px 20px",
                        minHeight: 190,
                        display: "flex",
                        flexDirection: "column",
                        justifyContent: "space-between",
                        alignItems: "flex-start",
                        textAlign: "left",
                        cursor: "pointer",
                        transition: "border-color 0.15s, background 0.15s",
                      }}
                      onMouseEnter={(e) => {
                        e.currentTarget.style.borderColor = "#111111";
                        e.currentTarget.style.background = "#ffffff";
                      }}
                      onMouseLeave={(e) => {
                        e.currentTarget.style.borderColor = "#e5e5e5";
                        e.currentTarget.style.background = "#f7f7f7";
                      }}
                    >
                      <div style={{ width: "100%", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                        <span
                          className="tabular-nums"
                          style={{
                            fontFamily: "var(--font-mono)",
                            fontSize: 11,
                            fontWeight: 600,
                            color: "#737373",
                          }}
                        >
                          /{mod.index}
                        </span>
                        <ArrowUpRight size={15} color="#111111" />
                      </div>

                      <div>
                        <div
                          style={{
                            fontSize: 16,
                            fontWeight: 700,
                            letterSpacing: "-0.02em",
                            color: "#111111",
                            marginBottom: 8,
                          }}
                        >
                          {mod.title}
                        </div>
                        <div
                          style={{
                            fontSize: 12,
                            lineHeight: "18px",
                            color: "#525252",
                          }}
                        >
                          {mod.description}
                        </div>
                      </div>

                      <span
                        style={{
                          fontFamily: "var(--font-mono)",
                          fontSize: 10,
                          fontWeight: 600,
                          letterSpacing: "0.08em",
                          color: "#111111",
                        }}
                      >
                        {mod.actionLabel}
                      </span>
                    </button>

                    <span className="mono-label">{mod.caption}</span>
                  </div>
                ))}
              </div>
            </section>

            {/* Operational Incident Assessment Form */}
            <section
              style={{
                borderTop: "1px solid #e5e5e5",
                paddingTop: 32,
                display: "flex",
                flexDirection: "column",
                gap: 24,
              }}
            >
              <IncidentForm
                incident={incident}
                onChange={setIncident}
                onAction={runAction}
                loading={loading}
                activeAction={activeAction}
              />
            </section>

            {/* Bottom Stacked Directory Links */}
            <section
              className="editorial-split"
              style={{
                borderTop: "1px solid #e5e5e5",
                paddingTop: 40,
                paddingBottom: 16,
              }}
            >
              <div>
                <span className="mono-label">[ DIRECTORIES ]</span>
              </div>
              <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-start", gap: 4 }}>
                <button
                  type="button"
                  className="editorial-link-stack"
                  onClick={() => {
                    setActiveTab("helplines");
                    window.scrollTo({ top: 0, behavior: "smooth" });
                  }}
                >
                  HELPLINES
                </button>
                <button
                  type="button"
                  className="editorial-link-stack"
                  onClick={() => {
                    setActiveTab("laws");
                    window.scrollTo({ top: 0, behavior: "smooth" });
                  }}
                >
                  STATUTES
                </button>
                <button
                  type="button"
                  className="editorial-link-stack"
                  onClick={() => {
                    setActiveTab("legal");
                    window.scrollTo({ top: 0, behavior: "smooth" });
                  }}
                >
                  LEGAL DESK
                </button>
              </div>
            </section>
          </div>
        )}

        {/* ── TAB: Assessment Results Page ─────────────────────────────── */}
        {activeTab === "results" && results && (
          <div className="fade-up" style={{ display: "flex", flexDirection: "column", gap: 24 }}>
            <div
              style={{
                borderBottom: "1px solid #e5e5e5",
                paddingBottom: 16,
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                flexWrap: "wrap",
                gap: 12,
              }}
            >
              <div>
                <div className="mono-label">[ ASSESSMENT OUTPUT ]</div>
                <h2
                  style={{
                    margin: "4px 0 0",
                    fontSize: 22,
                    fontWeight: 700,
                    letterSpacing: "-0.02em",
                    textTransform: "uppercase",
                    color: "#111111",
                  }}
                >
                  Classification &amp; Statutory Analysis
                </h2>
              </div>

              <button
                type="button"
                className="btn btn-secondary-sm"
                onClick={() => {
                  setActiveTab("form");
                  window.scrollTo({ top: 0, behavior: "smooth" });
                }}
              >
                ← BACK TO ASSESSMENT
              </button>
            </div>

            <ResultsPanel
              results={results}
              incident={incident}
              onGenerateComplaint={handleOpenComplaintGenerator}
            />
          </div>
        )}

        {/* ── TAB: FIR & Complaint Generator ───────────────────────────── */}
        {activeTab === "complaint" && (
          <ComplaintGenerator prefillData={complaintPrefill} />
        )}

        {/* ── TAB: Crime Intelligence & Hotspot Detection ──────────────── */}
        {activeTab === "intelligence" && <CrimeIntelligenceDashboard />}

        {/* ── TAB: AI Indian Legal Assistant ───────────────────────────── */}
        {activeTab === "legal" && (
          <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
            <div
              style={{
                borderBottom: "1px solid #e5e5e5",
                paddingBottom: 14,
                display: "flex",
                alignItems: "baseline",
                justifyContent: "space-between",
                flexWrap: "wrap",
                gap: 12,
              }}
            >
              <div>
                <div className="mono-label">[ LEGAL CONSULTATION DESK ]</div>
                <h2
                  style={{
                    margin: "4px 0 0",
                    fontSize: 22,
                    fontWeight: 700,
                    letterSpacing: "-0.02em",
                    color: "#111111",
                  }}
                >
                  AI Indian Legal Assistant
                </h2>
              </div>
              <span className="mono-label">
                MODEL: QWEN-INDIANLEGAL-INSTRUCT-V2
              </span>
            </div>

            <LegalAssistantChat
              predictedCrime={lastPrediction?.crime || incident?.description || null}
              confidence={lastPrediction?.confidence || null}
              incident={incident}
            />
          </div>
        )}

        {/* ── TAB: Statutory Penal Code & Provisions Directory ─────────── */}
        {activeTab === "laws" && (
          <div className="fade-up" style={{ display: "flex", flexDirection: "column", gap: 28 }}>
            <div className="editorial-split" style={{ borderBottom: "1px solid #e5e5e5", paddingBottom: 20 }}>
              <div>
                <span className="mono-label">[ STATUTORY DIGEST ]</span>
              </div>
              <div>
                <h2
                  style={{
                    margin: 0,
                    fontSize: 24,
                    fontWeight: 700,
                    letterSpacing: "-0.03em",
                    textTransform: "uppercase",
                    color: "#111111",
                  }}
                >
                  INDIAN CRIMINAL JUSTICE LEGISLATION (2023–2024)
                </h2>
              </div>
            </div>

            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
                gap: 20,
              }}
            >
              {[
                {
                  num: "01",
                  title: "Bharatiya Nyaya Sanhita (BNS), 2023",
                  body: "Replaces the Indian Penal Code (IPC), 1860. Defines substantive criminal offences including Theft (Sec 303), Robbery & Snatching (Sec 304/309), Cheating & Fraud (Sec 318), Hurt (Sec 115), and Domestic Harassment (Sec 85).",
                },
                {
                  num: "02",
                  title: "Bharatiya Nagarik Suraksha Sanhita (BNSS), 2023",
                  body: "Replaces the Code of Criminal Procedure (CrPC), 1973. Mandates FIR registration (Sec 173), Zero-FIR filing at any police station, mandatory free FIR copies for informants (Sec 173(2)), and forensic visits for serious offences (Sec 176).",
                },
                {
                  num: "03",
                  title: "Bharatiya Sakshya Adhiniyam (BSA), 2023",
                  body: "Replaces the Indian Evidence Act (IEA), 1872. Recognizes electronic records, digital signatures, server logs, SMS/messaging records, and CCTV recordings as primary admissible evidence under Sections 61 and 63.",
                },
                {
                  num: "04",
                  title: "Information Technology Act, 2000",
                  body: "Governs cyber offences, unauthorized computer access (Sec 43/66), identity theft (Sec 66C), and cheating by personation via computer resources (Sec 66D). Backed by the National Cybercrime Reporting Portal.",
                },
              ].map((statute) => (
                <div
                  key={statute.num}
                  style={{
                    background: "#ffffff",
                    border: "1px solid #e5e5e5",
                    padding: 24,
                  }}
                >
                  <div className="mono-label" style={{ marginBottom: 10 }}>
                    [ {statute.num} ]
                  </div>
                  <div
                    style={{
                      fontWeight: 700,
                      color: "#111111",
                      fontSize: 15,
                      marginBottom: 10,
                      letterSpacing: "-0.01em",
                    }}
                  >
                    {statute.title}
                  </div>
                  <p
                    style={{
                      fontSize: 13,
                      color: "#404040",
                      lineHeight: "20px",
                      margin: 0,
                    }}
                  >
                    {statute.body}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* ── TAB: Citizen Emergency Helplines ─────────────────────────── */}
        {activeTab === "helplines" && (
          <div className="fade-up" style={{ display: "flex", flexDirection: "column", gap: 28 }}>
            <div className="editorial-split" style={{ borderBottom: "1px solid #e5e5e5", paddingBottom: 20 }}>
              <div>
                <span className="mono-label">[ 24X7 DIRECTORY ]</span>
              </div>
              <div>
                <h2
                  style={{
                    margin: 0,
                    fontSize: 24,
                    fontWeight: 700,
                    letterSpacing: "-0.03em",
                    textTransform: "uppercase",
                    color: "#111111",
                  }}
                >
                  NATIONAL EMERGENCY &amp; ASSISTANCE HELPLINES
                </h2>
              </div>
            </div>

            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))",
                gap: 20,
              }}
            >
              {[
                {
                  number: "112",
                  tag: "24X7 TOLL-FREE",
                  title: "National Emergency Response System (NERS)",
                  desc: "Unified emergency number across all States & UTs for immediate Police, Fire, and Medical assistance.",
                },
                {
                  number: "1930",
                  tag: "NATIONAL CYBER HELPLINE",
                  title: "Cyber Financial Fraud Reporting",
                  desc: "Report unauthorized UPI, card, or net banking fraud within the Golden Hour to freeze funds across banking channels.",
                },
                {
                  number: "1091 / 181",
                  tag: "WOMEN IN DISTRESS",
                  title: "Women Helpline & Domestic Violence Support",
                  desc: "Emergency police dispatch, shelter, and legal counseling under the Protection of Women from Domestic Violence Act.",
                },
                {
                  number: "15100",
                  tag: "FREE LEGAL AID",
                  title: "NALSA National Legal Services Tele-Law",
                  desc: "Constitutional right to free legal representation, advice, and assistance for victims and eligible citizens.",
                },
              ].map((h) => (
                <div
                  key={h.number}
                  style={{
                    background: "#ffffff",
                    border: "1px solid #e5e5e5",
                    padding: 24,
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      marginBottom: 14,
                    }}
                  >
                    <span
                      className="tabular-nums"
                      style={{
                        fontSize: 28,
                        fontWeight: 700,
                        letterSpacing: "-0.03em",
                        color: "#111111",
                      }}
                    >
                      {h.number}
                    </span>
                    <span className="chip chip-slate">{h.tag}</span>
                  </div>
                  <div
                    style={{
                      fontWeight: 700,
                      color: "#111111",
                      fontSize: 14,
                      marginBottom: 6,
                    }}
                  >
                    {h.title}
                  </div>
                  <p style={{ fontSize: 12, color: "#525252", margin: 0, lineHeight: "18px" }}>
                    {h.desc}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}
      </main>

      <Footer />
    </div>
  );
}
