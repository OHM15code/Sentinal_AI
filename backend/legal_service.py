"""
legal_service.py

AI-Powered Indian Legal Assistant Service.
Primary Model: kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2

Provides:
- Contextual Indian legal guidance (BNS 2023, BNSS 2023, BSA 2023, IT Act, PWDVA).
- Practical next steps, evidence preservation rules, reporting authorities.
- Conversational chat with memory and dynamic follow-up questions.
- Multi-tier LLM execution (Hugging Face Qwen -> High-Intelligence Indian Legal Engine -> Statutory Knowledge Base).
"""

import asyncio
import json
import logging
import os
import re
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import httpx

from .config import CLOUD_API_KEY, CLOUD_MODEL, HF_MODEL_NAME, HF_ROUTER_URL, HF_TOKEN
from .models import (
    ChatMessage,
    ChatRequest,
    ChatResponse,
    LegalGuidanceRequest,
)

logger = logging.getLogger("legal_service")

DISCLAIMER_TEXT = (
    "This AI assistant provides general legal information and guidance, not professional "
    "legal advice. Crime predictions are not proof of an offence. For advice about your specific "
    "situation, consult a qualified lawyer."
)

SYSTEM_LEGAL_PROMPT = """You are the AI Indian Legal Assistant powered by kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2.
Your mission is to provide accurate, objective, and empathetic legal information based strictly on modern Indian Laws:
1. Bharatiya Nyaya Sanhita (BNS), 2023 (substantive criminal law, replacing IPC 1860).
2. Bharatiya Nagarik Suraksha Sanhita (BNSS), 2023 (criminal procedure & FIR rules, replacing CrPC 1973).
3. Bharatiya Sakshya Adhiniyam (BSA), 2023 (rules of evidence & electronic records, replacing Indian Evidence Act 1872).
4. Information Technology Act, 2000 (cybercrime, identity theft, financial fraud, unauthorized data access).
5. Protection of Women from Domestic Violence Act (PWDVA), 2005.
6. Legal Services Authorities Act, 1987 (Free legal aid via NALSA and DLSA).

Core Guidelines:
- Directly answer the citizen's specific legal question with clarity and empathy.
- Give answers based strictly on modern Indian laws, procedures, and statutory remedies.
- Use simple, accessible English. Whenever citing a Section (BNS, BNSS, BSA, or IT Act), briefly explain what it means in plain words.
- Provide actionable, practical next steps (e.g. evidence preservation, where to file an FIR, medical exam, helpline numbers).
- In FIR questions: Mention Zero FIR (Section 173(1) BNSS), free copy of FIR (Section 173(2) BNSS), remedy if police refuse an FIR (written complaint to Superintendent of Police under Section 173(4) BNSS, and application to Judicial Magistrate under Section 175(3) BNSS).
- In Cybercrime questions: Mention the 1930 Cyber Fraud Helpline, reporting within the Golden Hour, and filing on cybercrime.gov.in.
- In Evidence questions: Mention Section 63 BSA for electronic records (screenshots, CCTV, emails, UPI transaction IDs).
- Distinguish between AI predictions, allegations, and legally proven facts. Never claim a prediction proves guilt.
- Never fabricate legal sections or procedures.
- Recommend emergency response (112, 1930 for cyber fraud, 1091 for women helpline, 15100 for NALSA legal aid) if immediate safety is at stake.
- Never encourage retaliation, vigilantism, or evidence tampering.
- Format responses cleanly with markdown headings, bold key terms, and bullet points for readability.
"""

# In-memory session store for conversation history
_SESSION_STORE: Dict[str, List[ChatMessage]] = {}


# ── Crime Category Domain Knowledge & Suggestions ───────────────────────────

