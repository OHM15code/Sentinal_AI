import { useState, useEffect, useRef } from "react";
import { api } from "../api";
import {
  FileText,
  ShieldCheck,
  User,
  Building2,
  MapPin,
  Users,
  UploadCloud,
  Sparkles,
  CheckCircle2,
  AlertTriangle,
  Copy,
  Check,
  Download,
  RefreshCw,
  Edit3,
  Save,
  Trash2,
  ArrowRight,
  ArrowLeft,
  Scale,
  Loader2,
  Bookmark,
  Eye,
  X,
  FileCheck2,
  Image as ImageIcon,
  File as FileIcon,
} from "lucide-react";

const DRAFT_STORAGE_KEY = "sentinel_ai_complaint_draft_v1";

const FALLBACK_TEMPLATES = [
  {
    id: "Police Complaint",
    title: "Police Complaint",
    title_hi: "Police Complaint",
    subtitle: "Written application to the Officer-in-Charge requesting inquiry & action",
    legal_basis: "Section 173 / 174 BNSS, 2023",
    description:
      "Formal narrative complaint addressed to the local Station House Officer (SHO) documenting facts, evidence, and requesting police inquiry.",
    recommended_for: "General incidents, property loss, threats, disputes.",
  },
  {
    id: "FIR Registration Request",
    title: "FIR Registration Request",
    title_hi: "FIR Registration Request",
    subtitle: "Formal request for mandatory registration of First Information Report",
    legal_basis: "Section 173(1) & 173(2) BNSS, 2023",
    description:
      "Structured application invoking Section 173 BNSS for mandatory FIR registration in a cognizable offence.",
    recommended_for: "Theft, robbery, assault, cyber financial fraud, burglary.",
  },
  {
    id: "Zero FIR Request",
    title: "Zero FIR Request",
    title_hi: "Zero FIR Request",
    subtitle: "Cross-jurisdictional FIR filing at the nearest accessible police station",
    legal_basis: "Section 173(1) BNSS, 2023",
    description:
      "Application requesting immediate recording of a Zero FIR irrespective of territorial jurisdiction and transfer.",
    recommended_for: "Travel incidents, highway offences, outstation cyber fraud.",
  },
  {
    id: "General Legal Complaint",
    title: "General Legal Complaint",
    title_hi: "General Legal Complaint",
    subtitle: "Comprehensive formal representation for authorities or senior officers",
    legal_basis: "BNSS 2023 & Constitutional Remedies",
    description:
      "Formal representation suitable for submitting to senior police officers (SP/DCP under Sec 173(4) BNSS) or statutory authorities.",
    recommended_for: "Supervisory escalation, prolonged inaction, multi-agency complaints.",
  },
];

const LOADING_MESSAGES = [
  "Analyzing incident...",
  "Structuring complaint...",
  "Reviewing legal terminology...",
  "Preparing document...",
];

const EDITABLE_SECTION_META = [
  { key: "recipient_police_station", label: "1. Recipient / Police Station", rows: 4 },
  { key: "subject", label: "2. Subject Line", rows: 2 },
  { key: "complainant_information", label: "3. Complainant Information", rows: 3 },
  { key: "incident_background", label: "4. Incident Background", rows: 3 },
  { key: "detailed_incident_description", label: "5. Detailed Incident Description", rows: 5 },
  { key: "chronological_sequence", label: "6. Chronological Sequence of Events", rows: 5 },
  { key: "suspect_information", label: "7. Suspect Information", rows: 3 },
  { key: "witness_information", label: "8. Witness Information", rows: 3 },
  { key: "evidence_information", label: "9. Evidence Information", rows: 3 },
  { key: "request_for_police_action", label: "10. Request for Police Action", rows: 4 },
  { key: "declaration", label: "11. Verification & Declaration", rows: 3 },
];

function createEmptyFormState() {
  const today = new Date().toISOString().slice(0, 10);
  return {
    documentType: "FIR Registration Request",
    language: "EN",
    complainant: {
      full_name: "",
      mobile_number: "",
      email: "",
      residential_address: "",
      state: "",
      district: "",
      city: "",
    },
    policeStation: {
      station_name: "",
      district: "",
      state: "",
    },
    incident: {
      incident_date: today,
      incident_time: "18:00",
      incident_location: "",
      incident_category: "",
      detailed_description: "",
    },
    suspect: {
      suspect_name: "",
      suspect_description: "",
      known_address: "",
    },
    witness: {
      witness_name: "",
      contact_info: "",
      witness_description: "",
    },
    evidenceDescription: "",
    evidenceFiles: [],
    predictedCrime: null,
    predictionConfidence: null,
    priorLegalGuidance: null,
  };
}

