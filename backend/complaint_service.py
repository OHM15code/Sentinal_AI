"""
complaint_service.py

AI-Powered FIR & Police Complaint Generator Service for Sentinel AI.

Provides:
- Authoritative complaint templates (Police Complaint, FIR Registration Request, Zero FIR Request, General Legal Complaint)
- Secure evidence upload validation (extension, magic bytes, size limit, filename sanitization, SHA-256)
- AI-powered formal legal drafting & section refinement (reusing existing legal_service LLM pipeline)
- Multi-page Unicode ReportLab A4 PDF generation (English & Hindi Devanagari support)
"""

import hashlib
import io
import json
import os
import re
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .legal_service import (
    CRIME_KNOWLEDGE_BASE,
    DEFAULT_KNOWLEDGE,
    HF_MODEL_NAME,
    _call_cloud_legal_engine,
    _call_hf_qwen_model,
    _match_crime_category,
)
from .models import (
    ComplaintGenerateRequest,
    ComplaintGenerateResponse,
    ComplaintPdfRequest,
    ComplaintRefineRequest,
    ComplaintRefineResponse,
    ComplaintTemplateInfo,
    EvidenceFileItem,
    StructuredComplaintSections,
    SuggestedLegalProvision,
)

LEGAL_ACCURACY_NOTICE = (
    "IMPORTANT LEGAL NOTICE: This document is an AI-assisted draft complaint/application prepared from user-provided facts. "
    "It is NOT an officially registered FIR. Suggested BNS/BNSS/BSA/IT Act provisions are preliminary references requiring "
    "verification by the investigating officer or a qualified advocate."
)

LEGAL_ACCURACY_NOTICE_HI = (
    "महत्वपूर्ण विधिक सूचना: यह दस्तावेज़ उपयोगकर्ता द्वारा दिए गए तथ्यों के आधार पर तैयार एक एआई-सहायता प्राप्त शिकायत प्रारूप है। "
    "यह आधिकारिक रूप से पंजीकृत एफआईआर (FIR) नहीं है। सुझाई गई बीएनएस/बीएनएसएस धाराएं प्रारंभिक संदर्भ हैं, जिनका सत्यापन जांच अधिकारी या अधिवक्ता द्वारा आवश्यक है।"
)

MAX_EVIDENCE_BYTES = 5 * 1024 * 1024  # 5 MB per file

ALLOWED_EVIDENCE_TYPES: Dict[str, dict] = {
    ".jpg": {"category": "photograph", "mime": "image/jpeg"},
    ".jpeg": {"category": "photograph", "mime": "image/jpeg"},
    ".png": {"category": "photograph", "mime": "image/png"},
    ".webp": {"category": "photograph", "mime": "image/webp"},
    ".pdf": {"category": "pdf", "mime": "application/pdf"},
    ".txt": {"category": "supporting", "mime": "text/plain"},
    ".csv": {"category": "supporting", "mime": "text/csv"},
    ".doc": {"category": "supporting", "mime": "application/msword"},
    ".docx": {
        "category": "supporting",
        "mime": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    },
}

# Authoritative static statutory catalog for anti-hallucination verification
VERIFIED_PROVISIONS_CATALOG: Dict[str, Tuple[str, str]] = {
    "303": ("Section 303, Bharatiya Nyaya Sanhita (BNS), 2023", "Dishonest taking of movable property without consent (Theft)."),
    "304": ("Section 304, Bharatiya Nyaya Sanhita (BNS), 2023", "Snatching by sudden, quick, or forcible seizure of movable property."),
    "305": ("Section 305, Bharatiya Nyaya Sanhita (BNS), 2023", "Theft committed in a dwelling house, vehicle, or place of custody."),
    "309": ("Section 309, Bharatiya Nyaya Sanhita (BNS), 2023", "Robbery — theft or extortion accompanied by hurt or fear of instant harm."),
    "310": ("Section 310, Bharatiya Nyaya Sanhita (BNS), 2023", "Punishment for robbery or dacoity."),
    "316": ("Section 316, Bharatiya Nyaya Sanhita (BNS), 2023", "Criminal breach of trust regarding entrusted property or funds."),
    "318": ("Section 318, Bharatiya Nyaya Sanhita (BNS), 2023", "Cheating and dishonestly inducing delivery of property or money."),
    "319": ("Section 319, Bharatiya Nyaya Sanhita (BNS), 2023", "Cheating by personation."),
    "324": ("Section 324, Bharatiya Nyaya Sanhita (BNS), 2023", "Mischief and wrongful destruction or damage to property."),
    "329": ("Section 329, Bharatiya Nyaya Sanhita (BNS), 2023", "Criminal trespass and house-trespass."),
    "331": ("Section 331, Bharatiya Nyaya Sanhita (BNS), 2023", "Lurking house-trespass or house-breaking."),
    "351": ("Section 351, Bharatiya Nyaya Sanhita (BNS), 2023", "Criminal intimidation and threats of injury."),
    "115": ("Section 115, Bharatiya Nyaya Sanhita (BNS), 2023", "Voluntarily causing bodily pain, disease, or infirmity (Hurt)."),
    "117": ("Section 117, Bharatiya Nyaya Sanhita (BNS), 2023", "Voluntarily causing grievous hurt."),
    "130": ("Section 130, Bharatiya Nyaya Sanhita (BNS), 2023", "Use of criminal force without consent."),
    "131": ("Section 131, Bharatiya Nyaya Sanhita (BNS), 2023", "Assault or criminal force otherwise than on grave provocation."),
    "85": ("Section 85, Bharatiya Nyaya Sanhita (BNS), 2023", "Cruelty by husband or relative of husband of a woman."),
    "86": ("Section 86, Bharatiya Nyaya Sanhita (BNS), 2023", "Statutory definition of physical or mental cruelty."),
    "74": ("Section 74, Bharatiya Nyaya Sanhita (BNS), 2023", "Assault or criminal force to a woman with intent to outrage modesty."),
    "75": ("Section 75, Bharatiya Nyaya Sanhita (BNS), 2023", "Sexual harassment."),
    "78": ("Section 78, Bharatiya Nyaya Sanhita (BNS), 2023", "Physical or electronic stalking."),
    "173": ("Section 173, Bharatiya Nagarik Suraksha Sanhita (BNSS), 2023", "Mandatory registration of FIR in cognizable cases, including Zero FIR and free copy."),
    "173(1)": ("Section 173(1), BNSS, 2023", "Right to register a Zero FIR at any police station irrespective of territorial jurisdiction."),
    "173(4)": ("Section 173(4), BNSS, 2023", "Escalation to Superintendent of Police if SHO declines FIR registration."),
    "175(3)": ("Section 175(3), BNSS, 2023", "Magistrate direction for police investigation."),
    "176(3)": ("Section 176(3), BNSS, 2023", "Mandatory forensic inspection in serious offences punishable with 7+ years."),
    "63": ("Section 63, Bharatiya Sakshya Adhiniyam (BSA), 2023", "Admissibility and certification of electronic and digital records."),
    "66C": ("Section 66C, Information Technology Act, 2000", "Fraudulent use of identity features, passwords, or digital signatures."),
    "66D": ("Section 66D, Information Technology Act, 2000", "Cheating by personation using computer resources or communication devices."),
    "12 PWDVA": ("Section 12, Protection of Women from Domestic Violence Act, 2005", "Application to Magistrate for protection, residence, and monetary relief."),
}