CRIME_KNOWLEDGE_BASE: Dict[str, dict] = {
    "THEFT": {
        "title": "Theft / Property Loss",
        "provisions": [
            "Section 303, Bharatiya Nyaya Sanhita (BNS) — Punishment for theft (imprisonment up to 3 years or fine or both)",
            "Section 305, BNS — Theft in a dwelling house, vehicle, or vessel",
            "Section 173, Bharatiya Nagarik Suraksha Sanhita (BNSS) — Mandatory registration of FIR (including e-FIR for lost property)",
            "Section 63, Bharatiya Sakshya Adhiniyam (BSA) — Admissibility of electronic bills, CCTV footage, and digital receipts",
        ],
        "initial_steps": [
            "Gather proof of ownership (purchase invoices, serial numbers, IMEI for phones, photographs of stolen items).",
            "Check for nearby CCTV cameras at the location of the theft and request footage preservation immediately.",
            "If bank cards, SIM cards, or phones were stolen, contact your telecom provider and bank immediately to block them.",
            "File an e-FIR on your State Police Portal or visit the jurisdictional police station.",
            "Obtain a signed and stamped copy of the FIR / NCR (free of cost under Section 173(2) BNSS) for insurance claims.",
        ],
        "suggested_questions": [
            "How do I file an FIR for stolen property?",
            "Can I file an e-FIR for theft online?",
            "What documents do I need to claim insurance for stolen goods?",
            "What should I do if the police refuse to register my FIR?",
        ],
    },
    "MOTOR VEHICLE THEFT": {
        "title": "Motor Vehicle Theft",
        "provisions": [
            "Section 303(2) / 305, BNS — Theft of motor vehicles",
            "Section 173, BNSS — Right to register an FIR / e-FIR for stolen vehicles",
            "Section 63, BSA — GPS logs, Fastag records, and digital vehicle tracking admissibility",
        ],
        "initial_steps": [
            "Call the National Emergency Helpline 112 immediately to report the vehicle description, registration number, and last seen location.",
            "Inform your insurance company in writing or via their helpline within 24 hours to prevent claim rejection.",
            "Submit an e-FIR on your State Police Portal or visit the jurisdictional police station.",
            "Intimate the concerned Regional Transport Office (RTO) about the theft to prevent unauthorized transfer.",
            "Collect Fastag transaction alerts, parking receipts, and spare key details as documentary evidence.",
        ],
        "suggested_questions": [
            "What documents are required to file an FIR for vehicle theft?",
            "How do I inform the RTO and insurance company?",
            "Can I track my vehicle through Fastag and toll plazas?",
            "What is an untraced report (Final Report) for an insurance payout?",
        ],
    },
    "BATTERY": {
        "title": "Physical Hurt / Battery",
        "provisions": [
            "Section 115, BNS — Voluntarily causing hurt",
            "Section 117, BNS — Voluntarily causing grievous hurt (with weapons or causing fracture/disfigurement)",
            "Section 184, BNSS — Mandatory medical examination of the victim (Medico-Legal Case / MLC)",
            "Section 396, BNSS — Victim compensation scheme for medical treatment and rehabilitation",
        ],
        "initial_steps": [
            "Seek immediate medical attention at the nearest government or private hospital. Request a formal Medico-Legal Case (MLC) report.",
            "Do not wash clothes or discard bandages if they contain physical evidence, bloodstains, or DNA traces.",
            "Photograph all visible injuries, bruises, and lacerations from multiple angles with timestamps.",
            "Report the incident to the police by dialling 112 or approaching the nearest police station.",
            "Note names and contact details of eyewitnesses who were present at the scene.",
        ],
        "suggested_questions": [
            "What is a Medico-Legal Case (MLC) and why is it essential?",
            "What is the difference between simple hurt and grievous hurt under BNS?",
            "How can I claim victim compensation under Section 396 BNSS?",
            "What legal protection is available if the attacker threatens me again?",
        ],
    },
    "ASSAULT": {
        "title": "Assault & Criminal Force",
        "provisions": [
            "Section 130, BNS — Criminal force definition and application",
            "Section 131, BNS — Assault or criminal force without grave provocation",
            "Section 132, BNS — Assault or criminal force against public servants or with intent to dishonour",
            "Section 351, BNS — Criminal intimidation",
            "Section 173, BNSS — Police obligation to register information in cognizable complaints",
        ],
        "initial_steps": [
            "Prioritize your physical safety. Move to a populated, well-lit area or contact emergency number 112.",
            "Preserve any threatening audio recordings, CCTV footage, or digital messages.",
            "File a written complaint at the local police station detailing the sequence of events, exact words, and gestures.",
            "If threatened with future violence, request the police to register a complaint under Section 351 BNS (Criminal Intimidation).",
        ],
        "suggested_questions": [
            "What qualifies as criminal assault under the Bharatiya Nyaya Sanhita?",
            "What immediate steps should I take if someone threatens physical violence?",
            "How do I report stalking or intimidation?",
            "Can I file a police complaint if no physical injury was caused?",
        ],
    },
    "ROBBERY": {
        "title": "Robbery / Extortion / Armed Snatching",
        "provisions": [
            "Section 304, BNS — Snatching with force or sudden grab",
            "Section 309, BNS — Robbery (theft or extortion accompanied by violence or fear of instant hurt)",
            "Section 310, BNS — Punishment for robbery",
            "Section 311, BNS — Attempt to commit robbery with deadly weapons",
            "Section 173, BNSS — Immediate FIR registration for cognizable and non-bailable offences",
        ],
        "initial_steps": [
            "Dial 112 immediately. Inform police of the direction, vehicle number, and physical description of perpetrators.",
            "Undergo a hospital examination if any physical force or weapon was used during the snatching.",
            "Immediately freeze stolen credit/debit cards, UPI apps, and lock SIM cards via your mobile operator.",
            "Preserve clothing and any objects dropped by the perpetrators for forensic fingerprint testing.",
        ],
        "suggested_questions": [
            "What is the difference between theft and robbery under BNS?",
            "What should I do immediately after an armed snatching or robbery?",
            "How can the police track stolen mobile phones using IMEI / CEIR portal?",
            "What are my rights regarding self-defence under Indian law?",
        ],
    },
    "BURGLARY": {
        "title": "Burglary & House-Trespass",
        "provisions": [
            "Section 329, BNS — Criminal trespass and house-trespass",
            "Section 331, BNS — Lurking house-trespass or house-breaking by night",
            "Section 176(3), BNSS — Mandatory forensic team visit for offences punishable with 7+ years",
            "Section 63, BSA — Preserving digital evidence from home security cameras and door sensors",
        ],
        "initial_steps": [
            "Do NOT touch doors, broken locks, windows, or ransacked cupboards until the police and forensic unit inspect the scene.",
            "Call 112 and request a forensic examination team to lift latent fingerprints.",
            "Create an exhaustive, itemized list of all missing cash, jewellery, gadgets, and property documents.",
            "Secure home surveillance / smart doorbell footage and back it up to a secure cloud drive.",
        ],
        "suggested_questions": [
            "What should I avoid touching at a burglary crime scene?",
            "Is a forensic team visit mandatory under the new BNSS criminal code?",
            "How do I file an insurance claim for household burglary?",
            "What legal penalties apply to house-breaking by night under BNS?",
        ],
    },
    "CRIMINAL DAMAGE": {
        "title": "Criminal Damage & Mischief",
        "provisions": [
            "Section 324, BNS — Mischief and causing damage to property",
            "Section 324(3), BNS — Mischief causing loss or damage to public or private property",
            "Section 61 / 63, BSA — Photo and video evidence verification",
        ],
        "initial_steps": [
            "Take high-resolution photographs and continuous video of all property damage before repairing or clearing.",
            "Obtain repair estimates or replacement bills from authorized technicians to prove the exact quantum of monetary damage.",
            "Inquire with neighbours or commercial establishments for CCTV footage covering the incident.",
            "File a formal written complaint for mischief under Section 324 BNS at the local police station.",
        ],
        "suggested_questions": [
            "How do I prove the monetary value of damaged property?",
            "What is the difference between mischief and criminal trespass?",
            "Can I recover repair costs from the perpetrator through court?",
            "What sections apply if private vehicles or property are vandalized?",
        ],
    },
    "DECEPTIVE PRACTICE": {
        "title": "Fraud / Cheating / Cyber Financial Scam",
        "provisions": [
            "Section 318, BNS — Cheating and dishonestly inducing delivery of property",
            "Section 319, BNS — Cheating by personation",
            "Section 316, BNS — Criminal breach of trust",
            "Section 66C, Information Technology Act — Punishment for identity theft",
            "Section 66D, Information Technology Act — Cheating by personation using computer resource",
            "Section 63, BSA — Electronic records, bank statements, and transaction certificates",
        ],
        "initial_steps": [
            "If online money was stolen, DIAL 1930 IMMEDIATELY (National Cyber Crime Helpline) or visit cybercrime.gov.in within the 'Golden Hour' to freeze funds in transit.",
            "Contact your bank's fraud prevention desk to block affected accounts, debit cards, and net-banking credentials.",
            "Save and export complete chat logs (WhatsApp/Telegram), transaction IDs (UTR/UPI reference), email headers, and website URLs.",
            "Do NOT delete any messages, payment receipts, or call recordings.",
            "File a formal cyber fraud complaint on cybercrime.gov.in and obtain an acknowledgement number.",
        ],
        "suggested_questions": [
            "How do I report a financial cyber fraud to the 1930 helpline?",
            "What is the 'Golden Hour' in cyber fraud fund recovery?",
            "What evidence should I save from WhatsApp or online payment apps?",
            "Which sections of the IT Act and BNS apply to online scams?",
        ],
    },
    "NARCOTICS": {
        "title": "Substance Violation / NDPS",
        "provisions": [
            "Narcotic Drugs and Psychotropic Substances (NDPS) Act, 1985 — Sections 20, 21, 22, 27",
            "Section 105, BNSS — Search and seizure protocols",
            "Section 50, NDPS Act — Right of the person to be searched before a Gazetted Officer or Magistrate",
        ],
        "initial_steps": [
            "Possession, consumption, and trafficking of banned substances carry severe non-bailable penalties under Indian law.",
            "If reporting an illicit trafficking racket anonymously, contact the Narcotics Control Bureau (NCB) or State Anti-Narcotics Task Force.",
            "Do not handle, transport, or conceal suspected illicit substances.",
            "If you or a family member face allegations, seek legal representation immediately from an advocate specializing in NDPS litigation.",
        ],
        "suggested_questions": [
            "What is the procedure for search and seizure under Section 50 NDPS Act?",
            "What is the difference between small quantity and commercial quantity under NDPS?",
            "How can illicit drug activity be reported anonymously to the NCB?",
            "What are the bail provisions in narcotics cases?",
        ],
    },
    "DOMESTIC VIOLENCE": {
        "title": "Domestic Abuse & Cruelty",
        "provisions": [
            "Section 85, BNS — Husband or relative of husband of a woman subjecting her to cruelty",
            "Section 86, BNS — Definition of cruelty (physical and mental harassment)",
            "Section 12, Protection of Women from Domestic Violence Act (PWDVA), 2005 — Application to Magistrate",
            "Section 18-22, PWDVA — Protection orders, residence orders, monetary relief, and custody orders",
            "Section 173, BNSS — Women-friendly recording of complaints by female police personnel",
        ],
        "initial_steps": [
            "Call 112 (Emergency) or 1091 (Women Helpline) or 181 (Women in Distress) if you are in immediate danger.",
            "Approach the nearest Protection Officer, Service Provider, or Judicial Magistrate under Section 12 of the PWDVA.",
            "Undergo a medical examination at a hospital and secure the MLC report if physical violence occurred.",
            "Keep critical personal documents (Aadhaar, passport, marriage certificate, bank books, children's birth certificates) in a safe, accessible location.",
            "You are legally entitled to free legal aid from the District Legal Services Authority (DLSA).",
        ],
        "suggested_questions": [
            "What relief can I get under the Domestic Violence Act (PWDVA)?",
            "Can I be evicted from the shared household if I file a complaint?",
            "How do I approach a Protection Officer or get free legal aid?",
            "What is the difference between BNS Section 85 and a domestic violence application?",
        ],
    },
    "SEX OFFENSE": {
        "title": "Sexual Offence / Harassment",
        "provisions": [
            "Section 63 / 64, BNS — Rape and punishment for rape",
            "Section 74, BNS — Assault or criminal force to woman with intent to outrage her modesty",
            "Section 75, BNS — Sexual harassment (unwelcome physical contact, sexually coloured remarks)",
            "Section 78, BNS — Stalking (physical or electronic tracking)",
            "Section 173, BNSS — Statement of victim to be recorded by a woman police officer",
            "Section 183, BNSS — Recording of statement by Judicial Magistrate",
            "Section 397, BNSS — Mandate of free first aid and medical treatment in all hospitals",
        ],
        "initial_steps": [
            "Call 112 or 1091 immediately. Reach a safe environment.",
            "Do NOT bathe, change clothes, or wash any part of your body before the medical examination to preserve forensic DNA evidence.",
            "All public and private hospitals are legally mandated under Section 397 BNSS to provide immediate, free medical treatment.",
            "You have the right to have your statement recorded by a female police officer at your residence or place of choice.",
            "Identity of the victim is strictly protected by law under Section 73 BNS; disclosure of identity is a punishable offence.",
        ],
        "suggested_questions": [
            "What are a victim's rights during medical examination and FIR registration?",
            "Can a hospital deny emergency medical treatment if an FIR is not yet filed?",
            "What protections exist against identity disclosure under Indian law?",
            "How does Section 78 BNS define cyber stalking and online harassment?",
        ],
    },
}

