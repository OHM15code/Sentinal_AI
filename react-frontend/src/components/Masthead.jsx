import { useState, useEffect } from "react";
import { Menu, X } from "lucide-react";

export default function Masthead({
  health,
  activeTab,
  onSelectTab,
}) {
  const isOnline = health !== null;
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [timeStr, setTimeStr] = useState(() =>
    new Date().toLocaleTimeString("en-US", {
      hour: "2-digit",
      minute: "2-digit",
      hour12: true,
    })
  );

  useEffect(() => {
    const timer = setInterval(() => {
      setTimeStr(
        new Date().toLocaleTimeString("en-US", {
          hour: "2-digit",
          minute: "2-digit",
          hour12: true,
        })
      );
    }, 15000);
    return () => clearInterval(timer);
  }, []);

  const NAV_ITEMS = [
    { id: "form", label: "01 ASSESSMENT" },
    { id: "intelligence", label: "02 INTELLIGENCE" },
    { id: "complaint", label: "03 COMPLAINT" },
    { id: "legal", label: "04 LEGAL DESK" },
    { id: "laws", label: "05 STATUTES" },
    { id: "helplines", label: "06 HELPLINES" },
  ];

  return (
    <header
      style={{
        width: "100%",
        background: "#ffffff",
        borderBottom: "1px solid #e5e5e5",
        position: "sticky",
        top: 0,
        zIndex: 100,
      }}
    >
      {/* ── Top 3-Column Editorial Metadata Strip ─────────────────────── */}
      <div
        style={{
          maxWidth: 1200,
          margin: "0 auto",
          padding: "14px 24px",
          display: "grid",
          gridTemplateColumns: "1fr auto 1fr",
          alignItems: "center",
          gap: 12,
        }}
      >
        {/* Left: System Name */}
        <button
          type="button"
          onClick={() => onSelectTab("form")}
          style={{
            background: "none",
            border: "none",
            padding: 0,
            textAlign: "left",
            cursor: "pointer",
            fontFamily: "var(--font-mono)",
            fontSize: 10,
            fontWeight: 600,
            letterSpacing: "0.08em",
            textTransform: "uppercase",
            color: "#111111",
          }}
        >
          SENTINEL AI
        </button>

        {/* Center: Jurisdiction & Live API State */}
        <div
          style={{
            fontFamily: "var(--font-mono)",
            fontSize: 10,
            letterSpacing: "0.08em",
            textTransform: "uppercase",
            color: "#737373",
            textAlign: "center",
            display: "flex",
            flexDirection: "column",
            lineHeight: "14px",
          }}
        >
          <span style={{ color: "#111111", fontWeight: 500 }}>
            CRIME INTELLIGENCE &amp; LEGAL AID
          </span>
          <span>
            SYS: {isOnline ? "OPERATIONAL" : "STANDBY"} · BNS / BNSS 2023
          </span>
        </div>

        {/* Right: Timestamp & Mobile Menu Trigger */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "flex-end",
            gap: 12,
          }}
        >
          <span
            className="tabular-nums"
            style={{
              fontFamily: "var(--font-mono)",
              fontSize: 10,
              fontWeight: 500,
              letterSpacing: "0.08em",
              textTransform: "uppercase",
              color: "#111111",
              whiteSpace: "nowrap",
            }}
          >
            IND [ {timeStr} ]
          </span>

          <button
            type="button"
            onClick={() => setMobileMenuOpen((v) => !v)}
            aria-label="Toggle Navigation"
            style={{
              display: "none",
              background: "none",
              border: "1px solid #d4d4d4",
              color: "#111111",
              padding: 4,
              cursor: "pointer",
            }}
            className="mobile-nav-btn"
          >
            {mobileMenuOpen ? <X size={16} /> : <Menu size={16} />}
          </button>
        </div>
      </div>

      {/* ── Minimalist Navigation Strip ───────────────────────────────── */}
      <nav
        style={{
          borderTop: "1px solid #e5e5e5",
          background: "#ffffff",
        }}
      >
        <div
          style={{
            maxWidth: 1200,
            margin: "0 auto",
            padding: "0 24px",
            display: "flex",
            alignItems: "center",
            gap: 24,
            overflowX: "auto",
          }}
        >
          {NAV_ITEMS.map((item) => {
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelectTab(item.id);
                  setMobileMenuOpen(false);
                }}
                style={{
                  background: "none",
                  border: "none",
                  borderBottom: active
                    ? "2px solid #111111"
                    : "2px solid transparent",
                  padding: "10px 0",
                  fontFamily: "var(--font-mono)",
                  fontSize: 11,
                  fontWeight: active ? 600 : 400,
                  letterSpacing: "0.07em",
                  textTransform: "uppercase",
                  color: active ? "#111111" : "#737373",
                  cursor: "pointer",
                  whiteSpace: "nowrap",
                  transition: "color 0.15s, border-color 0.15s",
                }}
                onMouseEnter={(e) => {
                  if (!active) e.currentTarget.style.color = "#111111";
                }}
                onMouseLeave={(e) => {
                  if (!active) e.currentTarget.style.color = "#737373";
                }}
              >
                {item.label}
              </button>
            );
          })}
        </div>
      </nav>

      {/* ── Mobile Dropdown (if toggled) ──────────────────────────────── */}
      {mobileMenuOpen && (
        <div
          style={{
            borderTop: "1px solid #e5e5e5",
            background: "#ffffff",
            padding: "12px 24px",
            display: "flex",
            flexDirection: "column",
            gap: 8,
          }}
        >
          {NAV_ITEMS.map((item) => {
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelectTab(item.id);
                  setMobileMenuOpen(false);
                }}
                style={{
                  background: "none",
                  border: "none",
                  padding: "6px 0",
                  textAlign: "left",
                  fontFamily: "var(--font-mono)",
                  fontSize: 11,
                  fontWeight: active ? 600 : 400,
                  letterSpacing: "0.08em",
                  color: active ? "#111111" : "#737373",
                  cursor: "pointer",
                }}
              >
                {active ? `[ ${item.label} ]` : item.label}
              </button>
            );
          })}
        </div>
      )}
    </header>
  );
}
