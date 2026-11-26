export default function Footer() {
  return (
    <footer
      style={{
        background: "#ffffff",
        color: "#737373",
        borderTop: "1px solid #e5e5e5",
        marginTop: "auto",
      }}
    >
      <div
        style={{
          maxWidth: 1200,
          margin: "0 auto",
          padding: "18px 24px",
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 12,
          fontFamily: "var(--font-mono)",
          fontSize: 10,
          letterSpacing: "0.08em",
          textTransform: "uppercase",
        }}
      >
        <span style={{ color: "#111111", fontWeight: 500 }}>
          SENTINEL AI &apos;26
        </span>

        <span style={{ color: "#737373" }}>
          BNS · BNSS · BSA 2023 · EMERGENCY: 112 · CYBER: 1930
        </span>

        <span style={{ color: "#111111", fontWeight: 500 }}>
          ALL RIGHTS RESERVED
        </span>
      </div>
    </footer>
  );
}