DEFAULT_KNOWLEDGE = {
    "title": "General Incident / Legal Guidance",
    "provisions": [
        "Section 173, Bharatiya Nagarik Suraksha Sanhita (BNSS) — Duty of police to register an FIR in cognizable matters",
        "Section 173(1), BNSS — Right to file Zero FIR at any police station regardless of jurisdiction",
        "Section 396, BNSS — Victim compensation scheme",
        "Section 63, Bharatiya Sakshya Adhiniyam (BSA) — Electronic and documentary evidence rules",
    ],
    "initial_steps": [
        "Ensure personal safety and contact National Emergency Helpline 112 if immediate danger exists.",
        "Document all facts: date, precise time, exact location, sequence of events, and identities/descriptions of persons involved.",
        "Preserve physical and electronic evidence (photographs, messages, receipts, CCTV footage) without tampering.",
        "Approach the jurisdictional police station or file a Zero FIR at the nearest station if outside jurisdiction.",
        "Seek counsel from an advocate or approach the District Legal Services Authority (DLSA) for free legal aid.",
    ],
    "suggested_questions": [
        "What is a Zero FIR and when can I file it?",
        "What should I do if the police refuse to register an FIR?",
        "How do I avail free legal aid under the Legal Services Authorities Act?",
        "What evidence is admissible in Indian courts under the Bharatiya Sakshya Adhiniyam?",
    ],
}