COMPLAINT_TEMPLATES: List[ComplaintTemplateInfo] = [
    ComplaintTemplateInfo(
        id="Police Complaint",
        title="Police Complaint",
        title_hi="पुलिस शिकायत पत्र",
        subtitle="Written application to the Officer-in-Charge requesting inquiry & action",
        legal_basis="Section 173 / 174 BNSS, 2023",
        description="Formal narrative complaint addressed to the local Station House Officer (SHO) documenting facts, evidence, and requesting police inquiry and protection.",
        recommended_for="General incidents, property loss, threats, disputes, or non-emergency reporting.",
    ),
    ComplaintTemplateInfo(
        id="FIR Registration Request",
        title="FIR Registration Request",
        title_hi="प्राथमिकी (FIR) पंजीकरण अनुरोध",
        subtitle="Formal request for mandatory registration of First Information Report",
        legal_basis="Section 173(1) & 173(2) BNSS, 2023",
        description="Structured application explicitly invoking Section 173 BNSS for mandatory registration of a cognizable offence and requesting a free stamped FIR copy.",
        recommended_for="Theft, robbery, assault, cyber financial fraud, burglary, and other cognizable offences.",
    ),
    ComplaintTemplateInfo(
        id="Zero FIR Request",
        title="Zero FIR Request",
        title_hi="जीरो एफआईआर (Zero FIR) आवेदन",
        subtitle="Cross-jurisdictional FIR filing at the nearest accessible police station",
        legal_basis="Section 173(1) BNSS, 2023 (Zero FIR Mandate)",
        description="Application requesting immediate recording of a Zero FIR irrespective of territorial jurisdiction and onward transfer to the competent police station.",
        recommended_for="Incidents during travel, highway offences, outstation cyber fraud, or urgent complaints away from the scene.",
    ),
    ComplaintTemplateInfo(
        id="General Legal Complaint",
        title="General Legal Complaint",
        title_hi="सामान्य विधिक शिकायत / अभ्यावेदन",
        subtitle="Comprehensive formal representation for authorities or senior police officers",
        legal_basis="BNSS 2023 & Constitutional Remedies",
        description="Formal legal representation suitable for submitting to senior police officers (SP/DCP under Sec 173(4) BNSS) or statutory authorities.",
        recommended_for="Supervisory escalation, prolonged inaction, civil-criminal grievance records, or multi-agency complaints.",
    ),
]


def get_complaint_templates() -> List[ComplaintTemplateInfo]:
    """Return all four supported complaint templates."""
    return COMPLAINT_TEMPLATES


# ── Evidence Validation & Sanitization ───────────────────────────────────────

def _sanitize_filename(raw_name: str) -> str:
    """Strip directories and unsafe characters from uploaded filenames."""
    base = os.path.basename(raw_name or "evidence_file").strip()
    name, ext = os.path.splitext(base)
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._") or "evidence"
    safe_ext = re.sub(r"[^A-Za-z0-9.]+", "", ext.lower())
    return f"{safe_name[:80]}{safe_ext[:10]}"


def _verify_magic_bytes(ext: str, content: bytes) -> bool:
    """Verify binary file signatures so disguised executables cannot pass validation."""
    if len(content) == 0:
        return False

    if ext in {".jpg", ".jpeg"}:
        return content.startswith(b"\xff\xd8\xff")
    if ext == ".png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if ext == ".webp":
        return len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    if ext == ".pdf":
        return content.lstrip().startswith(b"%PDF-")
    if ext in {".txt", ".csv"}:
        if b"\x00" in content[:4096]:
            return False
        # Reject obvious HTML/script payloads disguised as plain text
        head = content[:512].lower()
        if any(sig in head for sig in [b"<script", b"<!doctype html", b"<html"]):
            return False
        return True
    if ext == ".docx":
        return content.startswith(b"PK\x03\x04")
    if ext == ".doc":
        return content.startswith(b"\xd0\xcf\x11\xe0")
    return False


def validate_and_index_evidence(
    filename: str,
    content_bytes: bytes,
    declared_mime: Optional[str] = None,
    requested_category: Optional[str] = None,
) -> EvidenceFileItem:
    """
    Validate size, extension, and magic signature of an uploaded evidence file.
    Does NOT write or execute files on the server; returns sanitized metadata only.
    """
    sanitized = _sanitize_filename(filename)
    _, ext = os.path.splitext(sanitized.lower())

    if ext not in ALLOWED_EVIDENCE_TYPES:
        raise ValueError(
            f"Unsupported file type '{ext or 'unknown'}'. Allowed formats: JPG, JPEG, PNG, WEBP, PDF, TXT, CSV, DOC, DOCX."
        )

    size = len(content_bytes)
    if size == 0:
        raise ValueError(f"File '{sanitized}' is empty (0 bytes).")
    if size > MAX_EVIDENCE_BYTES:
        raise ValueError(
            f"File '{sanitized}' exceeds the 5 MB limit ({size / (1024 * 1024):.2f} MB)."
        )

    if not _verify_magic_bytes(ext, content_bytes):
        raise ValueError(
            f"File '{sanitized}' failed security content verification for '{ext}' format."
        )

    spec = ALLOWED_EVIDENCE_TYPES[ext]
    category = requested_category if requested_category in {"photograph", "pdf", "supporting"} else spec["category"]
    digest = hashlib.sha256(content_bytes).hexdigest()

    return EvidenceFileItem(
        filename=sanitized,
        category=category,
        size_bytes=size,
        mime_type=spec["mime"],
        sha256=digest,
    )


# ── Legal Provision Verification & Matching ──────────────────────────────────

