"""Policy-grounded claims assistant with privacy-minimized model context."""
import json
import os
import re
from typing import Any

from dotenv import load_dotenv
from backend.store import get_claim_for_assistant
from backend.privacy import anonymize_claim
from agent.rag_engine import retrieve_policy_clauses

load_dotenv()
CLAIM_ID_RE = re.compile(r"\bCLM-\d+\b", re.IGNORECASE)


def extract_claim_id(prompt: str, history: list[dict[str, str]] | None = None) -> str | None:
    match = CLAIM_ID_RE.search(prompt)
    if match:
        return match.group(0).upper()
    for msg in reversed(history or []):
        match = CLAIM_ID_RE.search(msg.get("content", ""))
        if match:
            return match.group(0).upper()
    return None


def _context(prompt: str, history: list[dict[str, str]] | None = None) -> tuple[dict[str, Any] | None, list[str], str | None]:
    claim_id = extract_claim_id(prompt, history)
    raw = get_claim_for_assistant(claim_id) if claim_id else None
    claim = anonymize_claim(raw) if raw else None
    clauses = retrieve_policy_clauses(prompt, json.dumps(claim or {}, ensure_ascii=False))
    return claim, clauses, claim_id


def _local_reply(claim: dict[str, Any] | None, clauses: list[str], language: str) -> str:
    if not claim:
        if clauses:
            return ("ನಿಮ್ಮ ಪಾಲಿಸಿ ಮಾಹಿತಿಯಲ್ಲಿ: " if language == "Kannada" else "I found this relevant policy wording: ") + clauses[0] + (" ಹೆಚ್ಚಿನ ಸಂದರ್ಭಕ್ಕಾಗಿ ನಿಮ್ಮ Claim ID ಅನ್ನು ಹಂಚಿಕೊಳ್ಳಿ." if language == "Kannada" else " Share your Claim ID if you would like me to explain it alongside your claim.")
        return "ದಯವಿಟ್ಟು ನಿಮ್ಮ Claim ID ಹಂಚಿಕೊಳ್ಳಿ." if language == "Kannada" else "Please share your Claim ID (for example, CLM-101) so I can look up the relevant demo claim."
    cid = claim["claim_id"]
    claimed = int(claim.get("claimed_amount", 0))
    approved = int(claim.get("approved_amount", 0))
    amount = f"₹{approved:,} approved from ₹{claimed:,} claimed."
    reasons = "; ".join(d.get("reason", "") for d in claim.get("deductions", []))
    reason_line = f" Recorded adjustments: {reasons}." if reasons else f" Status: {claim.get('status', 'in review')}."
    next_step = claim.get("next_step_kn" if language == "Kannada" else "next_step_en", "")
    if language == "Kannada":
        return f"{cid} ಕ್ಲೈಮ್: ಕೇಳಿದ ₹{claimed:,}ರಲ್ಲಿ ₹{approved:,} ಮಂಜೂರಾಗಿದೆ. {claim.get('remarks', '')} ಮುಂದಿನ ಹಂತ: {next_step}"
    return f"For {cid}, {amount}{reason_line} {claim.get('remarks', '')} Next step: {next_step}".strip()


def run_local_fallback(prompt: str, language: str = "English") -> tuple[str, dict[str, Any]]:
    claim, clauses, claim_id = _context(prompt)
    return _local_reply(claim, clauses, language), {"claim_id": claim_id, "retrieved_policy_clauses": clauses, "fallback": True}


def run_claim_assistant(history: list[dict[str, str]], prompt: str, language: str = "English") -> tuple[str, dict[str, Any]]:
    claim, clauses, claim_id = _context(prompt, history)
    trace = {"claim_id": claim_id, "retrieved_policy_clauses": clauses}
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key or api_key == "PASTE_YOUR_GEMINI_API_KEY_HERE":
        trace["fallback"] = True
        return _local_reply(claim, clauses, language), trace
    from google import genai
    client = genai.Client(api_key=api_key)
    lang = "natural Kannada" if language == "Kannada" else "plain, empathetic Indian English"
    system_prompt = (
        f"You are ClaimLedger, an insurance claim explanation assistant. Reply in {lang}, in 2 to 4 concise sentences. "
        "Use only the supplied claim data and policy excerpts. Never infer missing coverage, invent facts or promise an outcome. "
        "Explain uncertainty and give one practical next step. If claim data is absent, explain only the policy excerpts and ask for a claim ID. "
        f"\n\nClaim data (PII removed): {json.dumps(claim, ensure_ascii=False)}"
        f"\n\nRetrieved policy clauses:\n{chr(10).join(clauses) or 'No matching policy clause found.'}"
        f"\n\nRecent conversation: {json.dumps(history[-8:], ensure_ascii=False)}\nUser question: {prompt}"
    )
    response = client.models.generate_content(model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"), contents=system_prompt)
    reply = (response.text or "").strip()
    if not reply:
        raise RuntimeError("The AI model returned an empty reply")
    return reply, trace
