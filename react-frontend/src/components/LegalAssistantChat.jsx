import { useState, useEffect, useRef } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Scale,
  Send,
  Trash2,
  PhoneCall,
  ShieldAlert,
  HelpCircle,
  FileText,
  CheckCircle2,
  AlertTriangle,
  Bot,
  User,
  Sparkles,
  RefreshCw,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  BookOpen,
} from "lucide-react";
import { api } from "../api";

export default function LegalAssistantChat({
  predictedCrime,
  confidence,
  incident,
  autoLoadGuidance = true,
}) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [initialLoading, setInitialLoading] = useState(false);
  const [suggestedQuestions, setSuggestedQuestions] = useState([]);
  const [legalProvisions, setLegalProvisions] = useState([]);
  const [recommendedSteps, setRecommendedSteps] = useState([]);
  const [showProvisionsDrawer, setShowProvisionsDrawer] = useState(true);
  const [sessionId] = useState(() => "session_" + Math.random().toString(36).substring(2, 10));

  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);
  const lastLoadedCrimeRef = useRef(null);

  // Auto-scroll to bottom of chat
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, loading]);

  // Initial welcome message
  const WELCOME_MESSAGE = {
    role: "assistant",
    content: `**Hello! I am your AI Indian Legal Assistant.** 

I can help you understand your legal situation under modern Indian laws (including the **Bharatiya Nyaya Sanhita (BNS)**, **Bharatiya Nagarik Suraksha Sanhita (BNSS)**, and the **Information Technology Act**), explain possible legal provisions, and guide you through immediate next steps based on your incident report.

How can I help you today?`,
    timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
  };

  // Load initial welcome or fetch crime-specific legal guidance
  useEffect(() => {
    if (!predictedCrime) {
      if (messages.length === 0) {
        setMessages([WELCOME_MESSAGE]);
        setSuggestedQuestions([
          "How do I file an FIR under BNSS?",
          "What is a Zero FIR and when can I use it?",
          "What immediate steps should I take if a crime occurs?",
          "How can I access free legal aid in India?",
        ]);
      }
      return;
    }

    // If predicted crime changed, automatically fetch tailored legal guidance
    if (predictedCrime && predictedCrime !== lastLoadedCrimeRef.current && autoLoadGuidance) {
      lastLoadedCrimeRef.current = predictedCrime;
      loadGuidanceForCrime(predictedCrime);
    }
  }, [predictedCrime]);

  const loadGuidanceForCrime = async (crimeType) => {
    setInitialLoading(true);
    try {
      const guidance = await api.getLegalGuidance({
        predicted_crime: crimeType,
        incident_description: incident?.description || "",
        confidence: confidence || null,
        location_description: incident?.location_description || "",
        domestic: Boolean(incident?.domestic),
        session_id: sessionId,
      });

      setLegalProvisions(guidance.legal_provisions || []);
      setRecommendedSteps(guidance.recommended_steps || []);
      setSuggestedQuestions(guidance.suggested_questions || []);

      setMessages([
        WELCOME_MESSAGE,
        {
          role: "assistant",
          content: guidance.answer,
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
          isInitialGuidance: true,
        },
      ]);
    } catch (e) {
      // Graceful fallback if network fails
      setMessages([
        WELCOME_MESSAGE,
        {
          role: "assistant",
          content: `### ⚖️ Legal Guidance for ${crimeType}\n\nBased on the predicted category **${crimeType}**, you are advised to document all relevant facts, preserve evidence, and approach the nearest police station or dial **112**. What specific legal question can I answer for you?`,
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
    } finally {
      setInitialLoading(false);
    }
  };

  const handleSend = async (textToSend) => {
    const query = (textToSend || input).trim();
    if (!query || loading) return;

    const userMsg = {
      role: "user",
      content: query,
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const historyForApi = messages.map((m) => ({
        role: m.role,
        content: m.content,
        timestamp: m.timestamp,
      }));

      const res = await api.chat({
        message: query,
        predicted_crime: predictedCrime || null,
        incident_description: incident?.description || null,
        confidence: confidence || null,
        history: historyForApi,
        session_id: sessionId,
      });

      const assistantMsg = {
        role: "assistant",
        content: res.answer,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      };

      setMessages((prev) => [...prev, assistantMsg]);
      if (res.suggested_questions?.length) {
        setSuggestedQuestions(res.suggested_questions);
      }
      if (res.legal_provisions?.length) {
        setLegalProvisions(res.legal_provisions);
      }
      if (res.recommended_steps?.length) {
        setRecommendedSteps(res.recommended_steps);
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `⚠️ **Unable to complete response:** ${err.message}. Please verify your network connection or try asking again.`,
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleClearChat = async () => {
    try {
      await api.clearChat(sessionId);
    } catch (_) {}
    setMessages([WELCOME_MESSAGE]);
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div
      className="card fade-up"
      style={{
        display: "flex",
        flexDirection: "column",
        background: "var(--color-surface)",
        border: "1px solid var(--color-border-crisp)",
        borderRadius: 12,
        overflow: "hidden",
        boxShadow: "var(--shadow-float)",
      }}
    >
      {/* ── Header: Brand & Model Identifier ─────────────────────────────── */}
      <div
        style={{
          padding: "16px 24px",
          background: "linear-gradient(135deg, #0a1f44 0%, #0f2d59 100%)",
          color: "#ffffff",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 12,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <div
            style={{
              width: 38,
              height: 38,
              borderRadius: 8,
              background: "rgba(255, 255, 255, 0.12)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              border: "1px solid rgba(255, 255, 255, 0.2)",
            }}
          >
            <Scale size={20} color="#f8fafc" />
          </div>
          <div>
            <div style={{ fontSize: 11, fontWeight: 700, color: "#fbbf24", letterSpacing: "0.04em", textTransform: "uppercase" }}>
              STATUTORY LEGAL ADVISORY
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <span
                style={{
                  fontFamily: "var(--font-sans)",
                  fontSize: 16,
                  fontWeight: 800,
                  letterSpacing: "-0.01em",
                  color: "#ffffff",
                }}
              >
                AI Indian Legal Assistance Portal
              </span>
              <span
                style={{
                  fontSize: 10,
                  fontWeight: 700,
                  padding: "2px 8px",
                  borderRadius: 4,
                  background: "rgba(251, 191, 36, 0.2)",
                  border: "1px solid rgba(251, 191, 36, 0.4)",
                  color: "#fde047",
                  letterSpacing: "0.04em",
                  textTransform: "uppercase",
                }}
              >
                BNS • BNSS • BSA 2023
              </span>
            </div>
            <div style={{ fontSize: 11, color: "#93c5fd", marginTop: 2, display: "flex", gap: 8, alignItems: "center" }}>
              <span>Approved Model: <code style={{ color: "#dbeafe", fontWeight: 600 }}>kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2</code></span>
              <span>•</span>
              <span>NALSA Guidelines Compliant</span>
            </div>
          </div>
        </div>

        {/* Header Action controls */}
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          {predictedCrime && (
            <div
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: 6,
                background: "rgba(255, 255, 255, 0.1)",
                border: "1px solid rgba(255, 255, 255, 0.2)",
                padding: "4px 10px",
                borderRadius: 6,
                fontSize: 12,
              }}
            >
              <ShieldAlert size={13} color="#fde047" />
              <span style={{ color: "#f8fafc", fontWeight: 600 }}>
                {predictedCrime}
              </span>
              {confidence && (
                <span style={{ color: "#cbd5e1", fontSize: 11 }}>
                  ({Math.round(confidence * 100)}%)
                </span>
              )}
            </div>
          )}

          <button
            onClick={handleClearChat}
            title="Clear Chat History"
            style={{
              background: "rgba(255, 255, 255, 0.08)",
              border: "1px solid rgba(255, 255, 255, 0.2)",
              color: "#e2e8f0",
              padding: "6px 10px",
              borderRadius: 6,
              fontSize: 12,
              fontWeight: 500,
              cursor: "pointer",
              display: "flex",
              alignItems: "center",
              gap: 5,
              transition: "all 0.2s",
            }}
            onMouseOver={(e) => (e.currentTarget.style.background = "rgba(255, 255, 255, 0.18)")}
            onMouseOut={(e) => (e.currentTarget.style.background = "rgba(255, 255, 255, 0.08)")}
          >
            <Trash2 size={13} />
            <span>Clear</span>
          </button>
        </div>
      </div>

      {/* ── Emergency National Helplines Bar ──────────────────────────────── */}
      <div
        style={{
          background: "#f8fafc",
          borderBottom: "1px solid var(--color-border-subtle)",
          padding: "10px 24px",
          display: "flex",
          alignItems: "center",
          gap: 16,
          flexWrap: "wrap",
          fontSize: 12,
        }}
      >
        <span style={{ fontWeight: 700, color: "var(--color-nav)", display: "flex", alignItems: "center", gap: 5 }}>
          <PhoneCall size={13} color="#b91c1c" />
          Emergency Toll-Free:
        </span>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <span style={{ background: "#fee2e2", border: "1px solid #fecaca", padding: "2px 8px", borderRadius: 4, color: "#991b1b", fontWeight: 600 }}>
            🚨 Police: 112
          </span>
          <span style={{ background: "#fef3c7", border: "1px solid #fde68a", padding: "2px 8px", borderRadius: 4, color: "#92400e", fontWeight: 600 }}>
            💻 Cyber Fraud: 1930
          </span>
          <span style={{ background: "#f3e8ff", border: "1px solid #e9d5ff", padding: "2px 8px", borderRadius: 4, color: "#6b21a8", fontWeight: 600 }}>
            🛡️ Women Helpline: 1091
          </span>
          <span style={{ background: "#e0f2fe", border: "1px solid #bae6fd", padding: "2px 8px", borderRadius: 4, color: "#075985", fontWeight: 600 }}>
            ⚖️ NALSA Legal Aid: 15100
          </span>
        </div>
      </div>

      {/* ── Collapsible Statutory Provisions & Action Steps Drawer ───────── */}
      {(legalProvisions.length > 0 || recommendedSteps.length > 0) && (
        <div
          style={{
            background: "#f1f5f9",
            borderBottom: "1px solid var(--color-border-crisp)",
            transition: "all 0.3s ease",
          }}
        >
          <div
            onClick={() => setShowProvisionsDrawer((v) => !v)}
            style={{
              padding: "10px 24px",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              cursor: "pointer",
              userSelect: "none",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 13, fontWeight: 700, color: "var(--color-nav)" }}>
              <BookOpen size={15} color="var(--color-nav)" />
              <span>Statutory Legal Provisions & Immediate Protocol</span>
              <span className="chip chip-amber" style={{ height: 20, fontSize: 10, padding: "0 6px" }}>
                {legalProvisions.length} Sections
              </span>
            </div>
            <div style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 12, color: "var(--color-text-muted)" }}>
              <span>{showProvisionsDrawer ? "Collapse" : "Expand Overview"}</span>
              {showProvisionsDrawer ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
            </div>
          </div>

          {showProvisionsDrawer && (
            <div
              style={{
                padding: "0 24px 16px 24px",
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
                gap: 16,
              }}
            >
              {/* Applicable Sections */}
              <div
                style={{
                  background: "#ffffff",
                  padding: "12px 16px",
                  borderRadius: 8,
                  border: "1px solid var(--color-border-subtle)",
                }}
              >
                <div style={{ fontSize: 12, fontWeight: 700, color: "var(--color-nav)", marginBottom: 8, textTransform: "uppercase", letterSpacing: "0.03em" }}>
                  Applicable Indian Legal Sections
                </div>
                <ul style={{ margin: 0, paddingLeft: 16, fontSize: 13, color: "var(--color-text-secondary)", lineHeight: "20px" }}>
                  {legalProvisions.map((prov, i) => (
                    <li key={i} style={{ marginBottom: 4 }}>
                      <strong style={{ color: "var(--color-text-primary)" }}>{prov.split(" — ")[0]}</strong>
                      {prov.includes(" — ") && <span> — {prov.split(" — ")[1]}</span>}
                    </li>
                  ))}
                </ul>
              </div>

              {/* Immediate Steps */}
              <div
                style={{
                  background: "#ffffff",
                  padding: "12px 16px",
                  borderRadius: 8,
                  border: "1px solid var(--color-border-subtle)",
                }}
              >
                <div style={{ fontSize: 12, fontWeight: 700, color: "var(--color-green)", marginBottom: 8, textTransform: "uppercase", letterSpacing: "0.03em" }}>
                  Immediate Action Checklist
                </div>
                <ul style={{ margin: 0, paddingLeft: 16, fontSize: 13, color: "var(--color-text-secondary)", lineHeight: "20px" }}>
                  {recommendedSteps.map((step, i) => (
                    <li key={i} style={{ marginBottom: 4 }}>
                      {step}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ── Main Chat Stream Area ─────────────────────────────────────────── */}
      <div
        style={{
          minHeight: 320,
          maxHeight: 460,
          overflowY: "auto",
          padding: "20px 24px",
          display: "flex",
          flexDirection: "column",
          gap: 16,
          background: "#fafbfc",
        }}
      >
        {initialLoading && (
          <div
            style={{
              padding: "16px",
              background: "#eff6ff",
              border: "1px solid #bfdbfe",
              borderRadius: 8,
              display: "flex",
              alignItems: "center",
              gap: 12,
              fontSize: 14,
              color: "#1e40af",
            }}
          >
            <RefreshCw size={18} style={{ animation: "spin 1.2s linear infinite" }} />
            <span>Analyzing incident with <strong>Qwen-IndianLegal-Instruct-v2</strong> and preparing statutory advice...</span>
          </div>
        )}

        {messages.map((msg, index) => {
          const isUser = msg.role === "user";
          return (
            <div
              key={index}
              style={{
                display: "flex",
                justifyContent: isUser ? "flex-end" : "flex-start",
                gap: 10,
                alignItems: "flex-start",
              }}
            >
              {!isUser && (
                <div
                  style={{
                    width: 32,
                    height: 32,
                    borderRadius: "50%",
                    background: "var(--color-nav)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    flexShrink: 0,
                    marginTop: 2,
                  }}
                >
                  <Scale size={16} color="#ffffff" />
                </div>
              )}

              <div
                style={{
                  maxWidth: isUser ? "75%" : "88%",
                  padding: "14px 18px",
                  borderRadius: isUser ? "14px 14px 2px 14px" : "14px 14px 14px 2px",
                  background: isUser ? "var(--color-nav)" : "#ffffff",
                  color: isUser ? "#ffffff" : "var(--color-text-primary)",
                  border: isUser ? "none" : "1px solid var(--color-border-crisp)",
                  boxShadow: isUser
                    ? "0 2px 6px rgba(10,31,68,0.2)"
                    : "0 1px 3px rgba(0,0,0,0.04)",
                  fontSize: 14,
                  lineHeight: "22px",
                }}
              >
                {/* Sender badge and time */}
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    gap: 12,
                    marginBottom: 6,
                    fontSize: 11,
                    fontWeight: 600,
                    color: isUser ? "#93c5fd" : "var(--color-text-muted)",
                    borderBottom: isUser
                      ? "1px solid rgba(255,255,255,0.15)"
                      : "1px solid var(--color-border-subtle)",
                    paddingBottom: 4,
                  }}
                >
                  <span>{isUser ? "You (Citizen / Complainant)" : "AI Legal Assistant"}</span>
                  {msg.timestamp && <span>{msg.timestamp}</span>}
                </div>

                {/* Message Body with Markdown */}
                <div className="prose-report" style={{ color: isUser ? "#ffffff" : "inherit" }}>
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>
                    {msg.content}
                  </ReactMarkdown>
                </div>
              </div>

              {isUser && (
                <div
                  style={{
                    width: 32,
                    height: 32,
                    borderRadius: "50%",
                    background: "#e2e8f0",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    flexShrink: 0,
                    marginTop: 2,
                  }}
                >
                  <User size={16} color="var(--color-nav)" />
                </div>
              )}
            </div>
          );
        })}

        {/* Typing indicator */}
        {loading && (
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginTop: 4 }}>
            <div
              style={{
                width: 32,
                height: 32,
                borderRadius: "50%",
                background: "var(--color-nav)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <Scale size={16} color="#ffffff" />
            </div>
            <div
              style={{
                padding: "10px 16px",
                borderRadius: "14px 14px 14px 2px",
                background: "#ffffff",
                border: "1px solid var(--color-border-crisp)",
                display: "flex",
                alignItems: "center",
                gap: 8,
                fontSize: 13,
                color: "var(--color-text-muted)",
              }}
            >
              <RefreshCw size={13} style={{ animation: "spin 1s linear infinite" }} />
              <span>Analyzing Indian legal statutes & formulating guidance...</span>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* ── Suggested Questions Chips ─────────────────────────────────────── */}
      {suggestedQuestions.length > 0 && (
        <div
          style={{
            padding: "12px 24px",
            background: "var(--color-canvas-subtle)",
            borderTop: "1px solid var(--color-border-subtle)",
            display: "flex",
            flexDirection: "column",
            gap: 8,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12, fontWeight: 700, color: "var(--color-nav)", textTransform: "uppercase", letterSpacing: "0.04em" }}>
            <Sparkles size={13} color="var(--color-amber)" />
            <span>Suggested Legal Questions</span>
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            {suggestedQuestions.map((q, idx) => (
              <button
                key={idx}
                onClick={() => handleSend(q)}
                disabled={loading}
                style={{
                  background: "#ffffff",
                  border: "1px solid var(--color-border-crisp)",
                  color: "var(--color-text-primary)",
                  padding: "6px 12px",
                  borderRadius: 20,
                  fontSize: 12,
                  fontWeight: 500,
                  cursor: "pointer",
                  textAlign: "left",
                  transition: "all 0.15s ease",
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 6,
                }}
                onMouseOver={(e) => {
                  e.currentTarget.style.borderColor = "var(--color-nav)";
                  e.currentTarget.style.background = "#eff6ff";
                }}
                onMouseOut={(e) => {
                  e.currentTarget.style.borderColor = "var(--color-border-crisp)";
                  e.currentTarget.style.background = "#ffffff";
                }}
              >
                <span>{q}</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* ── Chat Input Bar ────────────────────────────────────────────────── */}
      <div
        style={{
          padding: "14px 24px",
          background: "#ffffff",
          borderTop: "1px solid var(--color-border-crisp)",
          display: "flex",
          gap: 12,
          alignItems: "center",
        }}
      >
        <input
          ref={inputRef}
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask a question about filing an FIR, evidence, BNS sections, or next steps..."
          disabled={loading}
          style={{
            flex: 1,
            padding: "12px 16px",
            fontSize: 14,
            borderRadius: 8,
            border: "1px solid var(--color-border-crisp)",
            background: "#f8fafc",
            outline: "none",
            color: "var(--color-text-primary)",
            transition: "border-color 0.2s",
          }}
          onFocus={(e) => (e.target.style.borderColor = "var(--color-nav)")}
          onBlur={(e) => (e.target.style.borderColor = "var(--color-border-crisp)")}
        />

        <button
          onClick={() => handleSend()}
          disabled={!input.trim() || loading}
          className="btn btn-primary"
          style={{
            height: 44,
            padding: "0 20px",
            display: "flex",
            alignItems: "center",
            gap: 8,
            borderRadius: 8,
            fontSize: 14,
            cursor: !input.trim() || loading ? "not-allowed" : "pointer",
            opacity: !input.trim() || loading ? 0.6 : 1,
          }}
        >
          <Send size={15} />
          <span>Send</span>
        </button>
      </div>

      {/* ── Statutory Legal Disclaimer ────────────────────────────────────── */}
      <div
        style={{
          padding: "8px 24px",
          background: "#f1f5f9",
          borderTop: "1px solid var(--color-border-subtle)",
          fontSize: 11,
          color: "var(--color-text-muted)",
          lineHeight: "16px",
          display: "flex",
          alignItems: "center",
          gap: 8,
        }}
      >
        <AlertTriangle size={13} color="var(--color-amber)" style={{ flexShrink: 0 }} />
        <span>
          <strong>Legal Disclaimer:</strong> This AI assistant provides general information based on Indian Law (BNS, BNSS, BSA, IT Act), not formal legal advice. Crime predictions are probabilistic and not proof of an offence. For specific legal representation, consult a licensed advocate.
        </span>
      </div>
    </div>
  );
}
