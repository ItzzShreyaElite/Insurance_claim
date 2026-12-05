"""Lightweight lexical policy retrieval with inverse document frequency ranking."""
import math
import re
from pathlib import Path
from collections import Counter

POLICY_FILE = Path(__file__).resolve().parent.parent / "data" / "policy_and_glossary.txt"
STOPWORDS = {"the", "and", "for", "was", "why", "with", "that", "this", "from", "are", "have", "has", "been", "claim", "please", "explain", "about", "what", "how", "your", "you", "can", "does"}


def _tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 2 and t not in STOPWORDS]


def _sections() -> list[str]:
    if not POLICY_FILE.exists():
        return []
    text = POLICY_FILE.read_text(encoding="utf-8-sig")
    return [s.strip() for s in re.split(r"\n\s*\n", text) if s.strip()]


def retrieve_policy_clauses(query: str, claim_context: str = "", top_k: int = 3) -> list[str]:
    sections = _sections()
    if not sections:
        return []
    query_terms = Counter(_tokens(f"{query} {claim_context}"))
    docs = [Counter(_tokens(section)) for section in sections]
    scores = []
    for index, doc in enumerate(docs):
        score = 0.0
        for term, q_count in query_terms.items():
            if term in doc:
                idf = math.log(1 + len(sections) / (1 + sum(term in d for d in docs)))
                score += min(doc[term], 3) * idf * min(q_count, 2)
        if score:
            scores.append((score, index, sections[index]))
    scores.sort(key=lambda row: (-row[0], row[1]))
    return [text for _, _, text in scores[:max(1, min(top_k, 6))]]