export default function ComplaintGenerator({ prefillData }) {
  const [templates, setTemplates] = useState(FALLBACK_TEMPLATES);
  const [form, setForm] = useState(createEmptyFormState);
  const [step, setStep] = useState(1); // 1: Doc & Complainant, 2: Station & Incident, 3: Suspect/Witness/Evidence, 4: Preview & Editor
  const [errors, setErrors] = useState({});
  const [uploadError, setUploadError] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);

  // Generation & Preview states
  const [generating, setGenerating] = useState(false);
  const [loadingMsgIdx, setLoadingMsgIdx] = useState(0);
  const [generationError, setGenerationError] = useState(null);
  const [generatedResult, setGeneratedResult] = useState(null);

  // Editor & Refinement states
  const [editingSection, setEditingSection] = useState(null);
  const [editBuffer, setEditBuffer] = useState("");
  const [refiningSection, setRefiningSection] = useState(null);
  const [refineInstruction, setRefineInstruction] = useState("");
  const [showRefinePromptFor, setShowRefinePromptFor] = useState(null);
  const [copied, setCopied] = useState(false);
  const [draftNotice, setDraftNotice] = useState(null);
  const [userConfirmed, setUserConfirmed] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  const lastPrefillStampRef = useRef(null);
  const photoInputRef = useRef(null);
  const pdfInputRef = useRef(null);
  const supportInputRef = useRef(null);

  // Fetch authoritative templates from backend
  useEffect(() => {
    api
      .getComplaintTemplates()
      .then((list) => {
        if (Array.isArray(list) && list.length > 0) {
          setTemplates(list);
        }
      })
      .catch(() => {
        // Fallback templates already loaded
      });
  }, []);

  // Pre-fill automatically when transferred from Crime Detection ResultsPanel
  useEffect(() => {
    if (!prefillData || !prefillData.stamp) return;
    if (prefillData.stamp === lastPrefillStampRef.current) return;
    lastPrefillStampRef.current = prefillData.stamp;

    const inc = prefillData.incident || {};
    const hourStr =
      typeof inc.hour === "number"
        ? `${String(inc.hour).padStart(2, "0")}:00`
        : "12:00";

    const composedDescriptionParts = [];
    if (inc.description) {
      composedDescriptionParts.push(
        `Incident involving ${inc.description}${
          inc.location_description ? ` occurred at ${inc.location_description}` : ""
        }${inc.day_of_week ? ` on ${inc.day_of_week}` : ""}${
          typeof inc.hour === "number" ? ` around ${hourStr}` : ""
        }.`
      );
    }
    if (inc.domestic) {
      composedDescriptionParts.push("The incident involves a domestic / interpersonal relationship.");
    }
    if (prefillData.explanationSummary) {
      composedDescriptionParts.push(`Context: ${prefillData.explanationSummary}`);
    }

    setForm((prev) => ({
      ...prev,
      documentType:
        prefillData.predictedCrime &&
        ["THEFT", "MOTOR VEHICLE THEFT", "ROBBERY", "BURGLARY", "DECEPTIVE PRACTICE", "BATTERY", "ASSAULT"].some(
          (k) => prefillData.predictedCrime.toUpperCase().includes(k)
        )
          ? "FIR Registration Request"
          : prev.documentType,
      incident: {
        ...prev.incident,
        incident_time: hourStr,
        incident_location: inc.location_description || prev.incident.incident_location,
        incident_category: prefillData.predictedCrime || inc.description || prev.incident.incident_category,
        detailed_description: composedDescriptionParts.join(" ") || prev.incident.detailed_description,
      },
      predictedCrime: prefillData.predictedCrime || null,
      predictionConfidence: prefillData.confidence ?? null,
      priorLegalGuidance: prefillData.legalGuidance || null,
    }));

    setGeneratedResult(null);
    setUserConfirmed(false);
    setErrors({});
    setStep(1);
  }, [prefillData]);

  // Progressive AI loading labels
  useEffect(() => {
    if (!generating) {
      setLoadingMsgIdx(0);
      return;
    }
    const timer = setInterval(() => {
      setLoadingMsgIdx((i) => (i + 1) % LOADING_MESSAGES.length);
    }, 1100);
    return () => clearInterval(timer);
  }, [generating]);

  const updateNested = (section, key, value) => {
    setForm((prev) => ({
      ...prev,
      [section]: {
        ...prev[section],
        [key]: value,
      },
    }));
    setErrors((prev) => {
      const next = { ...prev };
      delete next[`${section}.${key}`];
      return next;
    });
  };

  // Validate individual steps
  const validateStep = (targetStep) => {
    const errs = {};

    if (targetStep === 1 || targetStep === "all") {
      const c = form.complainant;
      if (!c.full_name.trim() || c.full_name.trim().length < 2) {
        errs["complainant.full_name"] = "Please enter complainant's full name.";
      }
      const digitsOnly = c.mobile_number.replace(/\D/g, "");
      if (!digitsOnly || digitsOnly.length < 10 || digitsOnly.length > 15) {
        errs["complainant.mobile_number"] = "Enter a valid 10-digit mobile number.";
      }
      if (c.email && c.email.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(c.email.trim())) {
        errs["complainant.email"] = "Please enter a valid email address or leave blank.";
      }
      if (!c.residential_address.trim() || c.residential_address.trim().length < 4) {
        errs["complainant.residential_address"] = "Residential address is required.";
      }
      if (!c.city.trim()) errs["complainant.city"] = "City is required.";
      if (!c.district.trim()) errs["complainant.district"] = "District is required.";
      if (!c.state.trim()) errs["complainant.state"] = "State is required.";
    }

    if (targetStep === 2 || targetStep === "all") {
      const ps = form.policeStation;
      const inc = form.incident;
      if (!ps.station_name.trim()) errs["policeStation.station_name"] = "Police station name is required.";
      if (!ps.district.trim()) errs["policeStation.district"] = "Police station district is required.";
      if (!ps.state.trim()) errs["policeStation.state"] = "Police station state is required.";
      if (!inc.incident_date.trim()) errs["incident.incident_date"] = "Incident date is required.";
      if (!inc.incident_time.trim()) errs["incident.incident_time"] = "Incident time is required.";
      if (!inc.incident_location.trim()) errs["incident.incident_location"] = "Incident location is required.";
      if (!inc.incident_category.trim()) errs["incident.incident_category"] = "Incident category is required.";
      if (!inc.detailed_description.trim() || inc.detailed_description.trim().length < 10) {
        errs["incident.detailed_description"] = "Please provide a clear description (at least 10 characters).";
      }
    }

    setErrors(errs);
    return Object.keys(errs).length === 0;
  };

  const handleNextStep = () => {
    if (validateStep(step)) {
      setStep((s) => Math.min(3, s + 1));
    }
  };

  // Handle Evidence Files via Backend Security Endpoint
  const handleFilesSelected = async (fileList, explicitCategory = null) => {
    if (!fileList || fileList.length === 0) return;
    setUploadError(null);
    setUploading(true);

    const newItems = [];
    const failedMessages = [];

    for (const file of Array.from(fileList)) {
      if (form.evidenceFiles.length + newItems.length >= 10) {
        failedMessages.push("Maximum 10 evidence files allowed per complaint.");
        break;
      }
      try {
        const verifiedItem = await api.uploadComplaintEvidence(file, explicitCategory);
        newItems.push(verifiedItem);
      } catch (err) {
        failedMessages.push(`${file.name}: ${err.message}`);
      }
    }

    if (newItems.length > 0) {
      setForm((prev) => ({
        ...prev,
        evidenceFiles: [...prev.evidenceFiles, ...newItems],
      }));
    }
    if (failedMessages.length > 0) {
      setUploadError(failedMessages.join(" | "));
    }
    setUploading(false);
  };

  const removeEvidenceFile = (idx) => {
    setForm((prev) => ({
      ...prev,
      evidenceFiles: prev.evidenceFiles.filter((_, i) => i !== idx),
    }));
  };

  const buildGeneratePayload = () => ({
    document_type: form.documentType,
    language: form.language,
    complainant: form.complainant,
    police_station: form.policeStation,
    incident: form.incident,
    suspect: form.suspect,
    witness: form.witness,
    evidence: {
      evidence_description: form.evidenceDescription,
      files: form.evidenceFiles,
    },
    predicted_crime: form.predictedCrime,
    prediction_confidence: form.predictionConfidence,
    prior_legal_guidance: form.priorLegalGuidance,
  });

  const handleGenerateComplaint = async () => {
    if (!validateStep("all")) {
      setGenerationError("Please complete all required fields in Steps 1 and 2 before generating.");
      return;
    }
    setGenerationError(null);
    setGenerating(true);
    setUserConfirmed(false);
    try {
      const res = await api.generateComplaint(buildGeneratePayload());
      setGeneratedResult(res);
      setStep(4);
    } catch (err) {
      setGenerationError(err.message || "Failed to generate complaint. Please verify backend connection.");
    } finally {
      setGenerating(false);
    }
  };

  const handleSaveInlineEdit = (sectionKey) => {
    if (!generatedResult) return;
    setGeneratedResult((prev) => ({
      ...prev,
      sections: {
        ...prev.sections,
        [sectionKey]: editBuffer,
      },
    }));
    setEditingSection(null);
    setEditBuffer("");
  };

  const handleRefineSection = async (sectionKey) => {
    if (!generatedResult) return;
    setRefiningSection(sectionKey);
    setGenerationError(null);
    try {
      const res = await api.refineComplaint({
        document_type: generatedResult.document_type,
        language: generatedResult.language,
        section_key: sectionKey,
        current_sections: generatedResult.sections,
        instruction: refineInstruction,
        original_request: sectionKey === "all" ? buildGeneratePayload() : null,
      });
      setGeneratedResult((prev) => ({
        ...prev,
        sections: res.updated_sections,
      }));
      setShowRefinePromptFor(null);
      setRefineInstruction("");
    } catch (err) {
      setGenerationError(`Could not refine section: ${err.message}`);
    } finally {
      setRefiningSection(null);
    }
  };

  const buildPlainTextDocument = () => {
    if (!generatedResult) return "";
    const s = generatedResult.sections;
    const provLines = (s.potentially_relevant_legal_provisions || [])
      .map((p, idx) => `  ${idx + 1}. ${p.section} — ${p.reason} (${p.verification_status})`)
      .join("\n");

    return [
      `${generatedResult.document_type.toUpperCase()}`,
      `Date: ${s.date} | Place: ${s.place}`,
      "",
      s.recipient_police_station,
      "",
      s.subject,
      "",
      "Respected Sir / Madam,",
      "",
      `1. COMPLAINANT INFORMATION\n${s.complainant_information}`,
      `2. INCIDENT BACKGROUND\n${s.incident_background}`,
      `3. DETAILED INCIDENT DESCRIPTION\n${s.detailed_incident_description}`,
      `4. CHRONOLOGICAL SEQUENCE OF EVENTS\n${s.chronological_sequence}`,
      `5. SUSPECT INFORMATION\n${s.suspect_information}`,
      `6. WITNESS INFORMATION\n${s.witness_information}`,
      `7. EVIDENCE INFORMATION\n${s.evidence_information}`,
      `8. POTENTIALLY RELEVANT LEGAL PROVISIONS (SUBJECT TO VERIFICATION)\n${provLines || "Subject to police inquiry."}`,
      `9. REQUEST FOR POLICE ACTION\n${s.request_for_police_action}`,
      `10. DECLARATION\n${s.declaration}`,
      "",
      `Date: ${s.date}`,
      `Place: ${s.place}`,
      `Signature:\n${s.signature}`,
      "",
      `---`,
      generatedResult.legal_accuracy_notice,
    ].join("\n\n");
  };

  const handleCopyText = async () => {
    const txt = buildPlainTextDocument();
    if (!txt) return;
    try {
      await navigator.clipboard.writeText(txt);
      setCopied(true);
      setTimeout(() => setCopied(false), 2200);
    } catch (_) {
      setGenerationError("Clipboard access unavailable in this browser.");
    }
  };

  const handleSaveLocalDraft = () => {
    try {
      const draftObj = {
        savedAt: new Date().toLocaleString(),
        form,
        generatedResult,
      };
      localStorage.setItem(DRAFT_STORAGE_KEY, JSON.stringify(draftObj));
      setDraftNotice("Draft saved privately in your browser (not stored on server).");
      setTimeout(() => setDraftNotice(null), 3500);
    } catch (_) {
      setDraftNotice("Unable to save draft to local storage.");
    }
  };

  const handleLoadLocalDraft = () => {
    try {
      const raw = localStorage.getItem(DRAFT_STORAGE_KEY);
      if (!raw) {
        setDraftNotice("No saved local draft found.");
        setTimeout(() => setDraftNotice(null), 2500);
        return;
      }
      const parsed = JSON.parse(raw);
      if (parsed.form) setForm(parsed.form);
      if (parsed.generatedResult) {
        setGeneratedResult(parsed.generatedResult);
        setStep(4);
      } else {
        setStep(1);
      }
      setDraftNotice(`Loaded draft from ${parsed.savedAt || "local storage"}.`);
      setTimeout(() => setDraftNotice(null), 3000);
    } catch (_) {
      setDraftNotice("Saved draft could not be parsed.");
    }
  };

  const handleDownloadPdf = async () => {
    if (!generatedResult || !userConfirmed) return;
    setDownloadingPdf(true);
    setGenerationError(null);
    try {
      const { blob, filename } = await api.downloadComplaintPdf({
        document_type: generatedResult.document_type,
        language: generatedResult.language,
        sections: generatedResult.sections,
        evidence_files: form.evidenceFiles,
        evidence_description: form.evidenceDescription,
        user_confirmed: true,
      });

      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setGenerationError(`PDF download failed: ${err.message}`);
    } finally {
      setDownloadingPdf(false);
    }
  };

  const renderFieldError = (key) =>
    errors[key] ? (
      <span style={{ fontSize: 11, color: "#b91c1c", fontWeight: 600, marginTop: 4, display: "block" }}>
        {errors[key]}
      </span>
    ) : null;

  const inputStyle = (key) => ({
    width: "100%",
    padding: "10px 12px",
    borderRadius: 6,
    border: errors[key] ? "1.5px solid #dc2626" : "1px solid #cbd5e1",
    background: "#ffffff",
    fontSize: 14,
  });

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      {/* ── Header Card ─────────────────────────────────────────────────── */}
      <div
        className="card fade-up"
        style={{
          background: "linear-gradient(135deg, #0b2545 0%, #0f2d59 100%)",
          color: "#ffffff",
          borderRadius: 10,
          padding: "18px 22px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 14,
          boxShadow: "var(--shadow-float)",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <div
            style={{
              width: 42,
              height: 42,
              borderRadius: 8,
              background: "rgba(255,255,255,0.12)",
              border: "1px solid rgba(255,255,255,0.22)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              flexShrink: 0,
            }}
          >
            <FileText size={22} color="#fbbf24" />
          </div>
          <div>
            <div style={{ fontSize: 11, fontWeight: 700, color: "#fbbf24", textTransform: "uppercase", letterSpacing: "0.05em" }}>
              FORM B-1 · SENTINEL AI COMPLAINT GENERATOR
            </div>
            <div style={{ fontSize: 19, fontWeight: 800, color: "#ffffff", letterSpacing: "-0.01em" }}>
              FIR &amp; Police Complaint Generator (PDF)
            </div>
            <div style={{ fontSize: 12, color: "#cbd5e1", marginTop: 2 }}>
              Draft formal Police Complaints, FIR Requests &amp; Zero FIR Applications under BNSS 2023
            </div>
          </div>
        </div>

        {/* Draft Actions & Language Toggle */}
        <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
          <button
            type="button"
            onClick={handleLoadLocalDraft}
            style={{
              background: "rgba(255,255,255,0.1)",
              border: "1px solid rgba(255,255,255,0.22)",
              color: "#f8fafc",
              padding: "6px 11px",
              borderRadius: 6,
              fontSize: 12,
              fontWeight: 600,
              cursor: "pointer",
              display: "inline-flex",
              alignItems: "center",
              gap: 5,
            }}
          >
            <Bookmark size={13} />
            <span>Load Draft</span>
          </button>

          <button
            type="button"
            onClick={handleSaveLocalDraft}
            style={{
              background: "rgba(255,255,255,0.1)",
              border: "1px solid rgba(255,255,255,0.22)",
              color: "#f8fafc",
              padding: "6px 11px",
              borderRadius: 6,
              fontSize: 12,
              fontWeight: 600,
              cursor: "pointer",
              display: "inline-flex",
              alignItems: "center",
              gap: 5,
            }}
          >
            <Save size={13} />
            <span>Save Draft</span>
          </button>

          <div
            style={{
              display: "inline-flex",
              background: "rgba(0,0,0,0.25)",
              borderRadius: 6,
              padding: 2,
              border: "1px solid rgba(255,255,255,0.18)",
            }}
          >
            {["EN", "HI"].map((lng) => (
              <button
                key={lng}
                type="button"
                onClick={() => setForm((p) => ({ ...p, language: lng }))}
                style={{
                  padding: "4px 10px",
                  borderRadius: 4,
                  fontSize: 11,
                  fontWeight: 700,
                  border: "none",
                  cursor: "pointer",
                  background: form.language === lng ? "#fbbf24" : "transparent",
                  color: form.language === lng ? "#0b2545" : "#e2e8f0",
                }}
              >
                {lng === "EN" ? "English" : "Hindi"}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* ── Transferred Context Banner ───────────────────────────────────── */}
      {form.predictedCrime && (
        <div
          className="fade-up"
          style={{
            padding: "12px 16px",
            background: "#eff6ff",
            border: "1px solid #bfdbfe",
            borderLeft: "4px solid #0b2545",
            borderRadius: 6,
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: 10,
            fontSize: 13,
            color: "#1e3a8a",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <ShieldCheck size={17} color="#0b2545" />
            <span>
              <strong>Transferred from Crime Detection:</strong> Classification{" "}
              <strong>{form.predictedCrime}</strong>
              {form.predictionConfidence
                ? ` (${Math.round(form.predictionConfidence * 100)}% confidence)`
                : ""}{" "}
              and incident details have been auto-populated.
            </span>
          </div>
        </div>
      )}

      {/* ── Draft Feedback Notice ────────────────────────────────────────── */}
      {draftNotice && (
        <div
          style={{
            padding: "10px 14px",
            background: "#f0fdf4",
            border: "1px solid #bbf7d0",
            borderRadius: 6,
            fontSize: 13,
            color: "#166534",
            display: "flex",
            alignItems: "center",
            gap: 8,
          }}
        >
          <CheckCircle2 size={15} />
          <span>{draftNotice}</span>
        </div>
      )}

      {/* ── Step Progress Indicator ──────────────────────────────────────── */}
      <div
        className="card"
        style={{
          background: "#ffffff",
          border: "1px solid #cbd5e1",
          borderRadius: 8,
          padding: "14px 18px",
        }}
      >
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))",
            gap: 10,
          }}
        >
          {[
            { num: 1, title: "Document & Complainant", icon: User },
            { num: 2, title: "Police Station & Incident", icon: MapPin },
            { num: 3, title: "Suspect, Witness & Evidence", icon: UploadCloud },
            { num: 4, title: "Preview, Edit & Download PDF", icon: Eye, disabled: !generatedResult },
          ].map(({ num, title, icon: Icon, disabled }) => {
            const active = step === num;
            const completed = step > num || (num === 4 && generatedResult && step === 4);
            return (
              <button
                key={num}
                type="button"
                disabled={disabled}
                onClick={() => !disabled && setStep(num)}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 10,
                  padding: "10px 12px",
                  borderRadius: 8,
                  border: active ? "1.5px solid #0b2545" : "1px solid #e2e8f0",
                  background: active ? "#eff6ff" : completed ? "#f0fdf4" : "#f8fafc",
                  color: disabled ? "#94a3b8" : "#0b2545",
                  cursor: disabled ? "not-allowed" : "pointer",
                  textAlign: "left",
                  transition: "all 0.15s",
                }}
              >
                <div
                  style={{
                    width: 26,
                    height: 26,
                    borderRadius: "50%",
                    background: active ? "#0b2545" : completed ? "#15803d" : "#cbd5e1",
                    color: "#ffffff",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: 12,
                    fontWeight: 700,
                    flexShrink: 0,
                  }}
                >
                  {completed && !active ? <Check size={14} /> : num}
                </div>
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontSize: 10, fontWeight: 700, textTransform: "uppercase", color: "#64748b" }}>
                    Step {num}
                  </div>
                  <div style={{ fontSize: 12, fontWeight: 700, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
                    {title}
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* ── Error Banner ─────────────────────────────────────────────────── */}
      {generationError && (
        <div
          style={{
            padding: "12px 16px",
            background: "#fef2f2",
            border: "1px solid #fecaca",
            borderRadius: 6,
            color: "#b91c1c",
            fontSize: 13,
            display: "flex",
            alignItems: "center",
            gap: 8,
          }}
        >
          <AlertTriangle size={16} />
          <span>{generationError}</span>
        </div>
      )}

      {/* ── AI Processing Overlay Card ───────────────────────────────────── */}
      {generating && (
        <div
          className="card fade-up"
          style={{
            background: "#ffffff",
            border: "2px solid #0b2545",
            borderRadius: 10,
            padding: 32,
            textAlign: "center",
            boxShadow: "var(--shadow-float)",
          }}
        >
          <div style={{ display: "inline-flex", alignItems: "center", justifyContent: "center", width: 52, height: 52, borderRadius: "50%", background: "#eff6ff", marginBottom: 14 }}>
            <Loader2 size={28} color="#0b2545" style={{ animation: "spin 1s linear infinite" }} />
          </div>
          <div style={{ fontSize: 18, fontWeight: 800, color: "#0b2545", marginBottom: 6 }}>
            {LOADING_MESSAGES[loadingMsgIdx]}
          </div>
          <p style={{ fontSize: 13, color: "#64748b", maxWidth: 460, margin: "0 auto 16px" }}>
            Sentinel AI Legal Assistant is formatting your statement chronologically and verifying statutory references under BNS &amp; BNSS 2023.
          </p>
          <div className="progress-bar-track" style={{ maxWidth: 340, margin: "0 auto", borderRadius: 4 }}>
            <div className="progress-bar-fill" />
          </div>
        </div>
      )}

      {/* ══════════════════════════════════════════════════════════════════ */}
      {/* STEP 1: DOCUMENT TYPE & COMPLAINANT DETAILS                        */}
      {/* ══════════════════════════════════════════════════════════════════ */}
      {!generating && step === 1 && (
        <div className="card fade-up" style={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 8, overflow: "hidden" }}>
          <div style={{ padding: "14px 20px", background: "#f8fafc", borderBottom: "1px solid #e2e8f0" }}>
            <div style={{ fontSize: 14, fontWeight: 800, color: "#0b2545" }}>
              Select Document Type &amp; Enter Complainant Details
            </div>
            <div style={{ fontSize: 12, color: "#64748b" }}>
              Choose the legal format appropriate for your situation and enter accurate contact details.
            </div>
          </div>

          <div style={{ padding: 20, display: "flex", flexDirection: "column", gap: 24 }}>
            {/* 4 Document Type Cards */}
            <div>
              <label className="field-label">
                Document Type <span className="required">*</span>
              </label>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))", gap: 12 }}>
                {templates.map((tpl) => {
                  const selected = form.documentType === tpl.id;
                  return (
                    <button
                      key={tpl.id}
                      type="button"
                      onClick={() => setForm((p) => ({ ...p, documentType: tpl.id }))}
                      style={{
                        padding: "14px",
                        borderRadius: 8,
                        border: selected ? "2px solid #0b2545" : "1px solid #cbd5e1",
                        background: selected ? "#eff6ff" : "#ffffff",
                        textAlign: "left",
                        cursor: "pointer",
                        display: "flex",
                        flexDirection: "column",
                        gap: 4,
                        transition: "all 0.15s",
                      }}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", width: "100%" }}>
                        <span style={{ fontSize: 14, fontWeight: 800, color: "#0b2545" }}>{tpl.title}</span>
                        {selected && <CheckCircle2 size={16} color="#0b2545" />}
                      </div>
                      <span style={{ fontSize: 11, fontWeight: 700, color: "#b45309" }}>{tpl.legal_basis}</span>
                      <span style={{ fontSize: 12, color: "#475569", lineHeight: "17px", marginTop: 2 }}>
                        {tpl.subtitle}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Complainant Fields */}
            <div>
              <div style={{ fontSize: 12, fontWeight: 700, color: "#0b2545", textTransform: "uppercase", borderBottom: "1px solid #e2e8f0", paddingBottom: 6, marginBottom: 14, display: "flex", alignItems: "center", gap: 6 }}>
                <User size={14} />
                <span>Complainant Details</span>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))", gap: 16 }}>
                <div>
                  <label className="field-label">Full Name <span className="required">*</span></label>
                  <input
                    type="text"
                    value={form.complainant.full_name}
                    onChange={(e) => updateNested("complainant", "full_name", e.target.value)}
                    placeholder="e.g. Rajesh Kumar Sharma"
                    style={inputStyle("complainant.full_name")}
                  />
                  {renderFieldError("complainant.full_name")}
                </div>

                <div>
                  <label className="field-label">Mobile Number <span className="required">*</span></label>
                  <input
                    type="tel"
                    value={form.complainant.mobile_number}
                    onChange={(e) => updateNested("complainant", "mobile_number", e.target.value)}
                    placeholder="e.g. 9876543210"
                    style={inputStyle("complainant.mobile_number")}
                  />
                  {renderFieldError("complainant.mobile_number")}
                </div>

                <div>
                  <label className="field-label">Email Address (Optional)</label>
                  <input
                    type="email"
                    value={form.complainant.email}
                    onChange={(e) => updateNested("complainant", "email", e.target.value)}
                    placeholder="e.g. name@example.com"
                    style={inputStyle("complainant.email")}
                  />
                  {renderFieldError("complainant.email")}
                </div>
              </div>

              <div style={{ marginTop: 14 }}>
                <label className="field-label">Residential Address <span className="required">*</span></label>
                <input
                  type="text"
                  value={form.complainant.residential_address}
                  onChange={(e) => updateNested("complainant", "residential_address", e.target.value)}
                  placeholder="House / Flat No., Street, Locality"
                  style={inputStyle("complainant.residential_address")}
                />
                {renderFieldError("complainant.residential_address")}
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 16, marginTop: 14 }}>
                <div>
                  <label className="field-label">City <span className="required">*</span></label>
                  <input
                    type="text"
                    value={form.complainant.city}
                    onChange={(e) => updateNested("complainant", "city", e.target.value)}
                    placeholder="e.g. New Delhi"
                    style={inputStyle("complainant.city")}
                  />
                  {renderFieldError("complainant.city")}
                </div>

                <div>
                  <label className="field-label">District <span className="required">*</span></label>
                  <input
                    type="text"
                    value={form.complainant.district}
                    onChange={(e) => updateNested("complainant", "district", e.target.value)}
                    placeholder="e.g. Central Delhi"
                    style={inputStyle("complainant.district")}
                  />
                  {renderFieldError("complainant.district")}
                </div>

                <div>
                  <label className="field-label">State <span className="required">*</span></label>
                  <input
                    type="text"
                    value={form.complainant.state}
                    onChange={(e) => updateNested("complainant", "state", e.target.value)}
                    placeholder="e.g. Delhi"
                    style={inputStyle("complainant.state")}
                  />
                  {renderFieldError("complainant.state")}
                </div>
              </div>
            </div>
          </div>

          <div style={{ padding: "14px 20px", background: "#f8fafc", borderTop: "1px solid #e2e8f0", display: "flex", justifyContent: "flex-end" }}>
            <button type="button" className="btn btn-primary" onClick={handleNextStep} style={{ background: "#0b2545" }}>
              <span>Next: Police Station &amp; Incident</span>
              <ArrowRight size={16} />
            </button>
          </div>
        </div>
      )}

      {/* ══════════════════════════════════════════════════════════════════ */}
      {/* STEP 2: POLICE STATION & INCIDENT DETAILS                          */}
      {/* ══════════════════════════════════════════════════════════════════ */}
      {!generating && step === 2 && (
        <div className="card fade-up" style={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 8, overflow: "hidden" }}>
          <div style={{ padding: "14px 20px", background: "#f8fafc", borderBottom: "1px solid #e2e8f0" }}>
            <div style={{ fontSize: 14, fontWeight: 800, color: "#0b2545" }}>
              Police Station &amp; Incident Details
            </div>
            <div style={{ fontSize: 12, color: "#64748b" }}>
              Specify the receiving police station and provide an accurate factual narrative of the incident.
            </div>
          </div>

          <div style={{ padding: 20, display: "flex", flexDirection: "column", gap: 24 }}>
            {/* Police Station Details */}
            <div>
              <div style={{ fontSize: 12, fontWeight: 700, color: "#0b2545", textTransform: "uppercase", borderBottom: "1px solid #e2e8f0", paddingBottom: 6, marginBottom: 14, display: "flex", alignItems: "center", gap: 6 }}>
                <Building2 size={14} />
                <span>Police Station Details</span>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 16 }}>
                <div>
                  <label className="field-label">Police Station Name <span className="required">*</span></label>
                  <input
                    type="text"
                    value={form.policeStation.station_name}
                    onChange={(e) => updateNested("policeStation", "station_name", e.target.value)}
                    placeholder="e.g. Connaught Place Police Station"
                    style={inputStyle("policeStation.station_name")}
                  />
                  {renderFieldError("policeStation.station_name")}
                </div>
                <div>
                  <label className="field-label">District <span className="required">*</span></label>
                  <input
                    type="text"
                    value={form.policeStation.district}
                    onChange={(e) => updateNested("policeStation", "district", e.target.value)}
                    placeholder="e.g. New Delhi"
                    style={inputStyle("policeStation.district")}
                  />
                  {renderFieldError("policeStation.district")}
                </div>
                <div>
                  <label className="field-label">State <span className="required">*</span></label>
                  <input
                    type="text"
                    value={form.policeStation.state}
                    onChange={(e) => updateNested("policeStation", "state", e.target.value)}
                    placeholder="e.g. Delhi"
                    style={inputStyle("policeStation.state")}
                  />
                  {renderFieldError("policeStation.state")}
                </div>
              </div>
            </div>

            {/* Incident Details */}
            <div>
              <div style={{ fontSize: 12, fontWeight: 700, color: "#0b2545", textTransform: "uppercase", borderBottom: "1px solid #e2e8f0", paddingBottom: 6, marginBottom: 14, display: "flex", alignItems: "center", gap: 6 }}>
                <MapPin size={14} />
                <span>Incident Details</span>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 16 }}>
                <div>
                  <label className="field-label">Incident Date <span className="required">*</span></label>
                  <input
                    type="date"
                    value={form.incident.incident_date}
                    onChange={(e) => updateNested("incident", "incident_date", e.target.value)}
                    style={inputStyle("incident.incident_date")}
                  />
                  {renderFieldError("incident.incident_date")}
                </div>
                <div>
                  <label className="field-label">Incident Time <span className="required">*</span></label>
                  <input
                    type="time"
                    value={form.incident.incident_time}
                    onChange={(e) => updateNested("incident", "incident_time", e.target.value)}
                    style={inputStyle("incident.incident_time")}
                  />
                  {renderFieldError("incident.incident_time")}
                </div>
                <div>
                  <label className="field-label">Incident Category <span className="required">*</span></label>
                  <input
                    type="text"
                    value={form.incident.incident_category}
                    onChange={(e) => updateNested("incident", "incident_category", e.target.value)}
                    placeholder="e.g. MOTOR VEHICLE THEFT / CYBER FRAUD"
                    style={inputStyle("incident.incident_category")}
                  />
                  {renderFieldError("incident.incident_category")}
                </div>
              </div>

              <div style={{ marginTop: 14 }}>
                <label className="field-label">Incident Location <span className="required">*</span></label>
                <input
                  type="text"
                  value={form.incident.incident_location}
                  onChange={(e) => updateNested("incident", "incident_location", e.target.value)}
                  placeholder="Exact street, landmark, parking lot, or online platform"
                  style={inputStyle("incident.incident_location")}
                />
                {renderFieldError("incident.incident_location")}
              </div>

              <div style={{ marginTop: 14 }}>
                <label className="field-label">Detailed Description of What Happened <span className="required">*</span></label>
                <textarea
                  rows={5}
                  value={form.incident.detailed_description}
                  onChange={(e) => updateNested("incident", "detailed_description", e.target.value)}
                  placeholder="Describe clearly what happened, in your own words. Sentinel AI will polish grammar and arrange events chronologically without altering your facts."
                  style={{
                    ...inputStyle("incident.detailed_description"),
                    resize: "vertical",
                    lineHeight: "20px",
                    fontFamily: "inherit",
                  }}
                />
                {renderFieldError("incident.detailed_description")}
              </div>
            </div>
          </div>

          <div style={{ padding: "14px 20px", background: "#f8fafc", borderTop: "1px solid #e2e8f0", display: "flex", justifyContent: "space-between", gap: 10 }}>
            <button type="button" className="btn btn-secondary" onClick={() => setStep(1)}>
              <ArrowLeft size={16} />
              <span>Back</span>
            </button>
            <button type="button" className="btn btn-primary" onClick={handleNextStep} style={{ background: "#0b2545" }}>
              <span>Next: Suspect, Witness &amp; Evidence</span>
              <ArrowRight size={16} />
            </button>
          </div>
        </div>
      )}

      {/* ══════════════════════════════════════════════════════════════════ */}
      {/* STEP 3: SUSPECT, WITNESS & EVIDENCE DETAILS                        */}
      {/* ══════════════════════════════════════════════════════════════════ */}
      {!generating && step === 3 && (
        <div className="card fade-up" style={{ background: "#ffffff", border: "1px solid #cbd5e1", borderRadius: 8, overflow: "hidden" }}>
          <div style={{ padding: "14px 20px", background: "#f8fafc", borderBottom: "1px solid #e2e8f0" }}>
            <div style={{ fontSize: 14, fontWeight: 800, color: "#0b2545" }}>
              Suspect, Witness &amp; Supporting Evidence (Optional)
            </div>
            <div style={{ fontSize: 12, color: "#64748b" }}>
              Provide any known suspect, witness, or supporting proof. Leave unknown details blank — AI will never fabricate them.
            </div>
          </div>

          <div style={{ padding: 20, display: "flex", flexDirection: "column", gap: 24 }}>
            {/* Suspect & Witness Grid */}
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))", gap: 20 }}>
              {/* Suspect Box */}
              <div style={{ background: "#f8fafc", padding: 16, borderRadius: 8, border: "1px solid #e2e8f0", display: "flex", flexDirection: "column", gap: 12 }}>
                <div style={{ fontSize: 12, fontWeight: 700, color: "#0b2545", textTransform: "uppercase", display: "flex", alignItems: "center", gap: 6 }}>
                  <Users size={14} />
                  <span>Suspect Details (All Optional)</span>
                </div>
                <div>
                  <label className="field-label">Suspect Name (Optional)</label>
                  <input
                    type="text"
                    value={form.suspect.suspect_name}
                    onChange={(e) => updateNested("suspect", "suspect_name", e.target.value)}
                    placeholder="Leave blank if unknown"
                    style={inputStyle("suspect.suspect_name")}
                  />
                </div>
                <div>
                  <label className="field-label">Suspect Description (Optional)</label>
                  <textarea
                    rows={2}
                    value={form.suspect.suspect_description}
                    onChange={(e) => updateNested("suspect", "suspect_description", e.target.value)}
                    placeholder="Height, clothing, vehicle number, phone number, UPI ID, etc."
                    style={{ ...inputStyle("suspect.suspect_description"), fontFamily: "inherit" }}
                  />
                </div>
                <div>
                  <label className="field-label">Known Address (Optional)</label>
                  <input
                    type="text"
                    value={form.suspect.known_address}
                    onChange={(e) => updateNested("suspect", "known_address", e.target.value)}
                    placeholder="Known residential or workplace address"
                    style={inputStyle("suspect.known_address")}
                  />
                </div>
              </div>

              {/* Witness Box */}
              <div style={{ background: "#f8fafc", padding: 16, borderRadius: 8, border: "1px solid #e2e8f0", display: "flex", flexDirection: "column", gap: 12 }}>
                <div style={{ fontSize: 12, fontWeight: 700, color: "#0b2545", textTransform: "uppercase", display: "flex", alignItems: "center", gap: 6 }}>
                  <Users size={14} />
                  <span>Witness Details (Optional)</span>
                </div>
                <div>
                  <label className="field-label">Witness Name</label>
                  <input
                    type="text"
                    value={form.witness.witness_name}
                    onChange={(e) => updateNested("witness", "witness_name", e.target.value)}
                    placeholder="Name of eyewitness (if any)"
                    style={inputStyle("witness.witness_name")}
                  />
                </div>
                <div>
                  <label className="field-label">Contact Information (Optional)</label>
                  <input
                    type="text"
                    value={form.witness.contact_info}
                    onChange={(e) => updateNested("witness", "contact_info", e.target.value)}
                    placeholder="Phone or email (optional)"
                    style={inputStyle("witness.contact_info")}
                  />
                </div>
                <div>
                  <label className="field-label">Witness Description (Optional)</label>
                  <textarea
                    rows={2}
                    value={form.witness.witness_description}
                    onChange={(e) => updateNested("witness", "witness_description", e.target.value)}
                    placeholder="What the witness saw or heard"
                    style={{ ...inputStyle("witness.witness_description"), fontFamily: "inherit" }}
                  />
                </div>
              </div>
            </div>

            {/* Evidence Details & Drag-and-Drop */}
            <div style={{ background: "#f8fafc", padding: 16, borderRadius: 8, border: "1px solid #e2e8f0" }}>
              <div style={{ fontSize: 12, fontWeight: 700, color: "#0b2545", textTransform: "uppercase", marginBottom: 12, display: "flex", alignItems: "center", gap: 6 }}>
                <UploadCloud size={14} />
                <span>Evidence Details &amp; Attachment Index</span>
              </div>

              {/* Categorized Upload Triggers */}
              <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginBottom: 12 }}>
                <input
                  ref={photoInputRef}
                  type="file"
                  accept=".jpg,.jpeg,.png,.webp"
                  multiple
                  hidden
                  onChange={(e) => {
                    handleFilesSelected(e.target.files, "photograph");
                    e.target.value = "";
                  }}
                />
                <input
                  ref={pdfInputRef}
                  type="file"
                  accept=".pdf"
                  multiple
                  hidden
                  onChange={(e) => {
                    handleFilesSelected(e.target.files, "pdf");
                    e.target.value = "";
                  }}
                />
                <input
                  ref={supportInputRef}
                  type="file"
                  accept=".txt,.csv,.doc,.docx,.pdf,.jpg,.jpeg,.png,.webp"
                  multiple
                  hidden
                  onChange={(e) => {
                    handleFilesSelected(e.target.files, "supporting");
                    e.target.value = "";
                  }}
                />

                <button type="button" className="btn btn-secondary-sm" onClick={() => photoInputRef.current?.click()} disabled={uploading}>
                  <ImageIcon size={14} />
                  <span>Upload Photographs</span>
                </button>
                <button type="button" className="btn btn-secondary-sm" onClick={() => pdfInputRef.current?.click()} disabled={uploading}>
                  <FileText size={14} />
                  <span>Upload PDF Documents</span>
                </button>
                <button type="button" className="btn btn-secondary-sm" onClick={() => supportInputRef.current?.click()} disabled={uploading}>
                  <FileIcon size={14} />
                  <span>Upload Supporting Evidence</span>
                </button>
              </div>

              {/* Drag and Drop Area */}
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragActive(true);
                }}
                onDragLeave={() => setDragActive(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragActive(false);
                  handleFilesSelected(e.dataTransfer.files);
                }}
                style={{
                  border: dragActive ? "2px dashed #0b2545" : "2px dashed #cbd5e1",
                  background: dragActive ? "#eff6ff" : "#ffffff",
                  borderRadius: 8,
                  padding: "18px 16px",
                  textAlign: "center",
                  marginBottom: 14,
                  transition: "all 0.15s",
                }}
              >
                <UploadCloud size={24} color="#0b2545" style={{ margin: "0 auto 6px" }} />
                <div style={{ fontSize: 13, fontWeight: 600, color: "#1e293b" }}>
                  {uploading ? "Validating evidence security & computing SHA-256..." : "Drag & drop photographs, PDFs, or documents here"}
                </div>
                <div style={{ fontSize: 11, color: "#64748b", marginTop: 2 }}>
                  Allowed: JPG, PNG, WEBP, PDF, TXT, CSV, DOC, DOCX (Max 5 MB each). Files are indexed securely in memory and never exposed publicly.
                </div>
              </div>

              {uploadError && (
                <div style={{ padding: "8px 12px", background: "#fef2f2", border: "1px solid #fecaca", borderRadius: 6, color: "#b91c1c", fontSize: 12, marginBottom: 12 }}>
                  {uploadError}
                </div>
              )}

              {/* Verified Uploaded Files List */}
              {form.evidenceFiles.length > 0 && (
                <div style={{ display: "flex", flexDirection: "column", gap: 6, marginBottom: 14 }}>
                  {form.evidenceFiles.map((f, idx) => (
                    <div
                      key={`${f.filename}-${idx}`}
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        padding: "8px 12px",
                        background: "#ffffff",
                        border: "1px solid #bbf7d0",
                        borderRadius: 6,
                        fontSize: 12,
                      }}
                    >
                      <div style={{ display: "flex", alignItems: "center", gap: 8, minWidth: 0 }}>
                        <CheckCircle2 size={14} color="#15803d" style={{ flexShrink: 0 }} />
                        <span style={{ fontWeight: 700, color: "#0b2545", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                          {f.filename}
                        </span>
                        <span className="chip chip-navy" style={{ height: 20, fontSize: 10 }}>
                          {f.category}
                        </span>
                        <span style={{ color: "#64748b" }}>
                          ({Math.max(1, Math.round(f.size_bytes / 1024))} KB)
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => removeEvidenceFile(idx)}
                        style={{ background: "none", border: "none", cursor: "pointer", color: "#b91c1c", padding: 4 }}
                        title="Remove file"
                      >
                        <X size={14} />
                      </button>
                    </div>
                  ))}
                </div>
              )}

              <div>
                <label className="field-label">Evidence Description (Optional)</label>
                <textarea
                  rows={2}
                  value={form.evidenceDescription}
                  onChange={(e) => setForm((p) => ({ ...p, evidenceDescription: e.target.value }))}
                  placeholder="Describe CCTV footage availability, purchase bills, bank transaction UTR IDs, or photos attached."
                  style={{ ...inputStyle("evidenceDescription"), fontFamily: "inherit" }}
                />
              </div>
            </div>
          </div>

          <div style={{ padding: "14px 20px", background: "#f8fafc", borderTop: "1px solid #e2e8f0", display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 10 }}>
            <button type="button" className="btn btn-secondary" onClick={() => setStep(2)}>
              <ArrowLeft size={16} />
              <span>Back</span>
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={handleGenerateComplaint}
              style={{ background: "#0b2545", padding: "0 24px" }}
            >
              <Sparkles size={16} color="#fbbf24" />
              <span>Generate Complaint</span>
            </button>
          </div>
        </div>
      )}

      {/* ══════════════════════════════════════════════════════════════════ */}
      {/* STEP 4: PROFESSIONAL PREVIEW, EDITOR & ONE-CLICK PDF DOWNLOAD      */}
      {/* ══════════════════════════════════════════════════════════════════ */}
      {!generating && step === 4 && generatedResult && (
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          {/* Action Toolbar */}
          <div
            className="card fade-up"
            style={{
              background: "#ffffff",
              border: "1px solid #cbd5e1",
              borderRadius: 8,
              padding: "14px 18px",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              flexWrap: "wrap",
              gap: 10,
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
              <button type="button" className="btn btn-secondary-sm" onClick={() => setStep(2)}>
                <Edit3 size={14} />
                <span>Edit Form Inputs</span>
              </button>

              <button
                type="button"
                className="btn btn-secondary-sm"
                disabled={refiningSection === "all"}
                onClick={() => handleRefineSection("all")}
              >
                {refiningSection === "all" ? (
                  <Loader2 size={14} style={{ animation: "spin 1s linear infinite" }} />
                ) : (
                  <RefreshCw size={14} />
                )}
                <span>Regenerate Complete Complaint</span>
              </button>

              <button type="button" className="btn btn-secondary-sm" onClick={handleCopyText}>
                {copied ? <Check size={14} color="#15803d" /> : <Copy size={14} />}
                <span>{copied ? "Copied!" : "Copy Complaint Text"}</span>
              </button>
            </div>

            <div style={{ fontSize: 11, color: "#64748b" }}>
              Model: <code>{generatedResult.model_used}</code>
            </div>
          </div>

          {/* Legal Accuracy Notice */}
          <div
            style={{
              padding: "12px 16px",
              background: "#fffbeb",
              border: "1px solid #fde68a",
              borderLeft: "4px solid #d97706",
              borderRadius: 6,
              fontSize: 12.5,
              color: "#92400e",
              lineHeight: "19px",
            }}
          >
            {generatedResult.legal_accuracy_notice}
          </div>

          {/* A4-Styled Document Preview & Inline Section Editor */}
          <div
            className="card fade-up"
            style={{
              background: "#ffffff",
              border: "1px solid #cbd5e1",
              borderRadius: 8,
              padding: "28px 26px",
              boxShadow: "var(--shadow-float)",
            }}
          >
            <div style={{ textAlign: "center", borderBottom: "2px solid #0b2545", paddingBottom: 14, marginBottom: 18 }}>
              <div style={{ fontSize: 11, fontWeight: 700, color: "#b45309", letterSpacing: "0.06em", textTransform: "uppercase" }}>
                DRAFT LEGAL APPLICATION • REVIEW &amp; VERIFY BEFORE SUBMISSION
              </div>
              <div style={{ fontSize: 20, fontWeight: 800, color: "#0b2545", marginTop: 4 }}>
                {generatedResult.document_type.toUpperCase()}
              </div>
              <div style={{ fontSize: 12, color: "#64748b", marginTop: 4 }}>
                Date: <strong>{generatedResult.sections.date}</strong> &nbsp;|&nbsp; Place:{" "}
                <strong>{generatedResult.sections.place}</strong>
              </div>
            </div>

            {/* Editable Sections */}
            <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
              {EDITABLE_SECTION_META.map(({ key, label, rows }) => {
                const value = generatedResult.sections[key] || "";
                const isEditing = editingSection === key;
                const isRefiningThis = refiningSection === key;
                const showingPrompt = showRefinePromptFor === key;

                return (
                  <div
                    key={key}
                    style={{
                      padding: "14px 16px",
                      borderRadius: 8,
                      border: isEditing ? "1.5px solid #0b2545" : "1px solid #e2e8f0",
                      background: isEditing ? "#f8fafc" : "#ffffff",
                    }}
                  >
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        flexWrap: "wrap",
                        gap: 8,
                        marginBottom: 8,
                      }}
                    >
                      <span style={{ fontSize: 12, fontWeight: 800, color: "#0b2545", textTransform: "uppercase", letterSpacing: "0.03em" }}>
                        {label}
                      </span>
                      <div style={{ display: "flex", gap: 6 }}>
                        {!isEditing ? (
                          <button
                            type="button"
                            onClick={() => {
                              setEditingSection(key);
                              setEditBuffer(value);
                            }}
                            style={{
                              padding: "3px 9px",
                              borderRadius: 4,
                              border: "1px solid #cbd5e1",
                              background: "#f8fafc",
                              fontSize: 11,
                              fontWeight: 600,
                              color: "#0b2545",
                              cursor: "pointer",
                              display: "inline-flex",
                              alignItems: "center",
                              gap: 4,
                            }}
                          >
                            <Edit3 size={11} />
                            <span>Edit</span>
                          </button>
                        ) : (
                          <>
                            <button
                              type="button"
                              onClick={() => handleSaveInlineEdit(key)}
                              style={{
                                padding: "3px 9px",
                                borderRadius: 4,
                                border: "none",
                                background: "#15803d",
                                fontSize: 11,
                                fontWeight: 600,
                                color: "#ffffff",
                                cursor: "pointer",
                                display: "inline-flex",
                                alignItems: "center",
                                gap: 4,
                              }}
                            >
                              <Check size={11} />
                              <span>Save</span>
                            </button>
                            <button
                              type="button"
                              onClick={() => setEditingSection(null)}
                              style={{
                                padding: "3px 9px",
                                borderRadius: 4,
                                border: "1px solid #cbd5e1",
                                background: "#ffffff",
                                fontSize: 11,
                                fontWeight: 600,
                                color: "#475569",
                                cursor: "pointer",
                              }}
                            >
                              Cancel
                            </button>
                          </>
                        )}

                        <button
                          type="button"
                          disabled={isRefiningThis}
                          onClick={() =>
                            setShowRefinePromptFor((cur) => (cur === key ? null : key))
                          }
                          style={{
                            padding: "3px 9px",
                            borderRadius: 4,
                            border: "1px solid #bfdbfe",
                            background: "#eff6ff",
                            fontSize: 11,
                            fontWeight: 600,
                            color: "#1e40af",
                            cursor: "pointer",
                            display: "inline-flex",
                            alignItems: "center",
                            gap: 4,
                          }}
                        >
                          {isRefiningThis ? (
                            <Loader2 size={11} style={{ animation: "spin 1s linear infinite" }} />
                          ) : (
                            <RefreshCw size={11} />
                          )}
                          <span>Regenerate Section</span>
                        </button>
                      </div>
                    </div>

                    {showingPrompt && (
                      <div style={{ display: "flex", gap: 8, marginBottom: 10, flexWrap: "wrap" }}>
                        <input
                          type="text"
                          value={refineInstruction}
                          onChange={(e) => setRefineInstruction(e.target.value)}
                          placeholder="Optional instruction (e.g. 'Make more concise' or 'Add emphasis on CCTV preservation')"
                          style={{
                            flex: 1,
                            minWidth: 200,
                            padding: "6px 10px",
                            borderRadius: 4,
                            border: "1px solid #93c5fd",
                            fontSize: 12,
                          }}
                        />
                        <button
                          type="button"
                          onClick={() => handleRefineSection(key)}
                          disabled={isRefiningThis}
                          style={{
                            padding: "6px 12px",
                            borderRadius: 4,
                            border: "none",
                            background: "#0b2545",
                            color: "#ffffff",
                            fontSize: 12,
                            fontWeight: 600,
                            cursor: "pointer",
                          }}
                        >
                          Apply AI Refinement
                        </button>
                      </div>
                    )}

                    {isEditing ? (
                      <textarea
                        rows={rows}
                        value={editBuffer}
                        onChange={(e) => setEditBuffer(e.target.value)}
                        style={{
                          width: "100%",
                          padding: "10px 12px",
                          borderRadius: 6,
                          border: "1px solid #0b2545",
                          fontSize: 14,
                          lineHeight: "22px",
                          fontFamily: "inherit",
                        }}
                      />
                    ) : (
                      <div style={{ fontSize: 14, color: "#1e293b", lineHeight: "22px", whiteSpace: "pre-wrap" }}>
                        {value}
                      </div>
                    )}
                  </div>
                );
              })}

              {/* Potentially Relevant Legal Provisions (Read-Only Verified Panel) */}
              <div style={{ padding: "14px 16px", borderRadius: 8, border: "1px solid #bfdbfe", background: "#eff6ff" }}>
                <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
                  <Scale size={15} color="#0b2545" />
                  <span style={{ fontSize: 12, fontWeight: 800, color: "#0b2545", textTransform: "uppercase" }}>
                    Potentially Relevant Legal Provisions (Preliminary Suggestions — Verification Required)
                  </span>
                </div>
                {generatedResult.sections.potentially_relevant_legal_provisions?.length > 0 ? (
                  <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                    {generatedResult.sections.potentially_relevant_legal_provisions.map((p, i) => (
                      <div key={i} style={{ background: "#ffffff", padding: "10px 12px", borderRadius: 6, border: "1px solid #dbeafe" }}>
                        <div style={{ fontSize: 13, fontWeight: 700, color: "#0b2545" }}>{p.section}</div>
                        <div style={{ fontSize: 12.5, color: "#334155", marginTop: 2 }}>{p.reason}</div>
                        <div style={{ fontSize: 11, color: "#b45309", marginTop: 3, fontWeight: 600 }}>
                          {p.verification_status}
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div style={{ fontSize: 13, color: "#475569" }}>
                    Applicable statutory provisions will be determined during official police inquiry.
                  </div>
                )}
              </div>

              {/* Date, Place & Signature Editable Row */}
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 12, paddingTop: 8 }}>
                <div>
                  <label className="field-label">Date</label>
                  <input
                    type="text"
                    value={generatedResult.sections.date}
                    onChange={(e) =>
                      setGeneratedResult((p) => ({
                        ...p,
                        sections: { ...p.sections, date: e.target.value },
                      }))
                    }
                    style={inputStyle("date")}
                  />
                </div>
                <div>
                  <label className="field-label">Place</label>
                  <input
                    type="text"
                    value={generatedResult.sections.place}
                    onChange={(e) =>
                      setGeneratedResult((p) => ({
                        ...p,
                        sections: { ...p.sections, place: e.target.value },
                      }))
                    }
                    style={inputStyle("place")}
                  />
                </div>
                <div>
                  <label className="field-label">Signature Name</label>
                  <input
                    type="text"
                    value={generatedResult.sections.signature}
                    onChange={(e) =>
                      setGeneratedResult((p) => ({
                        ...p,
                        sections: { ...p.sections, signature: e.target.value },
                      }))
                    }
                    style={inputStyle("signature")}
                  />
                </div>
              </div>
            </div>
          </div>

          {/* Explicit Confirmation & One-Click PDF Download Card */}
          <div
            className="card fade-up"
            style={{
              background: "#f8fafc",
              border: "2px solid #0b2545",
              borderRadius: 8,
              padding: "18px 20px",
              display: "flex",
              flexDirection: "column",
              gap: 14,
            }}
          >
            <label style={{ display: "flex", alignItems: "flex-start", gap: 10, cursor: "pointer", fontSize: 13.5, color: "#0f172a" }}>
              <input
                type="checkbox"
                checked={userConfirmed}
                onChange={(e) => setUserConfirmed(e.target.checked)}
                style={{ width: 18, height: 18, marginTop: 2, accentColor: "#0b2545", cursor: "pointer" }}
              />
              <span>
                <strong>Confirmation Required:</strong> I have reviewed and verified all facts, dates, names, and sections in the complaint preview above. I understand this is a draft application for submission and <strong>not</strong> an officially registered FIR, and Sentinel AI does not automatically transmit complaints to police.
              </span>
            </label>

            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
              <span style={{ fontSize: 12, color: "#475569" }}>
                Exports formatted A4 legal PDF ({generatedResult.language === "HI" ? "Hindi Unicode" : "English"}) with page numbering &amp; Evidence Index.
              </span>

              <button
                type="button"
                className="btn btn-primary"
                disabled={!userConfirmed || downloadingPdf}
                onClick={handleDownloadPdf}
                style={{
                  background: userConfirmed ? "#0b2545" : "#94a3b8",
                  borderColor: userConfirmed ? "#0b2545" : "#94a3b8",
                  padding: "0 24px",
                }}
              >
                {downloadingPdf ? (
                  <Loader2 size={16} style={{ animation: "spin 1s linear infinite" }} />
                ) : (
                  <Download size={16} color="#fbbf24" />
                )}
                <span>{downloadingPdf ? "Rendering PDF..." : "Download PDF"}</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