def _build_verified_provisions_for_request(
    req: ComplaintGenerateRequest,
) -> List[SuggestedLegalProvision]:
    """
    Build verified statutory suggestions based strictly on incident category,
    document type, and facts — never fabricating sections.
    """
    lookup_key = req.predicted_crime or req.incident.incident_category
    cat_key, info = _match_crime_category(lookup_key)
    provisions: List[SuggestedLegalProvision] = []
    seen_sections = set()

    def _add_catalog(key: str, custom_reason: Optional[str] = None):
        if key in VERIFIED_PROVISIONS_CATALOG:
            sec, default_reason = VERIFIED_PROVISIONS_CATALOG[key]
            if sec not in seen_sections:
                seen_sections.add(sec)
                provisions.append(
                    SuggestedLegalProvision(
                        section=sec,
                        reason=custom_reason or default_reason,
                    )
                )

    desc_upper = f"{req.incident.incident_category} {req.incident.detailed_description}".upper()

    # Document-type procedural provisions
    if req.document_type == "Zero FIR Request":
        _add_catalog(
            "173(1)",
            "Mandates registration of a Zero FIR at any police station irrespective of territorial jurisdiction.",
        )
    else:
        _add_catalog(
            "173",
            "Governs registration of information regarding cognizable offences and entitlement to a free copy.",
        )

    # Map category to verified substantive sections
    if cat_key == "MOTOR VEHICLE THEFT" or any(w in desc_upper for w in ["VEHICLE", "MOTORCYCLE", "BIKE", "CAR", "SCOOTER", "AUTO"]):
        _add_catalog("303", "Applies to dishonest taking of movable property (motor vehicle) without owner's consent.")
        _add_catalog("305", "May apply if theft occurred from a dwelling house or enclosed premise/vehicle custody.")
    elif cat_key == "THEFT" or any(w in desc_upper for w in ["THEFT", "STOLEN", "PICKPOCKET", "PURSE", "LAPTOP", "MOBILE"]):
        _add_catalog("303", "Applies to dishonest removal of movable property without consent.")
        if any(w in desc_upper for w in ["HOUSE", "HOME", "BUILDING", "APARTMENT", "ROOM"]):
            _add_catalog("305", "May apply where theft occurred inside a dwelling house or building.")
    elif cat_key == "ROBBERY" or any(w in desc_upper for w in ["ROBBERY", "SNATCH", "LOOT"]):
        if "SNATCH" in desc_upper:
            _add_catalog("304", "Applies to sudden forcible snatching of movable property from a person.")
        _add_catalog("309", "Applies when theft or extortion involves violence, wrongful restraint, or fear of instant hurt.")
    elif cat_key == "BURGLARY" or any(w in desc_upper for w in ["BURGLARY", "BREAK", "FORCIBLE ENTRY", "TRESPASS"]):
        _add_catalog("329", "Applies to unauthorized criminal entry into property or dwelling.")
        _add_catalog("331", "May apply to house-breaking or lurking house-trespass.")
    elif cat_key == "DECEPTIVE PRACTICE" or any(w in desc_upper for w in ["CYBER", "UPI", "SCAM", "FRAUD", "PHISHING", "CHEAT", "OTP"]):
        _add_catalog("318", "Applies to dishonest inducement causing wrongful financial loss or delivery of property.")
        _add_catalog("66C", "May apply if stolen passwords, OTPs, or digital credentials were misused.")
        _add_catalog("66D", "May apply if impersonation via phone, app, or computer resource was used.")
    elif cat_key == "BATTERY" or any(w in desc_upper for w in ["HURT", "INJURY", "BEAT", "HIT", "BLEEDING", "WEAPON"]):
        _add_catalog("115", "Applies to voluntarily causing bodily hurt.")
        if any(w in desc_upper for w in ["FRACTURE", "GRIEVOUS", "SEVERE", "KNIFE", "ROD", "WEAPON"]):
            _add_catalog("117", "May apply if injuries qualify as grievous hurt.")
    elif cat_key == "ASSAULT" or any(w in desc_upper for w in ["ASSAULT", "THREAT", "INTIMIDAT"]):
        _add_catalog("131", "Applies to assault or use of criminal force without grave provocation.")
        _add_catalog("351", "May apply if threats of injury to person, reputation, or property were made.")
    elif cat_key == "DOMESTIC VIOLENCE" or any(w in desc_upper for w in ["DOMESTIC", "HUSBAND", "IN-LAWS", "CRUELTY", "DOWRY"]):
        _add_catalog("85", "Applies to physical or mental cruelty against a married woman by husband or relatives.")
        _add_catalog("12 PWDVA", "Provides civil protection, residence, and monetary relief orders before a Magistrate.")
    elif cat_key == "CRIMINAL DAMAGE" or any(w in desc_upper for w in ["DAMAGE", "VANDAL", "DESTROY", "BROKEN"]):
        _add_catalog("324", "Applies to intentional mischief causing wrongful loss or damage to property.")
    elif cat_key == "SEX OFFENSE" or any(w in desc_upper for w in ["STALK", "HARASS", "MODESTY"]):
        _add_catalog("74", "Applies to criminal force with intent to outrage modesty.")
        _add_catalog("75", "Applies to unwelcome physical contact or sexual harassment.")
        _add_catalog("78", "May apply to persistent physical or electronic stalking.")

    # Evidence rule if digital/electronic or any evidence attached
    has_electronic = bool(req.evidence and req.evidence.files) or any(
        w in desc_upper for w in ["CCTV", "SCREENSHOT", "WHATSAPP", "UPI", "VIDEO", "CALL", "EMAIL", "DIGITAL"]
    )
    if has_electronic:
        _add_catalog(
            "63",
            "Governs admissibility and certification of electronic records, CCTV footage, screenshots, and digital logs.",
        )

    # Cap to verified list (already guaranteed from catalog)
    return provisions[:6]


def _verify_ai_provisions(
    ai_provisions_raw: list,
    fallback_provisions: List[SuggestedLegalProvision],
) -> List[SuggestedLegalProvision]:
    """
    Filter any AI-suggested legal provisions against the authoritative statutory catalog.
    Never allow hallucinated or unverified section numbers into the final complaint.
    """
    if not isinstance(ai_provisions_raw, list) or not ai_provisions_raw:
        return fallback_provisions

    verified: List[SuggestedLegalProvision] = []
    seen = set()

    for item in ai_provisions_raw:
        if not isinstance(item, dict):
            continue
        raw_sec = str(item.get("section", "")).strip()
        raw_reason = str(item.get("reason", "")).strip()
        if not raw_sec:
            continue

        matched_entry = None
        for code, (canon_sec, default_reason) in VERIFIED_PROVISIONS_CATALOG.items():
            # Match exact statutory token (e.g. '303', '173(1)', '66D', '63')
            pattern = rf"(?<![A-Za-z0-9]){re.escape(code)}(?![A-Za-z0-9])"
            if re.search(pattern, raw_sec, flags=re.IGNORECASE):
                matched_entry = (canon_sec, default_reason)
                break

        if matched_entry and matched_entry[0] not in seen:
            seen.add(matched_entry[0])
            verified.append(
                SuggestedLegalProvision(
                    section=matched_entry[0],
                    reason=raw_reason or matched_entry[1],
                )
            )

    return verified if verified else fallback_provisions


def _clean_json_str(text: str) -> str:
    """Extract JSON block cleanly from LLM output."""
    cleaned = text.strip()
    if "```json" in cleaned:
        cleaned = cleaned.split("```json", 1)[1].split("```", 1)[0].strip()
    elif "```" in cleaned:
        cleaned = cleaned.split("```", 1)[1].split("```", 1)[0].strip()
    # Find outermost braces if extra commentary surrounds JSON
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    return cleaned


# ── Deterministic Template Fallback Generator ────────────────────────────────