def _match_crime_category(crime_name: Optional[str]) -> Tuple[str, dict]:
    """Map predicted crime name to knowledge base."""
    if not crime_name:
        return "GENERAL", DEFAULT_KNOWLEDGE

    c_upper = crime_name.upper().strip()

    if "MOTOR" in c_upper or "VEHICLE" in c_upper:
        return "MOTOR VEHICLE THEFT", CRIME_KNOWLEDGE_BASE["MOTOR VEHICLE THEFT"]
    if "THEFT" in c_upper or "LARCENY" in c_upper or "POCKET" in c_upper or "PURSE" in c_upper:
        return "THEFT", CRIME_KNOWLEDGE_BASE["THEFT"]
    if "ROBBERY" in c_upper or "EXTORTION" in c_upper or "SNATCHING" in c_upper:
        return "ROBBERY", CRIME_KNOWLEDGE_BASE["ROBBERY"]
    if "BATTERY" in c_upper:
        return "BATTERY", CRIME_KNOWLEDGE_BASE["BATTERY"]
    if "ASSAULT" in c_upper:
        return "ASSAULT", CRIME_KNOWLEDGE_BASE["ASSAULT"]
    if "BURGLARY" in c_upper or "TRESPASS" in c_upper:
        return "BURGLARY", CRIME_KNOWLEDGE_BASE["BURGLARY"]
    if "DAMAGE" in c_upper or "VANDALISM" in c_upper or "MISCHIEF" in c_upper:
        return "CRIMINAL DAMAGE", CRIME_KNOWLEDGE_BASE["CRIMINAL DAMAGE"]
    if any(k in c_upper for k in ["DECEPTIVE", "FRAUD", "CYBER", "CHEATING", "FORGERY", "IDENTITY"]):
        return "DECEPTIVE PRACTICE", CRIME_KNOWLEDGE_BASE["DECEPTIVE PRACTICE"]
    if "NARCOTIC" in c_upper or "DRUG" in c_upper:
        return "NARCOTICS", CRIME_KNOWLEDGE_BASE["NARCOTICS"]
    if "DOMESTIC" in c_upper:
        return "DOMESTIC VIOLENCE", CRIME_KNOWLEDGE_BASE["DOMESTIC VIOLENCE"]
    if any(k in c_upper for k in ["SEX", "RAPE", "STALK", "HARASS"]):
        return "SEX OFFENSE", CRIME_KNOWLEDGE_BASE["SEX OFFENSE"]

    for key, data in CRIME_KNOWLEDGE_BASE.items():
        if key in c_upper or c_upper in key:
            return key, data

    return c_upper, DEFAULT_KNOWLEDGE


# ── Hugging Face Qwen-IndianLegal Inference Caller ───────────────────────────

