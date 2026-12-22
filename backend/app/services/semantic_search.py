"""Hybrid semantic search service for opportunities.

Provides zero-dependency TF-IDF + cosine similarity ranking with domain
concept expansion so queries like "building llm agents" match
"AI Engineer - Agentic Workflows" without requiring heavy ML runtimes.
Designed behind a clean interface so pgvector embeddings can replace the
scoring backend later without changing API consumers.
"""

from collections import Counter
import math
import re

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, load_only

from app.models.opportunity import Opportunity
from app.schemas.opportunity import OpportunityResponse
from app.utils.experience_filter import apply_experience_filter
from app.utils.location_filter import apply_country_filter

STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in",
        "into", "is", "it", "of", "on", "or", "our", "the", "to", "with", "we",
        "you", "your", "this", "that", "will", "role", "looking", "team",
    }
)

CONCEPT_ALIASES: dict[str, str] = {
    "k8s": "kubernetes",
    "genai": "llm",
    "gpt": "llm",
    "rag": "llm",
    "langchain": "llm",
    "agentic": "agent",
    "agents": "agent",
    "ml": "machine",
    "ai": "artificial",
    "swe": "software",
    "sde": "software",
    "microservices": "backend",
    "apis": "api",
    "restful": "api",
    "distributed": "backend",
    "postgres": "postgresql",
    "ts": "typescript",
    "js": "javascript",
    "py": "python",
    "embedded": "firmware",
    "microcontroller": "firmware",
    "stm32": "firmware",
    "esp32": "firmware",
    "rtos": "firmware",
}


class SemanticSearchItem(BaseModel):
    opportunity: OpportunityResponse
    similarity_score: int


class SemanticSearchResponse(BaseModel):
    query: str
    total: int
    items: list[SemanticSearchItem]


def _tokenize(text: str) -> list[str]:
    raw_tokens = re.findall(r"[a-z0-9+#.]{2,}", (text or "").lower())
    tokens: list[str] = []
    for tok in raw_tokens:
        cleaned = tok.strip(".")
        if not cleaned or cleaned in STOPWORDS:
            continue
        # Lightweight stemming for plurals/ing
        normalized = cleaned
        if len(normalized) > 5 and normalized.endswith("ing"):
            normalized = normalized[:-3]
        elif len(normalized) > 4 and normalized.endswith("s") and not normalized.endswith("ss"):
            normalized = normalized[:-1]
        tokens.append(CONCEPT_ALIASES.get(cleaned, CONCEPT_ALIASES.get(normalized, normalized)))
        # Add 3-5 char prefix for partial root overlap (e.g. agent <-> agentic)
        if len(cleaned) >= 5:
            tokens.append(f"p:{cleaned[:5]}")
    return tokens


def _doc_tokens(opp: Opportunity) -> Counter[str]:
    title_toks = _tokenize(opp.title)
    body_toks = _tokenize(f"{opp.company_name} {opp.location or ''} {(opp.description or '')[:2000]}")
    counts: Counter[str] = Counter(body_toks)
    for tok in title_toks:
        counts[tok] += 3  # Title weight
    return counts


def semantic_search_opportunities(
    db: Session,
    query: str,
    *,
    limit: int = 20,
    country: str | None = None,
    experience_level: str | None = None,
) -> SemanticSearchResponse:
    q_tokens = _tokenize(query)
    if not q_tokens:
        return SemanticSearchResponse(query=query, total=0, items=[])

    stmt = (
        select(Opportunity)
        .options(
            load_only(
                Opportunity.id,
                Opportunity.title,
                Opportunity.company_name,
                Opportunity.opportunity_type,
                Opportunity.location,
                Opportunity.work_mode,
                Opportunity.description,
                Opportunity.source_url,
                Opportunity.application_url,
                Opportunity.posted_date,
                Opportunity.startup_id,
                Opportunity.closed_at,
            )
        )
        .where(Opportunity.closed_at.is_(None))
        .order_by(Opportunity.id.desc())
        .limit(5000)
    )
    stmt = apply_country_filter(stmt, Opportunity.location, country)
    stmt = apply_experience_filter(stmt, Opportunity.title, experience_level)
    opps = list(db.scalars(stmt).all())
    if not opps:
        return SemanticSearchResponse(query=query, total=0, items=[])

    doc_counters = [_doc_tokens(opp) for opp in opps]
    num_docs = len(doc_counters)
    df: Counter[str] = Counter()
    for counter in doc_counters:
        for term in counter:
            df[term] += 1

    def _tfidf_vector(counter: Counter[str]) -> dict[str, float]:
        vec: dict[str, float] = {}
        for term, tf in counter.items():
            idf = math.log((num_docs + 1) / (df.get(term, 0) + 1)) + 1.0
            vec[term] = (1.0 + math.log(tf)) * idf
        return vec

    q_vec = _tfidf_vector(Counter(q_tokens))
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

    scored: list[tuple[float, Opportunity]] = []
    for opp, counter in zip(opps, doc_counters):
        d_vec = _tfidf_vector(counter)
        dot = sum(val * d_vec.get(term, 0.0) for term, val in q_vec.items())
        if dot <= 0:
            continue
        d_norm = math.sqrt(sum(v * v for v in d_vec.values())) or 1.0
        cos = dot / (q_norm * d_norm)
        # Scale cosine similarity into an intuitive 0-100 score
        score_100 = min(100, max(1, round(cos * 160)))
        scored.append((score_100, opp))

    scored.sort(key=lambda pair: (-pair[0], -pair[1].id))
    items = [
        SemanticSearchItem(
            opportunity=OpportunityResponse.model_validate(opp),
            similarity_score=int(score),
        )
        for score, opp in scored[:limit]
    ]
    return SemanticSearchResponse(query=query, total=len(scored), items=items)