def _build_deterministic_sections(
    req: ComplaintGenerateRequest,
    verified_provisions: List[SuggestedLegalProvision],
) -> StructuredComplaintSections:
    """
    Strictly fact-preserving formal complaint constructor used when cloud/HF LLM
    is unavailable or as structural safety net.
    """
    is_hi = req.language.upper() == "HI"
    today_str = datetime.now().strftime("%d-%m-%Y")
    c = req.complainant
    ps = req.police_station
    inc = req.incident
    sus = req.suspect
    wit = req.witness
    ev = req.evidence

    email_part = f"\nEmail: {c.email}" if c.email and c.email.strip() else ""
    email_part_hi = f"\nईमेल: {c.email}" if c.email and c.email.strip() else ""

    if is_hi:
        recipient = (
            f"सेवा में,\n"
            f"थाना प्रभारी महोदय (SHO),\n"
            f"{ps.station_name},\n"
            f"जिला {ps.district}, {ps.state}"
        )

        subj_map = {
            "Police Complaint": f"विषय: {inc.incident_category} से संबंधित घटना की पुलिस शिकायत एवं जांच हेतु आवेदन।",
            "FIR Registration Request": f"विषय: भारतीय नागरिक सुरक्षा संहिता (BNSS) की धारा 173 के अंतर्गत {inc.incident_category} के संबंध में प्राथमिकी (FIR) दर्ज करने हेतु अनुरोध।",
            "Zero FIR Request": f"विषय: बीएनएसएस की धारा 173(1) के अंतर्गत {inc.incident_category} के संबंध में ज़ीरो एफआईआर (Zero FIR) दर्ज करने एवं स्थानांतरण हेतु अनुरोध।",
            "General Legal Complaint": f"विषय: {inc.incident_category} के संबंध में औपचारिक विधिक शिकायत एवं आवश्यक कार्रवाई हेतु आवेदन।",
        }
        subject = subj_map.get(req.document_type, subj_map["Police Complaint"])

        complainant_info = (
            f"नाम: {c.full_name}\n"
            f"मोबाइल नंबर: {c.mobile_number}{email_part_hi}\n"
            f"पता: {c.residential_address}, शहर {c.city}, जिला {c.district}, {c.state}"
        )

        background = (
            f"मैं {c.full_name}, निवासी {c.residential_address}, {c.city}, {c.district}, {c.state}, "
            f"यह औपचारिक आवेदन दिनांक {inc.incident_date} को लगभग {inc.incident_time} बजे "
            f"{inc.incident_location} पर घटित '{inc.incident_category}' से संबंधित घटना की सूचना देने के लिए प्रस्तुत कर रहा/रही हूँ।"
        )

        detailed_desc = (
            f"घटना का विस्तृत विवरण इस प्रकार है: {inc.detailed_description.strip()}"
        )

        chronology = (
            f"1. दिनांक एवं समय: घटना दिनांक {inc.incident_date} को समय लगभग {inc.incident_time} बजे घटित हुई।\n"
            f"2. घटना स्थल: {inc.incident_location}।\n"
            f"3. घटनाक्रम: {inc.detailed_description.strip()}\n"
            f"4. रिपोर्टिंग: तत्पश्चात, यह औपचारिक शिकायत पुलिस जांच एवं विधिक कार्रवाई हेतु प्रस्तुत की जा रही है।"
        )

        if sus and (sus.suspect_name or sus.suspect_description or sus.known_address):
            parts = []
            if sus.suspect_name:
                parts.append(f"संदिग्ध का नाम: {sus.suspect_name}")
            if sus.suspect_description:
                parts.append(f"विवरण / हुलिया: {sus.suspect_description}")
            if sus.known_address:
                parts.append(f"ज्ञात पता: {sus.known_address}")
            suspect_info = "\n".join(parts)
        else:
            suspect_info = "संदिग्ध का नाम या पहचान वर्तमान में अज्ञात है / आवेदक द्वारा प्रदान नहीं की गई है।"

        if wit and (wit.witness_name or wit.contact_info or wit.witness_description):
            wparts = []
            if wit.witness_name:
                wparts.append(f"गवाह का नाम: {wit.witness_name}")
            if wit.contact_info:
                wparts.append(f"संपर्क जानकारी: {wit.contact_info}")
            if wit.witness_description:
                wparts.append(f"विवरण: {wit.witness_description}")
            witness_info = "\n".join(wparts)
        else:
            witness_info = "इस समय किसी गवाह का विवरण दर्ज नहीं किया गया है।"

        ev_parts = []
        if ev and ev.evidence_description:
            ev_parts.append(f"साक्ष्य विवरण: {ev.evidence_description}")
        if ev and ev.files:
            ev_parts.append(
                "संलग्न सहायक फाइलें: " + ", ".join(f"{f.filename} ({f.category})" for f in ev.files)
            )
        evidence_info = "\n".join(ev_parts) if ev_parts else "इस समय कोई अतिरिक्त दस्तावेज़ या साक्ष्य संलग्न नहीं किया गया है।"

        if req.document_type == "Zero FIR Request":
            action_req = (
                "अतः आपसे विनम्र अनुरोध है कि कृपया भारतीय नागरिक सुरक्षा संहिता (BNSS), 2023 की धारा 173(1) के अंतर्गत "
                "बिना क्षेत्रीय अधिकार क्षेत्र की आपत्ति के तत्काल एक 'ज़ीरो एफआईआर' (Zero FIR) दर्ज करें, मुझे इसकी निःशुल्क प्रति प्रदान करें, "
                "तथा मामले की फाइल को जांच हेतु संबंधित क्षेत्राधिकार वाले पुलिस स्टेशन में स्थानांतरित करने की कृपा करें।"
            )
        elif req.document_type == "FIR Registration Request":
            action_req = (
                "अतः आपसे अनुरोध है कि उपरोक्त तथ्यों का संज्ञान लेते हुए भारतीय नागरिक सुरक्षा संहिता (BNSS), 2023 की धारा 173 के अंतर्गत "
                "नियमित प्राथमिकी (FIR) दर्ज कर निष्पक्ष जांच प्रारंभ करें और धारा 173(2) के तहत मुझे एफआईआर की निःशुल्क प्रमाणित प्रति प्रदान करें।"
            )
        else:
            action_req = (
                "अतः महोदय से निवेदन है कि कृपया उपरोक्त घटना की शीघ्र जांच कर आवश्यक विधिक एवं दंडात्मक कार्रवाई करने की कृपा करें, "
                "साक्ष्यों को सुरक्षित किया जाए और की गई कार्रवाई से मुझे अवगत कराया जाए।"
            )

        declaration = (
            f"मैं {c.full_name} एतद्द्वारा घोषित करता/करती हूँ कि उपरोक्त लिखित शिकायत में दिए गए सभी तथ्य "
            f"मेरी सर्वोत्तम जानकारी और विश्वास के अनुसार सत्य एवं सही हैं। यह आवेदन मात्र पुलिस जांच हेतु प्रस्तुत एक प्रारूप शिकायत है।"
        )
        sig_block = f"{c.full_name}\nमोबाइल: {c.mobile_number}"
        date_val = today_str
        place_val = f"{c.city}, {c.district}"

    else:
        recipient = (
            f"To,\n"
            f"The Station House Officer (SHO) / Officer-in-Charge,\n"
            f"{ps.station_name},\n"
            f"District {ps.district}, {ps.state}"
        )

        subj_map = {
            "Police Complaint": f"Subject: Formal Police Complaint regarding {inc.incident_category} at {inc.incident_location} on {inc.incident_date}.",
            "FIR Registration Request": f"Subject: Request for Mandatory Registration of First Information Report (FIR) under Section 173 BNSS regarding {inc.incident_category}.",
            "Zero FIR Request": f"Subject: Application for Registration of Zero FIR under Section 173(1) BNSS regarding {inc.incident_category} and Transfer to Jurisdictional Police Station.",
            "General Legal Complaint": f"Subject: Formal Legal Complaint and Representation seeking Inquiry and Statutory Action regarding {inc.incident_category}.",
        }
        subject = subj_map.get(req.document_type, subj_map["Police Complaint"])

        complainant_info = (
            f"Name: {c.full_name}\n"
            f"Mobile Number: {c.mobile_number}{email_part}\n"
            f"Residential Address: {c.residential_address}, {c.city}, District {c.district}, {c.state}"
        )

        background = (
            f"I, {c.full_name}, residing at {c.residential_address}, {c.city}, {c.district}, {c.state}, "
            f"submit this formal complaint to bring to your immediate attention an incident involving "
            f"{inc.incident_category} that occurred on {inc.incident_date} at approximately {inc.incident_time} "
            f"at {inc.incident_location}."
        )

        detailed_desc = (
            f"On {inc.incident_date} around {inc.incident_time} at {inc.incident_location}, the following incident transpired:\n"
            f"{inc.detailed_description.strip()}"
        )

        chronology = (
            f"1. Date & Time of Occurrence: {inc.incident_date} at approximately {inc.incident_time}.\n"
            f"2. Location of Incident: {inc.incident_location}.\n"
            f"3. Sequence of Events: {inc.detailed_description.strip()}\n"
            f"4. Present Filing: The complainant is promptly submitting this written complaint for formal inquiry and statutory action."
        )

        if sus and (sus.suspect_name or sus.suspect_description or sus.known_address):
            parts = []
            if sus.suspect_name:
                parts.append(f"Suspect Name: {sus.suspect_name}")
            if sus.suspect_description:
                parts.append(f"Physical / Identifying Description: {sus.suspect_description}")
            if sus.known_address:
                parts.append(f"Known Address / Details: {sus.known_address}")
            suspect_info = "\n".join(parts)
        else:
            suspect_info = "The identity and address of the suspect(s) are presently unknown to the complainant."

        if wit and (wit.witness_name or wit.contact_info or wit.witness_description):
            wparts = []
            if wit.witness_name:
                wparts.append(f"Witness Name: {wit.witness_name}")
            if wit.contact_info:
                wparts.append(f"Contact Information: {wit.contact_info}")
            if wit.witness_description:
                wparts.append(f"Account / Description: {wit.witness_description}")
            witness_info = "\n".join(wparts)
        else:
            witness_info = "No witness particulars have been furnished at the time of this filing."

        ev_parts = []
        if ev and ev.evidence_description:
            ev_parts.append(f"Evidence Description: {ev.evidence_description}")
        if ev and ev.files:
            ev_parts.append(
                "Supporting Files Attached (" + str(len(ev.files)) + "): "
                + ", ".join(f"{f.filename} [{f.category}]" for f in ev.files)
            )
        evidence_info = "\n".join(ev_parts) if ev_parts else "No supporting evidence files attached at this stage; further evidence may be produced during inquiry."

        if req.document_type == "Zero FIR Request":
            action_req = (
                "In view of the foregoing facts, I respectfully request your good office to kindly register a Zero FIR "
                "forthwith under Section 173(1) of the Bharatiya Nagarik Suraksha Sanhita (BNSS), 2023, without refusing "
                "on grounds of territorial jurisdiction, provide a free certified copy of the same under Section 173(2) BNSS, "
                "and forward the docket to the competent jurisdictional police station for thorough investigation."
            )
        elif req.document_type == "FIR Registration Request":
            action_req = (
                "In view of the facts stated above, I respectfully request your good office to register a First Information Report (FIR) "
                "under Section 173 of the Bharatiya Nagarik Suraksha Sanhita (BNSS), 2023, initiate an impartial investigation, "
                "preserve relevant CCTV/electronic evidence, take necessary legal action against the persons responsible, "
                "and furnish a free copy of the registered FIR under Section 173(2) BNSS."
            )
        elif req.document_type == "General Legal Complaint":
            action_req = (
                "I therefore respectfully request that this formal representation be taken on record, an appropriate inquiry "
                "be conducted into the facts stated herein, necessary preventive and statutory measures be initiated under law, "
                "and an acknowledgment of receipt be issued."
            )
        else:
            action_req = (
                "I therefore respectfully request your good office to kindly take cognizance of this complaint, conduct a prompt inquiry, "
                "preserve available evidence, initiate appropriate legal action in accordance with law, and issue an official acknowledgment."
            )

        declaration = (
            f"I, {c.full_name}, do hereby declare that the facts stated above are true and correct to the best of my "
            f"knowledge, information, and belief. This document is submitted as a formal citizen complaint application "
            f"and does not constitute an officially registered FIR until recorded by the competent police authority."
        )
        sig_block = f"{c.full_name}\nMobile: {c.mobile_number}"
        date_val = today_str
        place_val = f"{c.city}, {c.district}"

    return StructuredComplaintSections(
        recipient_police_station=recipient,
        subject=subject,
        complainant_information=complainant_info,
        incident_background=background,
        detailed_incident_description=detailed_desc,
        chronological_sequence=chronology,
        suspect_information=suspect_info,
        witness_information=witness_info,
        evidence_information=evidence_info,
        potentially_relevant_legal_provisions=verified_provisions,
        request_for_police_action=action_req,
        declaration=declaration,
        date=date_val,
        place=place_val,
        signature=sig_block,
    )