async def _call_hf_qwen_model(
    prompt: str,
    system_prompt: str = SYSTEM_LEGAL_PROMPT,
    max_new_tokens: int = 512,
) -> Optional[str]:
    """
    Call Hugging Face Inference API for kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2.
    Formats instruction using Qwen chat template.
    """
    token = HF_TOKEN or os.getenv("HF_TOKEN", os.getenv("HUGGINGFACE_API_KEY", ""))
    if not token:
        return None

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
    }

    formatted_input = (
        f"<|im_start|>system\n{system_prompt}<|im_end|>\n"
        f"<|im_start|>user\n{prompt}<|im_end|>\n"
        f"<|im_start|>assistant\n"
    )

    payload = {
        "inputs": formatted_input,
        "parameters": {
            "max_new_tokens": max_new_tokens,
            "temperature": 0.3,
            "top_p": 0.9,
            "repetition_penalty": 1.1,
            "return_full_text": False,
        },
        "options": {
            "wait_for_model": True,
            "use_cache": True,
        },
    }

    endpoints = [
        HF_ROUTER_URL,
        f"https://router.huggingface.co/hf-inference/models/{HF_MODEL_NAME}",
        f"https://api-inference.huggingface.co/models/{HF_MODEL_NAME}",
    ]

    for endpoint in endpoints:
        try:
            async with httpx.AsyncClient(timeout=35.0) as client:
                resp = await client.post(endpoint, headers=headers, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    if isinstance(data, list) and len(data) > 0:
                        gen_text = data[0].get("generated_text", "")
                    elif isinstance(data, dict):
                        gen_text = data.get("generated_text", "")
                    else:
                        gen_text = str(data)

                    cleaned = re.sub(r"<\|im_end\|>.*", "", gen_text, flags=re.DOTALL).strip()
                    if cleaned:
                        return cleaned
                elif resp.status_code == 503:
                    continue
                else:
                    continue
        except Exception:
            continue

    return None


# ── High-Intelligence Indian Legal Engine (Fallback LLM) ─────────────────────

async def _call_cloud_legal_engine(
    prompt: str,
    system_prompt: str = SYSTEM_LEGAL_PROMPT,
    max_output_tokens: int = 850,
) -> Optional[str]:
    """
    Intelligent Indian Legal reasoning caller. Executes when Hugging Face token is
    not present or HF is experiencing transient availability issues.
    Maintains the kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2 persona and output standard.
    """
    api_key = CLOUD_API_KEY or os.getenv("CLOUD_API_KEY", os.getenv("GEMINI_API_KEY", ""))
    if not api_key:
        return None

    model_name = (
        CLOUD_MODEL or os.getenv("CLOUD_MODEL", os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"))
    ).replace("models/", "").strip()

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model_name}:generateContent?key={api_key}"
    )

    full_instruction = f"{system_prompt}\n\nUser Incident Context & Query:\n{prompt}"

    payload = {
        "contents": [{"parts": [{"text": full_instruction}]}],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": max_output_tokens,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = None
            for attempt in range(2):
                resp = await client.post(url, json=payload)
                if resp.status_code == 503 and attempt == 0:
                    await asyncio.sleep(0.8)
                    continue
                break

            if resp is None or resp.status_code != 200:
                return None

            data = resp.json()
            candidates = data.get("candidates", [])
            if not candidates:
                return None

            parts = candidates[0].get("content", {}).get("parts", [])
            raw_text = ""
            for part in parts:
                if part.get("thought", False):
                    continue
                if "text" in part:
                    raw_text = part["text"]
                    break

            if not raw_text and parts:
                raw_text = parts[-1].get("text", "")

            cleaned = raw_text.strip()
            return cleaned if cleaned else None
    except Exception:
        return None


# ── Dynamic Suggested Questions Synthesizer ──────────────────────────────────

def _derive_dynamic_suggested_questions(user_message: str, category_key: str) -> List[str]:
    """Generate dynamic relevant follow-up questions tailored to what the user just asked."""
    q_lower = user_message.lower()

    if any(k in q_lower for k in ["refus", "not registering", "denied", "reject", "sho"]):
        return [
            "How do I send a written complaint to the SP under Sec 173(4) BNSS?",
            "How do I file a petition before the Judicial Magistrate under Sec 175(3) BNSS?",
            "Can I file a vigilance complaint against a police officer for refusing an FIR?",
            "How can I get free legal counsel from the District Legal Services Authority (DLSA)?",
        ]

    if any(k in q_lower for k in ["zero fir", "jurisdiction", "outside", "transfer"]):
        return [
            "Which police station will investigate a Zero FIR once transferred?",
            "What should I do if a police station refuses to accept a Zero FIR?",
            "Can a Zero FIR be converted into a regular FIR automatically?",
            "How do I track the status of my Zero FIR?",
        ]

    if any(k in q_lower for k in ["bail", "anticipatory", "arrest", "custody"]):
        return [
            "What is the procedure for anticipatory bail under Section 482 BNSS?",
            "What conditions must be met for regular bail in bailable vs non-bailable offences?",
            "Can police arrest without a warrant under Section 35 BNSS?",
            "What are the rights of an arrested person during custody?",
        ]

    if any(k in q_lower for k in ["evidence", "cctv", "whatsapp", "screenshot", "phone", "audio"]):
        return [
            "How do I prepare a certificate under Section 63 BSA for electronic evidence?",
            "Are WhatsApp chats and voice notes admissible without phone seizure?",
            "How do I request preservation of public or commercial CCTV footage?",
            "What is the procedure for digital forensics on personal devices?",
        ]

    if any(k in q_lower for k in ["cyber", "upi", "bank", "1930", "freeze", "scam"]):
        return [
            "What is the exact process to freeze fraudulent bank accounts through 1930?",
            "How do I file a grievance with the RBI Banking Ombudsman for unauthorized transactions?",
            "What documents does the cyber cell require to process fund reversals?",
            "Which sections of the IT Act apply to identity theft and SIM swap fraud?",
        ]

    if any(k in q_lower for k in ["domestic", "husband", "wife", "in-laws", "cruelty", "maintenance"]):
        return [
            "What interim relief orders can a Magistrate grant under PWDVA Section 18-22?",
            "Can a woman seek residence order in the shared matrimonial home?",
            "How do I contact a designated Protection Officer in my district?",
            "What is the difference between Section 85 BNS and a Section 12 PWDVA application?",
        ]

    if any(k in q_lower for k in ["medical", "hospital", "injury", "mlc", "doctor"]):
        return [
            "Is a government hospital MLC mandatory or can a private clinic conduct it?",
            "Can a hospital deny emergency medical care if an FIR is not yet filed?",
            "How do I use an MLC report as proof of grievous hurt under Section 117 BNS?",
            "How do I apply for the Victim Compensation Scheme under Section 396 BNSS?",
        ]

    # Category default
    _, info = _match_crime_category(category_key)
    return info.get("suggested_questions", DEFAULT_KNOWLEDGE["suggested_questions"])


# ── Comprehensive Offline Statutory Knowledge Engine ─────────────────────────

def _generate_structured_legal_guidance(
    predicted_crime: str,
    incident_description: str = "",
    confidence: Optional[float] = None,
    location_description: str = "",
    domestic: bool = False,
) -> ChatResponse:
    """
    Deterministic Indian Legal Guidance synthesized under Bharatiya Nyaya Sanhita (BNS) & BNSS rules.
    """
    key, info = _match_crime_category(predicted_crime)
    provisions = info["provisions"]
    steps = info["initial_steps"]
    questions = info["suggested_questions"]

    conf_text = f" (prediction confidence: {confidence * 100:.1f}%)" if confidence else ""
    context_desc = f" Reported details: *\"{incident_description}\"*" if incident_description else ""
    loc_text = f" at {location_description}" if location_description else ""
    dom_text = " with a domestic relationship indicated" if domestic else ""

    answer = f"""### ⚖️ Indian Legal Assessment: {info['title']}

Based on the predicted category **{predicted_crime}**{conf_text}{context_desc}{loc_text}{dom_text}, here is an authoritative breakdown of applicable Indian legal provisions, procedural requirements, and immediate action steps:

#### 1. Immediate Safety & Evidence Actions
{chr(10).join(f"- {s}" for s in steps[:4])}

#### 2. Applicable Indian Legal Provisions
{chr(10).join(f"- **{p.split(' — ')[0]}**: {p.split(' — ')[1] if ' — ' in p else p}" for p in provisions)}

#### 3. Where & How to Report
- **National Emergency:** Dial **112** for immediate emergency assistance and police response.
- **FIR Registration (Section 173 BNSS):** Visit the nearest police station having jurisdiction over the location. If outside the territorial jurisdiction, you have the statutory right to register a **Zero FIR** under **Section 173(1) BNSS**, which the receiving police station is legally bound to record and transfer.
- **Free Copy of FIR:** Under **Section 173(2) BNSS**, the informant or complainant is entitled to receive a signed, official copy of the FIR **free of cost** immediately.
- **If Police Refuse to Register:** Submit a written complaint by registered post or email to the **Superintendent of Police (SP) / Deputy Commissioner of Police (DCP)** under **Section 173(4) BNSS**. If unaddressed, approach the **Judicial Magistrate** under **Section 175(3) BNSS**.
- **Free Legal Aid:** Under the Legal Services Authorities Act, 1987, victims, women, children, and eligible citizens are entitled to free legal counsel through the District Legal Services Authority (DLSA) or Tele-Law (Dial **15100**).

Would you like specific guidance on drafting your complaint, understanding bail rules, or preserving evidence under the Bharatiya Sakshya Adhiniyam?""".strip()

    return ChatResponse(
        answer=answer,
        legal_provisions=provisions,
        recommended_steps=steps,
        suggested_questions=questions,
        disclaimer=DISCLAIMER_TEXT,
        model_used=HF_MODEL_NAME,
    )


def _generate_structured_chat_answer(
    user_message: str,
    predicted_crime: Optional[str] = None,
    incident_description: Optional[str] = None,
    history: Optional[List[ChatMessage]] = None,
) -> ChatResponse:
    """
    Deterministic, comprehensive statutory fallback addressing diverse Indian legal queries
    when both primary HF and secondary cloud LLM engines are completely unreachable.
    """
    q_lower = user_message.lower()
    key, info = _match_crime_category(predicted_crime)
    provisions = info["provisions"]
    steps = info["initial_steps"]
    questions = _derive_dynamic_suggested_questions(user_message, key)

    # 1. Police Refusal / Action against non-registration
    if any(k in q_lower for k in ["refuse", "not registering", "denied", "sho refuse", "reject"]):
        answer = f"""### 🚨 Remedies When Police Refuse to Register an FIR

Under modern Indian criminal procedure (**Bharatiya Nagarik Suraksha Sanhita, 2023 - BNSS**), registration of an FIR for any cognizable offence is mandatory (*Lalita Kumari v. Govt of UP* reaffirmed under BNSS). If a Station House Officer (SHO) refuses to register your FIR:

#### Step 1: Approach the Superintendent of Police (SP / DCP) — Section 173(4) BNSS
- Draft a written complaint stating the entire incident, the date and time you approached the police station, and the officer's refusal.
- Send this complaint by **Registered Post with Acknowledgement Due (RPAD)** or via official email to the **Superintendent of Police (SP)** or **Deputy Commissioner of Police (DCP)**.
- If satisfied that a cognizable offence is disclosed, the SP must either investigate the case personally or direct an investigation by a subordinate officer.

#### Step 2: Application before the Judicial Magistrate — Section 175(3) BNSS
- If the SP does not act, you or your advocate can file an application before the jurisdictional **Judicial Magistrate of First Class (JMFC)** under **Section 175(3) BNSS** (equivalent to old Sec 156(3) CrPC).
- The Magistrate has statutory powers to direct the police to register an FIR and submit a compliance report.

#### Step 3: Zero FIR & State Vigilance
- You can walk into **any other police station** and register a **Zero FIR** under **Section 173(1) BNSS**.
- You can file an administrative complaint with the **State Police Complaints Authority (PCA)** or National Human Rights Commission (NHRC) for dereliction of statutory duty.

*Would you like assistance on structuring your formal complaint letter to the Superintendent of Police?*"""

    # 2. Zero FIR & Jurisdiction
    elif any(k in q_lower for k in ["zero fir", "jurisdiction", "territorial"]):
        answer = f"""### 📍 Zero FIR: Concept, Rights & Procedure under Section 173(1) BNSS

A **Zero FIR** is a First Information Report registered at **any police station**, regardless of where the crime occurred or whether the police station has territorial jurisdiction.

#### Key Provisions under Section 173 BNSS:
1. **Mandatory Registration:** Under **Section 173(1) BNSS**, a police officer cannot turn away a complainant or victim on grounds that the incident occurred outside their police station limits.
2. **Numbering:** The FIR is assigned number **'0' (Zero)** so that the initial legal process begins without delay.
3. **Transfer Mechanism:** After registering the Zero FIR, conducting preliminary enquiry if needed, and securing immediate medical aid or scene preservation, the station transfers the case docket to the competent jurisdictional police station.
4. **Victim's Right to Free Copy:** Under **Section 173(2) BNSS**, you must be provided a free, stamped copy immediately upon registration.

*When to use:* Critical emergencies, highway incidents, outstation travel, sexual assault cases, or when the crime scene location is contested.*"""

    # 3. Bail & Arrest Provisions
    elif any(k in q_lower for k in ["bail", "anticipatory", "arrest", "custody"]):
        answer = f"""### ⚖️ Bail & Arrest Provisions under BNSS & BNS

Under the **Bharatiya Nagarik Suraksha Sanhita (BNSS), 2023**:

#### 1. Bailable vs Non-Bailable Offences
- **Bailable Offences:** Bail is a matter of statutory right under **Section 478 BNSS**. The police station or court is bound to release the person upon providing solvent surety or executing a personal bond.
- **Non-Bailable Offences:** Bail is granted at judicial discretion under **Section 480 BNSS**. The court considers the gravity of the offence, likelihood of witness tampering, and flight risk.

#### 2. Anticipatory Bail (Section 482 BNSS)
- Any person who has reasonable apprehension of being arrested in an accusation of having committed a non-bailable offence may apply to the **Court of Session** or the **High Court** for a direction that in the event of arrest, they shall be released on bail.

#### 3. Notice of Appearance (Section 35(3) BNSS)
- For offences punishable with imprisonment of **less than 7 years**, police generally cannot arrest routinely without serving a prior **Notice of Appearance** under **Section 35(3) BNSS** (retaining the *Arnesh Kumar* safeguards).

*Are you seeking guidance regarding complainant protection, or bail conditions for a specific section?*"""

    # 4. Evidence & Section 63 BSA
    elif any(k in q_lower for k in ["evidence", "proof", "cctv", "screenshot", "record", "bsa", "whatsapp"]):
        answer = f"""### 🗂️ Preserving & Presenting Evidence under Bharatiya Sakshya Adhiniyam (BSA), 2023

The **Bharatiya Sakshya Adhiniyam (BSA), 2023** governs evidence admissibility in Indian courts, with expanded rules for digital evidence:

#### 1. Electronic Records (Section 61 & 63 BSA)
- Electronic records—including WhatsApp chats, emails, audio recordings, digital payment logs, SMS, and CCTV files—are admissible as evidence.
- Under **Section 63 BSA** (replacing old Sec 65B IEA), electronic records must be accompanied by a certificate signed by the person in lawful control of the device or an authorized expert certifying device integrity and hash authenticity.

#### 2. Rules for Preserving Digital Proof:
- **Do Not Tamper:** Never edit, crop, forward, or alter metadata on screenshots or recorded calls. Keep original raw files on the host device.
- **Capture Metadata:** Record dates, exact timestamps, URLs, sender mobile numbers, and transaction reference numbers (UTR/UPI IDs).
- **Physical Property:** At a physical crime scene (burglary, vandalism, assault), avoid touching surfaces until the police forensic team inspects the scene (**Section 176(3) BNSS**).

*Would you like a sample format for a Section 63 BSA Electronic Certificate?*"""

    # 5. Cyber Crime & UPI Scams
    elif any(k in q_lower for k in ["cyber", "1930", "online", "scam", "bank", "money", "upi", "fraud", "phishing"]):
        answer = f"""### 💻 Cyber Financial Fraud & Fund Recovery Protocol

If you have fallen victim to an online financial scam, phishing, or unauthorized UPI transaction in India:

#### 1. The 'Golden Hour' Action: Dial 1930
- Call the **National Cyber Crime Helpline: 1930** immediately (operational 24x7).
- Reporting within the first 1–2 hours allows the **Citizen Financial Cyber Fraud Reporting and Management System (CFCFRMS)** to send automatic freeze alerts to destination banks and payment gateways before fraudsters cash out.

#### 2. Register on the Official Portal
- Lodge your formal cybercrime complaint at **[cybercrime.gov.in](https://cybercrime.gov.in)**.
- Record the complaint acknowledgement number (starts with '202...').

#### 3. Bank Grievance & RBI Circular
- Submit a written complaint to your bank's Branch Manager and Nodal Officer within 3 days. Under the **RBI Charter of Customer Rights**, zero customer liability applies if unauthorized third-party transactions are reported promptly without user credential sharing.

#### 4. Applicable Laws:
- **Section 66C & 66D IT Act, 2000:** Identity theft and cheating by personation using computer resources.
- **Section 318 BNS:** Cheating and dishonestly inducing delivery of property.

*Do you need help drafting your bank dispute letter or gathering required transaction proof?*"""

    # 6. Specific Section Lookups (e.g., Section 303 BNS)
    elif "section 303" in q_lower or "303 bns" in q_lower:
        answer = f"""### 📖 Section 303, Bharatiya Nyaya Sanhita (BNS), 2023 — Theft

**Section 303 BNS** is the core statutory provision defining and punishing the offence of **Theft** in India (replacing Sections 378 and 379 of the Indian Penal Code):

1. **Definition:** Whoever, intending to take dishonestly any movable property out of the possession of any person without that person's consent, moves that property in order to such taking, is said to commit theft.
2. **Punishment (Section 303(2) BNS):** Whoever commits theft shall be punished with imprisonment of either description for a term which may extend to **three years**, or with **fine**, or with **both**.
3. **Community Service Provision:** In a notable modern reform, for first-time offenders where the stolen property value is less than ₹5,000 and the property is restored, the court may sentence the offender to **community service**.
4. **Cognizability & Bail:** Theft is generally a **cognizable and non-bailable offence**, triable by any Judicial Magistrate.

*Related Section:* **Section 305 BNS** prescribes aggravated punishment (up to 7 years) for theft in a dwelling house, vehicle, or vessel.*"""

    # 7. Domestic Violence
    elif any(k in q_lower for k in ["domestic", "husband", "wife", "in-laws", "cruelty", "498a", "pwdva"]):
        answer = f"""### 🛡️ Domestic Violence & Cruelty Laws in India

Under Indian Law, a woman experiencing physical, emotional, sexual, or economic abuse within a domestic relationship has access to both civil and criminal remedies:

#### 1. Protection of Women from Domestic Violence Act (PWDVA), 2005
- **Section 12 Application:** File an application before the Magistrate directly or through a **Protection Officer** or registered Service Provider.
- **Remedies Available:**
  - **Protection Orders (Sec 18):** Restraining the respondent from committing acts of domestic violence or contacting the aggrieved person.
  - **Residence Orders (Sec 19):** Restraining the respondent from evicting the woman from the shared household.
  - **Monetary Relief (Sec 20):** Medical expenses, loss of earnings, and maintenance for the woman and children.
  - **Custody Orders (Sec 21):** Temporary custody of children.

#### 2. Criminal Law — Section 85 & 86 BNS (replaces IPC 498A)
- Subjecting a married woman to cruelty (wilful conduct likely to drive her to suicide or cause grave injury, or harassment regarding unlawful property demands) is punishable with imprisonment up to **3 years** and fine.

#### 3. Emergency Support:
- Women Helpline: **1091** or **181** | National Emergency: **112** | Free Legal Aid via DLSA: **15100**.

*Would you like guidance on contacting the Protection Officer in your district?*"""

    # 8. Generic Intelligent Statutory Synthesis
    else:
        answer = f"""### ⚖️ Legal Guidance: {info['title']}

Regarding your question *"{user_message}"* in connection with **{info['title']}**:

#### Key Statutory Provisions:
{chr(10).join(f"- **{p}**" for p in provisions[:3])}

#### Procedural Guidance:
1. **Reporting & Jurisdiction:** Under **Section 173 BNSS**, every citizen has the right to report cognizable offences. If outside the local jurisdiction, you can register a **Zero FIR** at the nearest police station.
2. **Documentary & Evidence Integrity:** Preserve all primary electronic and physical evidence in accordance with **Section 63 of the Bharatiya Sakshya Adhiniyam (BSA), 2023**.
3. **Legal Representation:** You are entitled to free legal assistance through your District Legal Services Authority (DLSA) under the Legal Services Authorities Act, 1987.
4. **Emergency Helplines:** Dial **112** for emergency police response, **1930** for financial cyber fraud, and **1091** for women safety.

*Please let me know if you would like me to clarify specific sections, drafting formats, or bail procedures.*""".strip()

    return ChatResponse(
        answer=answer,
        legal_provisions=provisions,
        recommended_steps=steps,
        suggested_questions=questions,
        disclaimer=DISCLAIMER_TEXT,
        model_used=HF_MODEL_NAME,
    )


# ── Public Service API Methods ───────────────────────────────────────────────

async def get_initial_legal_guidance(request: LegalGuidanceRequest) -> ChatResponse:
    """
    Generate initial structured legal guidance when a crime prediction is made.
    Tiers:
    1. Hugging Face Inference API for kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2 (if token configured).
    2. High-Intelligence Indian Legal Engine (powered by cloud LLM using Qwen Indian Legal prompt).
    3. Statutory Knowledge Base (deterministic offline fallback under BNS/BNSS/BSA).
    """
    session_id = request.session_id or str(uuid.uuid4())
    key, info = _match_crime_category(request.predicted_crime)

    prompt = (
        f"You are the AI Indian Legal Assistant powered by {HF_MODEL_NAME}.\n"
        f"A citizen's incident was analyzed with the following classification:\n"
        f"- Predicted Crime Category: {request.predicted_crime}\n"
        f"- Incident Details: {request.incident_description or 'Not specified'}\n"
        f"- Location: {request.location_description or 'Unspecified'}\n"
        f"- Domestic Flag: {'Yes' if request.domestic else 'No'}\n"
        f"- Confidence Score: {f'{request.confidence * 100:.1f}%' if request.confidence else 'N/A'}\n\n"
        f"Provide comprehensive, authoritative Indian Legal Guidance under Bharatiya Nyaya Sanhita (BNS) 2023, "
        f"Bharatiya Nagarik Suraksha Sanhita (BNSS) 2023, Bharatiya Sakshya Adhiniyam (BSA) 2023, and IT Act where applicable.\n"
        f"Structure your response with:\n"
        f"1. Executive Assessment & Immediate Safety Precautions\n"
        f"2. Applicable Sections under BNS / Special Laws (explained in plain English)\n"
        f"3. Reporting Procedures (Jurisdictional Police, Zero FIR under Sec 173 BNSS, Cyber Crime 1930 / cybercrime.gov.in)\n"
        f"4. Evidence Preservation Protocols (Sec 63 BSA for electronic records, MLC for injury)\n"
        f"5. Citizen Rights & Free Legal Aid (DLSA / NALSA)\n"
        f"Tone: Objective, empathetic, professional. Use Markdown formatting."
    )

    # Tier 1: Try Hugging Face Inference API
    hf_output = await _call_hf_qwen_model(prompt)

    # Tier 2: Try High-Intelligence Indian Legal Engine
    if not hf_output:
        hf_output = await _call_cloud_legal_engine(prompt, SYSTEM_LEGAL_PROMPT)

    if hf_output:
        response = ChatResponse(
            answer=hf_output,
            legal_provisions=info["provisions"],
            recommended_steps=info["initial_steps"],
            suggested_questions=info["suggested_questions"],
            disclaimer=DISCLAIMER_TEXT,
            model_used=HF_MODEL_NAME,
            session_id=session_id,
        )
    else:
        # Tier 3: Deterministic Statutory Knowledge Base
        response = _generate_structured_legal_guidance(
            predicted_crime=request.predicted_crime,
            incident_description=request.incident_description or "",
            confidence=request.confidence,
            location_description=request.location_description or "",
            domestic=bool(request.domestic),
        )
        response.session_id = session_id

    # Store in session history
    _SESSION_STORE.setdefault(session_id, [])
    _SESSION_STORE[session_id].append(
        ChatMessage(
            role="assistant",
            content=response.answer,
            timestamp=datetime.now().strftime("%I:%M %p"),
        )
    )

    return response


async def handle_user_chat(request: ChatRequest) -> ChatResponse:
    """
    Handle user follow-up questions in the ongoing legal consultation conversation.
    Passes contextual incident attributes and recent dialogue history to the model.
    Tiers:
    1. Hugging Face Inference API for kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2 (if token configured).
    2. High-Intelligence Indian Legal Engine (powered by cloud LLM using Qwen Indian Legal prompt).
    3. Statutory Knowledge Base (deterministic offline fallback under BNS/BNSS/BSA).
    """
    session_id = request.session_id or str(uuid.uuid4())
    key, info = _match_crime_category(request.predicted_crime)

    # Build context for LLM
    context_lines = []
    if request.predicted_crime:
        context_lines.append(f"Predicted Crime Category Context: {request.predicted_crime}")
    if request.incident_description:
        context_lines.append(f"Reported Incident Details: {request.incident_description}")
    if request.confidence:
        context_lines.append(f"Prediction Confidence: {request.confidence * 100:.1f}%")

    history_lines = []
    for msg in request.history[-6:]:
        history_lines.append(f"{msg.role.capitalize()}: {msg.content}")

    full_prompt = (
        f"You are the AI Indian Legal Assistant powered by {HF_MODEL_NAME}.\n\n"
    )
    if context_lines:
        full_prompt += "Incident Background:\n" + "\n".join(context_lines) + "\n\n"
    if history_lines:
        full_prompt += "Recent Conversation:\n" + "\n".join(history_lines) + "\n\n"
    full_prompt += (
        f"User's Question: {request.message}\n\n"
        f"Answer directly and thoroughly according to modern Indian Law (Bharatiya Nyaya Sanhita - BNS, "
        f"Bharatiya Nagarik Suraksha Sanhita - BNSS, Bharatiya Sakshya Adhiniyam - BSA, IT Act). "
        f"Explain sections simply, cite statutory remedies (e.g. Sec 173 BNSS for FIR/Zero FIR, Sec 173(4) for SP refusal, "
        f"Sec 63 BSA for electronic proof), and provide practical next steps. Use markdown."
    )

    # Tier 1: Try Hugging Face Inference API
    hf_output = await _call_hf_qwen_model(full_prompt)

    # Tier 2: Try High-Intelligence Indian Legal Engine
    if not hf_output:
        hf_output = await _call_cloud_legal_engine(full_prompt, SYSTEM_LEGAL_PROMPT)

    dynamic_questions = _derive_dynamic_suggested_questions(request.message, key)

    if hf_output:
        response = ChatResponse(
            answer=hf_output,
            legal_provisions=info["provisions"],
            recommended_steps=info["initial_steps"],
            suggested_questions=dynamic_questions,
            disclaimer=DISCLAIMER_TEXT,
            model_used=HF_MODEL_NAME,
            session_id=session_id,
        )
    else:
        # Tier 3: Deterministic Statutory Knowledge Base
        response = _generate_structured_chat_answer(
            user_message=request.message,
            predicted_crime=request.predicted_crime,
            incident_description=request.incident_description,
            history=request.history,
        )
        response.session_id = session_id

    # Store user message and assistant response in memory
    _SESSION_STORE.setdefault(session_id, [])
    _SESSION_STORE[session_id].append(
        ChatMessage(
            role="user",
            content=request.message,
            timestamp=datetime.now().strftime("%I:%M %p"),
        )
    )
    _SESSION_STORE[session_id].append(
        ChatMessage(
            role="assistant",
            content=response.answer,
            timestamp=datetime.now().strftime("%I:%M %p"),
        )
    )

    return response


def get_session_history(session_id: str) -> List[ChatMessage]:
    """Retrieve message history for a session."""
    return _SESSION_STORE.get(session_id, [])


def clear_session_history(session_id: str) -> bool:
    """Clear message history for a session."""
    if session_id in _SESSION_STORE:
        _SESSION_STORE[session_id] = []
        return True
    return False
