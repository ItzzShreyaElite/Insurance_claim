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


def extract_claim_id(
    prompt: str,
    history: list[dict[str, str]] | None = None,
    selected_claim_id: str | None = None,
) -> str | None:
    match = CLAIM_ID_RE.search(prompt)
    if match:
        return match.group(0).upper()
    for msg in reversed(history or []):
        if msg.get("role") != "user":
            continue
        match = CLAIM_ID_RE.search(msg.get("content", ""))
        if match:
            return match.group(0).upper()
    if selected_claim_id:
        match = CLAIM_ID_RE.search(selected_claim_id)
        if match:
            return match.group(0).upper()
    return None


def _context(
    prompt: str,
    history: list[dict[str, str]] | None = None,
    selected_claim_id: str | None = None,
) -> tuple[dict[str, Any] | None, list[str], str | None]:
    claim_id = extract_claim_id(prompt, history, selected_claim_id)
    raw = get_claim_for_assistant(claim_id) if claim_id else None
    claim = anonymize_claim(raw) if raw else None
    clauses = retrieve_policy_clauses(prompt, json.dumps(claim or {}, ensure_ascii=False))
    return claim, clauses, claim_id


def _local_reply(
    claim: dict[str, Any] | None,
    clauses: list[str],
    language: str,
    prompt: str = "",
) -> str:
    question = prompt.lower().strip()
    if language != "Kannada":
        if re.search(r"\b(hi|hello|hey|good morning|good afternoon|good evening)\b", question):
            return "Hi! I can help explain the selected sample claim, its status, deductions, next steps, and related policy wording. What would you like to know?"
        if re.search(r"\b(thanks|thank you|thx)\b", question):
            return "You’re welcome. Feel free to ask another question about this claim or its policy terms."
        if re.search(r"\b(help|what can you do|who are you)\b", question):
            return "I can explain the selected sample claim, summarize its amount and status, clarify recorded deductions, suggest the listed next step, and find relevant policy wording. Ask me a specific question, such as “Why was money deducted?”"
        if not claim:
            if clauses:
                return "I can help with this policy wording, but I don’t have a selected claim to refer to. " + clauses[0] + " Select a sample claim to ask about its details."
            return "I can help with questions about the sample claims and their policy wording. Select a claim in the portal, or include a Claim ID such as CLM-101, and I’ll use that context."

        cid = claim["claim_id"]
        claimed = int(claim.get("claimed_amount", 0))
        approved = int(claim.get("approved_amount", 0))
        status = claim.get("status", "under review")
        deductions = claim.get("deductions", [])
        if re.search(r"\b(amount|how much|paid|payment|approved|claimed|difference|receive)\b", question):
            return f"For {cid}, the sample record shows {claimed:,} claimed and {approved:,} approved, a difference of {max(0, claimed - approved):,}. The record lists the status as {status}."
        if re.search(r"\b(status|progress|decision|settled|hold|rejected)\b", question):
            return f"{cid} is currently {status}. {claim.get('remarks', '')} The next step listed for this sample claim is: {claim.get('next_step_en', 'contact the insurer for an update')}"
        if re.search(r"\b(deduct|deduction|why|reason|reduced|shortfall)\b", question) and deductions:
            details = "; ".join(f"{item.get('reason', 'Adjustment')}: {int(item.get('amount', 0)):,}" for item in deductions)
            return f"The sample record lists these adjustments for {cid}: {details}. {claim.get('remarks', '')} Check the policy schedule or ask the insurer to confirm how these terms apply."
        if re.search(r"\b(next|do now|what should i do|document|upload|step|action)\b", question):
            return f"The next step listed for {cid} is: {claim.get('next_step_en', 'contact the insurer for an update')}"
        if clauses:
            return f"For {cid}, the relevant policy wording says: {clauses[0]} The sample claim record shows {status}. {claim.get('next_step_en', '')}".strip()
        return f"I’m following the details for {cid}. The sample record shows {status}, with {claimed:,} claimed and {approved:,} approved. You can ask about the amount, status, recorded adjustments, next step, or a policy term."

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


def run_local_fallback(
    prompt: str,
    language: str = "English",
    history: list[dict[str, str]] | None = None,
    selected_claim_id: str | None = None,
) -> tuple[str, dict[str, Any]]:
    claim, clauses, claim_id = _context(prompt, history, selected_claim_id)
    return _local_reply(claim, clauses, language, prompt), {"claim_id": claim_id, "retrieved_policy_clauses": clauses, "fallback": True}


def run_claim_assistant(
    history: list[dict[str, str]],
    prompt: str,
    language: str = "English",
    selected_claim_id: str | None = None,
) -> tuple[str, dict[str, Any]]:
    claim, clauses, claim_id = _context(prompt, history, selected_claim_id)
    trace = {"claim_id": claim_id, "retrieved_policy_clauses": clauses}
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key or api_key == "PASTE_YOUR_GEMINI_API_KEY_HERE":
        trace["fallback"] = True
        return _local_reply(claim, clauses, language, prompt), trace
    from google import genai
    client = genai.Client(api_key=api_key)
    lang = "natural Kannada" if language == "Kannada" else "plain, empathetic Indian English"
    system_prompt = (
        f"You are ClaimLedger, a friendly conversational assistant. Reply in {lang}, naturally and directly, adapting the length to the question. "
        "Answer greetings, thanks, and ordinary general questions conversationally. For claim, coverage, or policy questions, use only the supplied claim data and policy excerpts; never infer missing coverage, invent facts, or promise an outcome. "
        "Use recent conversation to understand follow-up questions. Explain uncertainty and give one practical next step when useful. If claim data is absent, explain relevant policy excerpts and ask for a claim ID. "
        f"\n\nClaim data (PII removed): {json.dumps(claim, ensure_ascii=False)}"
        f"\n\nRetrieved policy clauses:\n{chr(10).join(clauses) or 'No matching policy clause found.'}"
        f"\n\nRecent conversation: {json.dumps(history[-8:], ensure_ascii=False)}\nUser question: {prompt}"
    )
    response = client.models.generate_content(model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"), contents=system_prompt)
    reply = (response.text or "").strip()
    if not reply:
        raise RuntimeError("The AI model returned an empty reply")
    return reply, trace