# ── AI-Powered Complaint Generation ──────────────────────────────────────────

async def _run_legal_llm(prompt: str, system_prompt: str, max_tokens: int = 1400) -> Optional[str]:
    """Reuse existing legal LLM tiering: HF Qwen first, then cloud legal engine."""
    out = await _call_hf_qwen_model(prompt, system_prompt=system_prompt, max_new_tokens=max_tokens)
    if not out:
        out = await _call_cloud_legal_engine(prompt, system_prompt=system_prompt, max_output_tokens=max_tokens)
    return out


async def generate_structured_complaint(
    request: ComplaintGenerateRequest,
) -> ComplaintGenerateResponse:
    """
    Generate a structured formal Indian police complaint or FIR request application
    reusing Sentinel AI's legal LLM integration, with strict factual preservation
    and statutory anti-hallucination verification.
    """
    verified_provisions = _build_verified_provisions_for_request(request)
    baseline = _build_deterministic_sections(request, verified_provisions)
    lang_label = "Hindi (Devanagari script, formal legal Hindi)" if request.language.upper() == "HI" else "English (formal Indian legal English)"

    allowed_sec_text = "\n".join(f"- {p.section}: {p.reason}" for p in verified_provisions)
    ev_files_text = (
        ", ".join(f"{f.filename} ({f.category}, {f.size_bytes} bytes)" for f in request.evidence.files)
        if request.evidence and request.evidence.files
        else "None attached"
    )

    system_prompt = (
        f"You are an expert Indian Legal Drafting Assistant ({HF_MODEL_NAME}). "
        "Your task is to convert a citizen's incident description into a formal, structured Indian police complaint "
        "or FIR registration application in JSON format.\n\n"
        "CRITICAL LEGAL & FACTUAL RULES:\n"
        "1. NEVER invent facts, dates, times, suspects, witnesses, or evidence not explicitly given.\n"
        "2. Preserve ALL important factual information supplied by the user without altering its meaning.\n"
        "3. Correct grammar and spelling, convert informal wording into clear, respectful, formal Indian legal prose.\n"
        "4. Arrange events clearly in chronological order.\n"
        "5. NEVER invent legal sections. You may ONLY reference statutory sections from the VERIFIED REFERENCE LIST below, "
        "or omit uncertain sections.\n"
        "6. Clearly frame any legal provisions as preliminary suggestions requiring verification.\n"
        "7. NEVER claim the generated document is an officially registered FIR.\n"
        "8. Output ONLY valid JSON matching the exact keys requested."
    )

    user_prompt = f"""Generate a structured {request.document_type} in {lang_label}.

PROVIDED FACTS (DO NOT FABRICATE BEYOND THESE):
- Document Type: {request.document_type}
- Complainant: {request.complainant.full_name}, Mobile: {request.complainant.mobile_number}, Email: {request.complainant.email or 'Not provided'}, Address: {request.complainant.residential_address}, {request.complainant.city}, {request.complainant.district}, {request.complainant.state}
- Police Station: {request.police_station.station_name}, District: {request.police_station.district}, State: {request.police_station.state}
- Incident Date: {request.incident.incident_date}
- Incident Time: {request.incident.incident_time}
- Incident Location: {request.incident.incident_location}
- Incident Category: {request.incident.incident_category}
- Sentinel AI Classification Context: {request.predicted_crime or 'N/A'} (Confidence: {f'{request.prediction_confidence*100:.1f}%' if request.prediction_confidence else 'N/A'})
- User Incident Statement: {request.incident.detailed_description}
- Suspect Name: {request.suspect.suspect_name if request.suspect else 'Not provided'}
- Suspect Description: {request.suspect.suspect_description if request.suspect else 'Not provided'}
- Suspect Address: {request.suspect.known_address if request.suspect else 'Not provided'}
- Witness Name: {request.witness.witness_name if request.witness else 'Not provided'}
- Witness Contact: {request.witness.contact_info if request.witness else 'Not provided'}
- Witness Description: {request.witness.witness_description if request.witness else 'Not provided'}
- Evidence Description: {request.evidence.evidence_description if request.evidence else 'Not provided'}
- Uploaded Evidence Files: {ev_files_text}

VERIFIED LEGAL PROVISIONS LIST (only use from these if applicable):
{allowed_sec_text}

Return ONLY valid JSON with these exact keys:
{{
  "recipient_police_station": "...",
  "subject": "...",
  "complainant_information": "...",
  "incident_background": "...",
  "detailed_incident_description": "...",
  "chronological_sequence": "numbered chronological steps string",
  "suspect_information": "...",
  "witness_information": "...",
  "evidence_information": "...",
  "potentially_relevant_legal_provisions": [
    {{"section": "...", "reason": "..."}}
  ],
  "request_for_police_action": "...",
  "declaration": "..."
}}"""

    raw_output = await _run_legal_llm(user_prompt, system_prompt, max_tokens=1500)
    final_sections = baseline

    if raw_output:
        try:
            parsed = json.loads(_clean_json_str(raw_output))
            if isinstance(parsed, dict):
                def _pick(key: str, default_val: str) -> str:
                    val = parsed.get(key)
                    if isinstance(val, list):
                        val = "\n".join(str(x) for x in val)
                    s = str(val).strip() if val else ""
                    return s if len(s) >= 5 else default_val

                verified_ai_prov = _verify_ai_provisions(
                    parsed.get("potentially_relevant_legal_provisions", []),
                    verified_provisions,
                )
                final_sections = StructuredComplaintSections(
                    recipient_police_station=_pick("recipient_police_station", baseline.recipient_police_station),
                    subject=_pick("subject", baseline.subject),
                    complainant_information=_pick("complainant_information", baseline.complainant_information),
                    incident_background=_pick("incident_background", baseline.incident_background),
                    detailed_incident_description=_pick("detailed_incident_description", baseline.detailed_incident_description),
                    chronological_sequence=_pick("chronological_sequence", baseline.chronological_sequence),
                    suspect_information=_pick("suspect_information", baseline.suspect_information),
                    witness_information=_pick("witness_information", baseline.witness_information),
                    evidence_information=_pick("evidence_information", baseline.evidence_information),
                    potentially_relevant_legal_provisions=verified_ai_prov,
                    request_for_police_action=_pick("request_for_police_action", baseline.request_for_police_action),
                    declaration=_pick("declaration", baseline.declaration),
                    date=baseline.date,
                    place=baseline.place,
                    signature=baseline.signature,
                )
        except Exception:
            final_sections = baseline

    notice = LEGAL_ACCURACY_NOTICE_HI if request.language.upper() == "HI" else LEGAL_ACCURACY_NOTICE
    return ComplaintGenerateResponse(
        document_type=request.document_type,
        language=request.language.upper(),
        sections=final_sections,
        legal_accuracy_notice=notice,
        model_used=HF_MODEL_NAME,
    )


