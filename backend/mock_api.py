"""FastAPI application for the ClaimLedger demonstration portal."""
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from pydantic import BaseModel, Field

from agent.claim_agent import run_claim_assistant, run_local_fallback
from backend.speech import create_speech_file
from backend.store import get_claim, list_claims

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_HTML = BASE_DIR / "frontend" / "index.html"

app = FastAPI(title="ClaimLedger | Insurance Claims Assistant", version="3.0.0", description="A demonstration claims portal with policy grounded AI assistance.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


class AskRequest(BaseModel):
    query: str = Field(min_length=2, max_length=1200)
    claim_id: str | None = Field(default=None, max_length=32)
    language: str = Field(default="English", max_length=20)
    history: list[dict[str, str]] = Field(default_factory=list, max_length=12)


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


@app.on_event("startup")
def initialize_database() -> None:
    from backend.store import initialize
    initialize()


@app.get("/", include_in_schema=False)
@app.get("/ui", include_in_schema=False)
def serve_home() -> FileResponse:
    return FileResponse(FRONTEND_HTML)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "claimledger"}


@app.get("/api/claims")
def claims() -> list[dict[str, Any]]:
    return list_claims()


@app.get("/api/claims/{claim_id}")
def claim_detail(claim_id: str) -> dict[str, Any]:
    claim = get_claim(claim_id)
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    return claim


@app.post("/api/ask")
def ask_assistant(payload: AskRequest) -> dict[str, Any]:
    history = payload.history[-12:]
    try:
        reply, trace = run_claim_assistant(history, payload.query, payload.language, payload.claim_id)
        return {"reply": reply, "sources": trace.get("retrieved_policy_clauses", []), "claim_id": trace.get("claim_id"), "fallback": trace.get("fallback", False)}
    except Exception:
        reply, trace = run_local_fallback(payload.query, payload.language, history, payload.claim_id)
        return {"reply": reply, "sources": trace.get("retrieved_policy_clauses", []), "claim_id": trace.get("claim_id"), "fallback": True}


@app.post("/api/speech")
def speech_audio(payload: SpeechRequest) -> FileResponse:
    try:
        filename = create_speech_file(payload.text)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Windows speech audio is unavailable: {exc}") from exc
    return FileResponse(
        filename,
        media_type="audio/wav",
        filename="claimledger-reply.wav",
        background=BackgroundTask(lambda: Path(filename).unlink(missing_ok=True)),
    )
