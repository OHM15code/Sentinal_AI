const BASE_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

async function request(path, options = {}) {
  const url = `${BASE_URL}${path}`;
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`HTTP ${res.status}: ${text}`);
  }
  return res.json();
}

export const api = {
  health: () => request("/health"),
  classes: () => request("/classes"),
  predict: (payload) =>
    request("/predict", { method: "POST", body: JSON.stringify(payload) }),
  extractKeypoints: (payload) =>
    request("/extract-keypoints", { method: "POST", body: JSON.stringify(payload) }),
  predictAndExplain: (payload) =>
    request("/predict-and-explain", { method: "POST", body: JSON.stringify(payload) }),
  getLegalGuidance: (payload) =>
    request("/api/legal-guidance", { method: "POST", body: JSON.stringify(payload) }),
  chat: (payload) =>
    request("/api/chat", { method: "POST", body: JSON.stringify(payload) }),
  getChatHistory: (sessionId) =>
    request(`/api/chat/history?session_id=${encodeURIComponent(sessionId)}`),
  clearChat: (sessionId) =>
    request(`/api/chat/clear?session_id=${encodeURIComponent(sessionId)}`, { method: "POST" }),

  // ── FIR & Complaint Generator APIs ─────────────────────────────────────
  getComplaintTemplates: () => request("/api/complaint/templates"),
  uploadComplaintEvidence: async (file, category) => {
    const formData = new FormData();
    formData.append("file", file);
    if (category) {
      formData.append("category", category);
    }
    const res = await fetch(`${BASE_URL}/api/complaint/upload-evidence`, {
      method: "POST",
      body: formData,
    });
    if (!res.ok) {
      let msg = `HTTP ${res.status}`;
      try {
        const errJson = await res.json();
        msg = errJson.detail || msg;
      } catch (_) {
        msg = (await res.text()) || msg;
      }
      throw new Error(msg);
    }
    return res.json();
  },
  generateComplaint: (payload) =>
    request("/api/complaint/generate", { method: "POST", body: JSON.stringify(payload) }),
  refineComplaint: (payload) =>
    request("/api/complaint/refine", { method: "POST", body: JSON.stringify(payload) }),
  downloadComplaintPdf: async (payload) => {
    const res = await fetch(`${BASE_URL}/api/complaint/download-pdf`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      let msg = `HTTP ${res.status}`;
      try {
        const errJson = await res.json();
        msg = errJson.detail || msg;
      } catch (_) {
        msg = (await res.text()) || msg;
      }
      throw new Error(msg);
    }
    const disposition = res.headers.get("Content-Disposition") || "";
    const match = disposition.match(/filename="?([^"]+)"?/i);
    const filename = match ? match[1] : `SentinelAI_Complaint_${new Date().toISOString().slice(0, 10)}.pdf`;
    const blob = await res.blob();
    return { blob, filename };
  },

  // ── AI Crime Pattern & Hotspot Detection APIs ──────────────────────────
  getCrimeFilterOptions: () => request("/api/crime-analytics/filter-options"),
  getCrimeOverview: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== null && v !== undefined && v !== "")
    ).toString();
    return request(`/api/crime-analytics/overview${qs ? `?${qs}` : ""}`);
  },
  getCrimeIncidents: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== null && v !== undefined && v !== "")
    ).toString();
    return request(`/api/crime-analytics/incidents${qs ? `?${qs}` : ""}`);
  },
  getCrimeHeatmap: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== null && v !== undefined && v !== "")
    ).toString();
    return request(`/api/crime-analytics/heatmap${qs ? `?${qs}` : ""}`);
  },
  getCrimeHotspots: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== null && v !== undefined && v !== "")
    ).toString();
    return request(`/api/crime-analytics/hotspots${qs ? `?${qs}` : ""}`);
  },
  getCrimeTrends: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== null && v !== undefined && v !== "")
    ).toString();
    return request(`/api/crime-analytics/trends${qs ? `?${qs}` : ""}`);
  },
  getCrimeCategories: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== null && v !== undefined && v !== "")
    ).toString();
    return request(`/api/crime-analytics/category-distribution${qs ? `?${qs}` : ""}`);
  },
  getCrimeTemporal: (params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== null && v !== undefined && v !== "")
    ).toString();
    return request(`/api/crime-analytics/temporal-analysis${qs ? `?${qs}` : ""}`);
  },
  getLocationIntelligence: (locationId, params = {}) => {
    const qs = new URLSearchParams(
      Object.entries(params).filter(([, v]) => v !== null && v !== undefined && v !== "")
    ).toString();
    return request(
      `/api/crime-analytics/location/${encodeURIComponent(locationId)}${qs ? `?${qs}` : ""}`
    );
  },
  analyzeLocationWithAI: (payload) =>
    request("/api/crime-analytics/location-analysis", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  previewCrimeCSV: async (file) => {
    const formData = new FormData();
    formData.append("file", file);
    const res = await fetch(`${BASE_URL}/api/crime-analytics/import/preview`, {
      method: "POST",
      body: formData,
    });
    if (!res.ok) {
      let msg = `HTTP ${res.status}`;
      try {
        const errJson = await res.json();
        msg = errJson.detail || msg;
      } catch (_) {
        msg = (await res.text()) || msg;
      }
      throw new Error(msg);
    }
    return res.json();
  },
  commitCrimeCSV: (payload) =>
    request("/api/crime-analytics/import/commit", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  recordSentinelIncident: (payload) =>
    request("/api/crime-analytics/records", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  clearDemoCrimeData: () =>
    request("/api/crime-analytics/demo", { method: "DELETE" }),
  restoreDemoCrimeData: () =>
    request("/api/crime-analytics/demo/restore", { method: "POST" }),
};

export { BASE_URL };