async def refine_complaint_section(
    request: ComplaintRefineRequest,
) -> ComplaintRefineResponse:
    """
    Regenerate or refine either a specific complaint section or the complete complaint.
    """
    if request.section_key == "all" and request.original_request is not None:
        regen = await generate_structured_complaint(request.original_request)
        return ComplaintRefineResponse(
            section_key="all",
            updated_sections=regen.sections,
            model_used=HF_MODEL_NAME,
        )

    valid_editable_keys = {
        "recipient_police_station",
        "subject",
        "complainant_information",
        "incident_background",
        "detailed_incident_description",
        "chronological_sequence",
        "suspect_information",
        "witness_information",
        "evidence_information",
        "request_for_police_action",
        "declaration",
    }

    if request.section_key not in valid_editable_keys:
        raise ValueError(f"Unsupported or non-editable section key: '{request.section_key}'")

    current_val = getattr(request.current_sections, request.section_key, "")
    lang_label = "Hindi (Devanagari)" if request.language.upper() == "HI" else "English"

    system_prompt = (
        f"You are an Indian Legal Drafting Editor ({HF_MODEL_NAME}). "
        "Improve the wording, grammar, clarity, and formal Indian legal tone of ONLY the requested complaint section. "
        "CRITICAL RULES: Do NOT invent any new facts, names, dates, witnesses, evidence, or unverified legal sections. "
        "Preserve all factual details faithfully. Do NOT claim the document is an officially registered FIR. "
        'Return ONLY valid JSON: {"updated_text": "..."}'
    )

    user_prompt = (
        f"Document Type: {request.document_type}\n"
        f"Language: {lang_label}\n"
        f"Section Name: {request.section_key}\n"
        f"Subject Context: {request.current_sections.subject}\n"
        f"Current Section Text:\n{current_val}\n\n"
        f"Refinement Instruction: {request.instruction or 'Polish formal legal phrasing, grammar, and clarity while preserving exact facts.'}\n\n"
        f'Respond ONLY with JSON: {{"updated_text": "..."}}'
    )

    raw_output = await _run_legal_llm(user_prompt, system_prompt, max_tokens=700)
    updated_sections = request.current_sections.model_copy(deep=True)

    if raw_output:
        try:
            parsed = json.loads(_clean_json_str(raw_output))
            new_text = str(parsed.get("updated_text", "")).strip()
            if len(new_text) >= 5:
                setattr(updated_sections, request.section_key, new_text)
        except Exception:
            pass

    return ComplaintRefineResponse(
        section_key=request.section_key,
        updated_sections=updated_sections,
        model_used=HF_MODEL_NAME,
    )


