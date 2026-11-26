import { PRESETS } from "../constants";
import { LayoutGrid, ChevronRight, Database, Scale, PhoneCall, ShieldAlert, BookOpen } from "lucide-react";

export default function NavDrawer({ open, incident, onIncidentChange, onOpenLegalChat }) {
  if (!open) return null;

  const NAV_ITEMS = [
    { label: "Incident Assessment", active: true, icon: LayoutGrid },
    { label: "AI Legal Assistant", active: false, icon: Scale, onClick: onOpenLegalChat },
    { label: "Cybercrime Reporting (1930)", active: false, icon: ShieldAlert, url: "https://cybercrime.gov.in" },
    { label: "Statutory Law Digest (BNS/BNSS)", active: false, icon: BookOpen },
  ];

  return (
    <aside
      style={{
        width: 290,
        flexShrink: 0,
        background: "linear-gradient(180deg, #07172e 0%, #0b2545 100%)",
        display: "flex",
        flexDirection: "column",
        overflowY: "auto",
        height: "calc(100vh - 110px)",
        position: "sticky",
        top: 110,
        borderRight: "1px solid rgba(255,255,255,0.1)",
      }}
    >
      {/* Module nav */}
      <div style={{ padding: "18px 0 10px" }}>
        <div
          style={{
            padding: "0 20px 10px",
            fontSize: 10,
            fontWeight: 700,
            letterSpacing: "0.08em",
            textTransform: "uppercase",
            color: "#fbbf24",
          }}
        >
          OFFICIAL SERVICES
        </div>
        {NAV_ITEMS.map((item) => {
          const IconComponent = item.icon || LayoutGrid;
          return (
            <div
              key={item.label}
              onClick={item.onClick}
              style={{
                display: "flex",
                alignItems: "center",
                gap: 10,
                padding: "10px 20px",
                cursor: item.onClick ? "pointer" : item.active ? "default" : "pointer",
                background: item.active ? "rgba(255,255,255,0.12)" : "none",
                borderLeft: item.active ? "3px solid #fbbf24" : "3px solid transparent",
                color: item.active ? "#ffffff" : "rgba(255,255,255,0.7)",
                fontSize: 13,
                fontWeight: item.active ? 600 : 400,
                transition: "background 0.15s, color 0.15s",
              }}
              onMouseEnter={e => {
                if (!item.active) {
                  e.currentTarget.style.background = "rgba(255,255,255,0.06)";
                  e.currentTarget.style.color = "#ffffff";
                }
              }}
              onMouseLeave={e => {
                if (!item.active) {
                  e.currentTarget.style.background = "none";
                  e.currentTarget.style.color = "rgba(255,255,255,0.7)";
                }
              }}
            >
              <IconComponent size={15} style={{ flexShrink: 0, color: item.active ? "#fbbf24" : "inherit" }} />
              <span style={{ flex: 1 }}>{item.label}</span>
              {item.active && (
                <ChevronRight size={14} style={{ opacity: 0.6 }} />
              )}
            </div>
          );
        })}
      </div>

      {/* Divider */}
      <div style={{ height: 1, background: "rgba(255,255,255,0.1)", margin: "8px 20px" }} />

      {/* Incident presets */}
      <div style={{ padding: "12px 0", flex: 1 }}>
        <div
          style={{
            padding: "0 20px 10px",
            fontSize: 10,
            fontWeight: 700,
            letterSpacing: "0.08em",
            textTransform: "uppercase",
            color: "#94a3b8",
          }}
        >
          <Database size={11} style={{ display: "inline", marginRight: 6 }} />
          CASE TEMPLATES
        </div>
        {Object.entries(PRESETS).map(([name, preset]) => {
          const isSelected =
            incident.description === preset.description &&
            incident.location_description === preset.location_description;
          return (
            <button
              key={name}
              onClick={() => onIncidentChange({ ...preset })}
              style={{
                width: "100%",
                display: "flex",
                flexDirection: "column",
                alignItems: "flex-start",
                gap: 2,
                padding: "9px 20px",
                background: isSelected ? "rgba(255,255,255,0.1)" : "none",
                borderLeft: isSelected ? "3px solid #f59e0b" : "3px solid transparent",
                border: "none",
                cursor: "pointer",
                textAlign: "left",
                transition: "background 0.15s",
              }}
              onMouseEnter={e => {
                if (!isSelected) e.currentTarget.style.background = "rgba(255,255,255,0.05)";
              }}
              onMouseLeave={e => {
                if (!isSelected) e.currentTarget.style.background = "none";
              }}
            >
              <span
                style={{
                  fontSize: 13,
                  fontWeight: 600,
                  color: isSelected ? "#ffffff" : "rgba(255,255,255,0.8)",
                  lineHeight: "17px",
                }}
              >
                {name}
              </span>
              <span style={{ fontSize: 11, color: "rgba(255,255,255,0.45)", lineHeight: "15px" }}>
                {preset.location_description} · {preset.day_of_week}
              </span>
            </button>
          );
        })}
      </div>

      {/* Emergency Helpline Ribbon */}
      <div
        style={{
          margin: "12px 16px",
          background: "rgba(255,255,255,0.05)",
          border: "1px solid rgba(255,255,255,0.12)",
          borderRadius: 8,
          padding: "12px 14px",
          fontSize: 11,
        }}
      >
        <div style={{ color: "#fde047", fontWeight: 700, display: "flex", alignItems: "center", gap: 6, marginBottom: 6 }}>
          <PhoneCall size={12} />
          <span>24x7 HELPLINES</span>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 3, color: "#cbd5e1" }}>
          <div>Police: <strong>112</strong></div>
          <div>Cyber Helpline: <strong>1930</strong></div>
          <div>Women Helpline: <strong>1091</strong></div>
        </div>
      </div>

      {/* Footer */}
      <div
        style={{
          padding: "12px 20px",
          borderTop: "1px solid rgba(255,255,255,0.1)",
          fontSize: 11,
          color: "rgba(255,255,255,0.4)",
          letterSpacing: "0.03em",
        }}
      >
        Government of India • NIC Cloud Portal
      </div>
    </aside>
  );
}