# ── ReportLab Unicode PDF Generation (English + Hindi) ───────────────────────

_REGISTERED_FONT_PAIR: Optional[Tuple[str, str]] = None


def _ensure_unicode_fonts() -> Tuple[str, str]:
    """
    Register Unicode TrueType fonts supporting both English and Hindi (Devanagari).
    Falls back cleanly if system fonts differ.
    """
    global _REGISTERED_FONT_PAIR
    if _REGISTERED_FONT_PAIR is not None:
        return _REGISTERED_FONT_PAIR

    candidates = [
        (r"C:\Windows\Fonts\Nirmala.ttc", 0, 1, "NirmalaUI", "NirmalaUIBold"),
        ("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf", None, None, "NotoDeva", "NotoDeva"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", None, None, "DejaVu", "DejaVu"),
    ]

    for path, idx_reg, idx_bold, name_reg, name_bold in candidates:
        if os.path.exists(path):
            try:
                if idx_reg is not None:
                    pdfmetrics.registerFont(TTFont(name_reg, path, subfontIndex=idx_reg))
                    pdfmetrics.registerFont(TTFont(name_bold, path, subfontIndex=idx_bold))
                else:
                    pdfmetrics.registerFont(TTFont(name_reg, path))
                    name_bold = name_reg
                _REGISTERED_FONT_PAIR = (name_reg, name_bold)
                return _REGISTERED_FONT_PAIR
            except Exception:
                continue

    _REGISTERED_FONT_PAIR = ("Helvetica", "Helvetica-Bold")
    return _REGISTERED_FONT_PAIR


class _NumberedCanvas(canvas.Canvas):
    """Canvas subclass that renders page numbers ('Page X of Y') and draft header on every A4 page."""

    def __init__(self, *args, font_regular: str = "Helvetica", **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []
        self._font_regular = font_regular

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(num_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, page_count: int):
        page_w, page_h = A4
        self.saveState()
        self.setFont(self._font_regular, 8)
        self.setFillColor(colors.HexColor("#64748b"))
        # Top subtle draft banner
        self.drawString(
            20 * mm,
            page_h - 12 * mm,
            "SENTINEL AI — CITIZEN COMPLAINT DRAFT (NOT AN OFFICIALLY REGISTERED FIR)",
        )
        # Bottom divider and page number
        self.setStrokeColor(colors.HexColor("#cbd5e1"))
        self.setLineWidth(0.5)
        self.line(20 * mm, 15 * mm, page_w - 20 * mm, 15 * mm)
        self.drawString(
            20 * mm,
            10 * mm,
            f"Generated on {datetime.now().strftime('%d-%m-%Y %H:%M')} | Verify all facts before submission",
        )
        self.drawRightString(
            page_w - 20 * mm,
            10 * mm,
            f"Page {self._pageNumber} of {page_count}",
        )
        self.restoreState()


def _safe_para_html(text: str) -> str:
    """Escape XML special chars and convert newlines to <br/> for ReportLab Paragraph."""
    escaped = xml_escape(text or "")
    return escaped.replace("\n", "<br/>")


def build_complaint_pdf(request: ComplaintPdfRequest) -> bytes:
    """
    Generate an A4-formatted, multi-page Unicode PDF supporting both English and Hindi.
    Includes headings, typography, page numbering, signature block, and Evidence Attachment Index.
    """
    font_reg, font_bold = _ensure_unicode_fonts()
    buf = io.BytesIO()

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=22 * mm,
        bottomMargin=22 * mm,
        title=f"Sentinel AI - {request.document_type}",
        author="Sentinel AI Legal Assistance System",
    )

    is_hi = request.language.upper() == "HI"
    sec = request.sections

    # Styles
    s_title = ParagraphStyle(
        "DocTitle",
        fontName=font_bold,
        fontSize=15,
        leading=20,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#0b2545"),
        spaceAfter=4,
    )
    s_subtitle = ParagraphStyle(
        "DocSubtitle",
        fontName=font_reg,
        fontSize=9.5,
        leading=13,
        alignment=TA_CENTER,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    s_heading = ParagraphStyle(
        "SecHeading",
        fontName=font_bold,
        fontSize=11,
        leading=15,
        textColor=colors.HexColor("#0b2545"),
        spaceBefore=10,
        spaceAfter=4,
    )
    s_body = ParagraphStyle(
        "SecBody",
        fontName=font_reg,
        fontSize=10.5,
        leading=15.5,
        alignment=TA_JUSTIFY,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=6,
    )
    s_left = ParagraphStyle(
        "SecLeft",
        fontName=font_reg,
        fontSize=10.5,
        leading=15,
        alignment=TA_LEFT,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=6,
    )
    s_subject = ParagraphStyle(
        "SubjectBox",
        fontName=font_bold,
        fontSize=10.5,
        leading=15,
        alignment=TA_LEFT,
        textColor=colors.HexColor("#0b2545"),
    )
    s_note = ParagraphStyle(
        "NoteText",
        fontName=font_reg,
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#7c2d12"),
    )
    s_table_hdr = ParagraphStyle(
        "TblHdr",
        fontName=font_bold,
        fontSize=9,
        leading=12,
        textColor=colors.white,
    )
    s_table_cell = ParagraphStyle(
        "TblCell",
        fontName=font_reg,
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#0f172a"),
    )

    title_map_hi = {
        "Police Complaint": "पुलिस शिकायत आवेदन (POLICE COMPLAINT)",
        "FIR Registration Request": "प्राथमिकी (FIR) पंजीकरण अनुरोध आवेदन",
        "Zero FIR Request": "ज़ीरो एफआईआर (ZERO FIR) पंजीकरण आवेदन",
        "General Legal Complaint": "औपचारिक विधिक शिकायत अभ्यावेदन",
    }

    doc_heading = title_map_hi.get(request.document_type, request.document_type.upper()) if is_hi else request.document_type.upper()

    story = []

    # ── Top Title Banner ──────────────────────────────────────────────────
    story.append(Paragraph(_safe_para_html(doc_heading), s_title))
    subtitle_txt = (
        "भारतीय नागरिक सुरक्षा संहिता (BNSS), 2023 के अंतर्गत प्रस्तुत करने हेतु प्रारूप आवेदन"
        if is_hi
        else "Draft Legal Application Prepared for Submission under Modern Indian Criminal Procedure (BNSS, 2023)"
    )
    story.append(Paragraph(_safe_para_html(subtitle_txt), s_subtitle))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#0b2545"), spaceAfter=10))

    # ── Date & Place Right-Aligned Row ────────────────────────────────────
    date_label = "दिनांक" if is_hi else "Date"
    place_label = "स्थान" if is_hi else "Place"
    story.append(
        Paragraph(
            f"<b>{_safe_para_html(date_label)}:</b> {_safe_para_html(sec.date)} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>{_safe_para_html(place_label)}:</b> {_safe_para_html(sec.place)}",
            ParagraphStyle("DateLine", fontName=font_reg, fontSize=9.5, alignment=TA_RIGHT, textColor=colors.HexColor("#334155"), spaceAfter=8),
        )
    )

    # ── Recipient / Police Station ────────────────────────────────────────
    story.append(Paragraph(_safe_para_html(sec.recipient_police_station), s_left))
    story.append(Spacer(1, 6))

    # ── Highlighted Subject Box ───────────────────────────────────────────
    subj_tbl = Table([[Paragraph(_safe_para_html(sec.subject), s_subject)]], colWidths=[170 * mm])
    subj_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f1f5f9")),
            ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#0b2545")),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ])
    )
    story.append(subj_tbl)
    story.append(Spacer(1, 10))

    salutation = "महोदय / महोदया," if is_hi else "Respected Sir / Madam,"
    story.append(Paragraph(f"<b>{_safe_para_html(salutation)}</b>", s_left))

    # ── Structured Sections ───────────────────────────────────────────────
    section_blocks = [
        ("1. आवेदक / शिकायतकर्ता विवरण (Complainant Information)" if is_hi else "1. Complainant Information", sec.complainant_information),
        ("2. घटना की पृष्ठभूमि (Incident Background)" if is_hi else "2. Incident Background", sec.incident_background),
        ("3. घटना का विस्तृत विवरण (Detailed Incident Description)" if is_hi else "3. Detailed Incident Description", sec.detailed_incident_description),
        ("4. घटनाक्रम का समयबद्ध विवरण (Chronological Sequence of Events)" if is_hi else "4. Chronological Sequence of Events", sec.chronological_sequence),
        ("5. संदिग्ध / आरोपी विवरण (Suspect Information)" if is_hi else "5. Suspect Information", sec.suspect_information),
        ("6. गवाह विवरण (Witness Information)" if is_hi else "6. Witness Information", sec.witness_information),
        ("7. साक्ष्य एवं दस्तावेज़ विवरण (Evidence Information)" if is_hi else "7. Evidence Information", sec.evidence_information),
    ]

    for heading_txt, body_txt in section_blocks:
        story.append(KeepTogether([
            Paragraph(_safe_para_html(heading_txt), s_heading),
            Paragraph(_safe_para_html(body_txt), s_body),
        ]))

    # ── 8. Potentially Relevant Legal Provisions ──────────────────────────
    prov_heading = (
        "8. संभावित प्रासंगिक विधिक प्रावधान (सत्यापन के अधीन सुझाव)"
        if is_hi
        else "8. Potentially Relevant Legal Provisions (Preliminary Suggestions Subject to Verification)"
    )
    story.append(Paragraph(_safe_para_html(prov_heading), s_heading))
    if sec.potentially_relevant_legal_provisions:
        for idx, prov in enumerate(sec.potentially_relevant_legal_provisions, start=1):
            prov_text = f"<b>{idx}. {_safe_para_html(prov.section)}</b> — {_safe_para_html(prov.reason)}"
            story.append(Paragraph(prov_text, s_body))
    else:
        no_prov = "अंतिम विधिक धाराओं का निर्धारण जांच अधिकारी द्वारा किया जाएगा।" if is_hi else "Applicable statutory sections are subject to determination upon official police inquiry."
        story.append(Paragraph(_safe_para_html(no_prov), s_body))

    # ── 9. Request for Police Action ──────────────────────────────────────
    req_heading = "9. पुलिस कार्रवाई हेतु अनुरोध (Request for Police Action)" if is_hi else "9. Request for Police Action"
    story.append(KeepTogether([
        Paragraph(_safe_para_html(req_heading), s_heading),
        Paragraph(_safe_para_html(sec.request_for_police_action), s_body),
    ]))

    # ── 10. Declaration ───────────────────────────────────────────────────
    decl_heading = "10. सत्यापन एवं घोषणा (Declaration)" if is_hi else "10. Declaration"
    story.append(KeepTogether([
        Paragraph(_safe_para_html(decl_heading), s_heading),
        Paragraph(_safe_para_html(sec.declaration), s_body),
    ]))

    # ── Legal Disclaimer Box ──────────────────────────────────────────────
    notice_txt = LEGAL_ACCURACY_NOTICE_HI if is_hi else LEGAL_ACCURACY_NOTICE
    notice_tbl = Table([[Paragraph(_safe_para_html(notice_txt), s_note)]], colWidths=[170 * mm])
    notice_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fffbeb")),
            ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#f59e0b")),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(Spacer(1, 8))
    story.append(notice_tbl)
    story.append(Spacer(1, 16))

    # ── Date, Place & Signature Block ─────────────────────────────────────
    sig_label = "आवेदक के हस्ताक्षर / Signature of Complainant" if is_hi else "Signature of Complainant"
    sig_table = Table(
        [
            [
                Paragraph(f"<b>{_safe_para_html(date_label)}:</b> {_safe_para_html(sec.date)}<br/><b>{_safe_para_html(place_label)}:</b> {_safe_para_html(sec.place)}", s_left),
                Paragraph(f"_______________________________<br/><b>{_safe_para_html(sig_label)}</b><br/>{_safe_para_html(sec.signature)}", ParagraphStyle("SigR", fontName=font_reg, fontSize=10, leading=14, alignment=TA_RIGHT, textColor=colors.HexColor("#0f172a"))),
            ]
        ],
        colWidths=[85 * mm, 85 * mm],
    )
    sig_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM")]))
    story.append(KeepTogether([sig_table]))

    # ── Evidence Attachment Index (when files or description present) ──────
    if request.evidence_files or (request.evidence_description and request.evidence_description.strip()):
        story.append(Spacer(1, 16))
        story.append(HRFlowable(width="100%", thickness=0.8, color=colors.HexColor("#94a3b8"), spaceAfter=8))
        idx_title = "संलग्न साक्ष्य सूची (EVIDENCE ATTACHMENT INDEX)" if is_hi else "EVIDENCE ATTACHMENT INDEX"
        story.append(Paragraph(_safe_para_html(idx_title), s_heading))

        if request.evidence_description and request.evidence_description.strip():
            story.append(Paragraph(f"<b>Notes:</b> {_safe_para_html(request.evidence_description)}", s_body))

        if request.evidence_files:
            rows = [[
                Paragraph("<b>#</b>", s_table_hdr),
                Paragraph("<b>Filename</b>", s_table_hdr),
                Paragraph("<b>Category</b>", s_table_hdr),
                Paragraph("<b>Size</b>", s_table_hdr),
                Paragraph("<b>SHA-256 Digest (Prefix)</b>", s_table_hdr),
            ]]
            for i, f in enumerate(request.evidence_files, start=1):
                size_kb = f"{max(1, round(f.size_bytes / 1024))} KB"
                rows.append([
                    Paragraph(str(i), s_table_cell),
                    Paragraph(_safe_para_html(f.filename), s_table_cell),
                    Paragraph(_safe_para_html(f.category.upper()), s_table_cell),
                    Paragraph(size_kb, s_table_cell),
                    Paragraph(_safe_para_html((f.sha256 or "N/A")[:16] + ("..." if f.sha256 else "")), s_table_cell),
                ])

            ev_tbl = Table(rows, colWidths=[10 * mm, 64 * mm, 30 * mm, 22 * mm, 44 * mm], repeatRows=1)
            ev_tbl.setStyle(
                TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b2545")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ])
            )
            story.append(ev_tbl)

    doc.build(
        story,
        canvasmaker=lambda *args, **kwargs: _NumberedCanvas(*args, font_regular=font_reg, **kwargs),
    )
    return buf.getvalue()
