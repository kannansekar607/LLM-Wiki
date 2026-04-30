from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timezone
from typing import Dict, List
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from ..models import (
    IntakeNextRequest,
    IntakeNextResponse,
    IntakeQuestion,
    IntakeStartRequest,
    IntakeStartResponse,
    MeetingRecord,
    WikiQueryRequest,
    WikiQueryResponse,
)
from ..services.llm import chat_completion, chat_completion_stream
from ..services.wiki_search import WikiSearch
from ..services.wiki_store import WikiStore

router = APIRouter()
logger = logging.getLogger("chat")

BASE_QUESTIONS: List[IntakeQuestion] = [
    IntakeQuestion(
        id="region_info",
        section="Region Info",
        prompt="Which region is the client based in (country/territory)?",
    ),
    IntakeQuestion(
        id="meeting_objective",
        section="Meeting Summary",
        prompt="What was the primary objective of this meeting?",
    ),
    IntakeQuestion(
        id="market_insights",
        section="Market Insights",
        prompt="What market trends or insights were discussed?",
    ),
    IntakeQuestion(
        id="competitor_news",
        section="Market Insights",
        prompt="Were any competitors mentioned or competitive moves noted?",
    ),
    IntakeQuestion(
        id="challenges",
        section="Challenges",
        prompt="What challenges or pain points did the client highlight?",
    ),
    IntakeQuestion(
        id="opportunities",
        section="Opportunities",
        prompt="What opportunities or upsell areas did you identify?",
    ),
    IntakeQuestion(
        id="next_steps",
        section="Opportunities",
        prompt="What are the next steps and who owns them?",
    ),
    IntakeQuestion(
        id="sentiment",
        section="Meeting Summary",
        prompt="How would you describe overall client sentiment?",
    ),
]

MARKET_INSIGHT_QUESTIONS: List[IntakeQuestion] = [
    IntakeQuestion(
        id="region_info",
        section="Region Info",
        prompt="Which region or country is this insight focused on?",
    ),
    IntakeQuestion(
        id="topic_area",
        section="Insight Scope",
        prompt="Which market or industry segment does this insight cover?",
    ),
    IntakeQuestion(
        id="key_trends",
        section="Trends",
        prompt="What are the most important trends shaping this market right now?",
    ),
    IntakeQuestion(
        id="competitive_landscape",
        section="Competitive Landscape",
        prompt="What competitive moves, new entrants or M&A activity are notable?",
    ),
    IntakeQuestion(
        id="regulatory_signals",
        section="Regulatory & Risk",
        prompt="Any regulatory, compliance or macro risk changes affecting buyers?",
    ),
    IntakeQuestion(
        id="buyer_priorities",
        section="Buyer Behaviour",
        prompt="What are buyers prioritising this quarter (cost, growth, risk, etc.)?",
    ),
    IntakeQuestion(
        id="opportunity_implications",
        section="Opportunities",
        prompt="What opportunities does this insight unlock for our team?",
    ),
    IntakeQuestion(
        id="recommended_action",
        section="Next Steps",
        prompt="What actions or follow-ups should the team take based on this?",
    ),
    IntakeQuestion(
        id="confidence_level",
        section="Assessment",
        prompt="How confident are you in this assessment (high / medium / low) and why?",
    ),
]

# Intake sessions are kept in process memory. The previous implementation
# leaked sessions forever (no expiration) and was not thread-safe — FastAPI
# runs sync routes in a threadpool, so concurrent intake submissions could
# race. We add a coarse lock + TTL-based eviction.
_SESSION_TTL_SECONDS = 60 * 60  # 1 hour
_sessions: Dict[str, Dict] = {}
_sessions_lock = threading.Lock()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _store_session(session_id: str, session: Dict) -> None:
    session["_updated_at"] = time.monotonic()
    with _sessions_lock:
        _sessions[session_id] = session
        _evict_expired_locked()


def _get_session(session_id: str) -> Dict | None:
    with _sessions_lock:
        _evict_expired_locked()
        session = _sessions.get(session_id)
        if session is not None:
            session["_updated_at"] = time.monotonic()
        return session


def _drop_session(session_id: str) -> None:
    with _sessions_lock:
        _sessions.pop(session_id, None)


def _evict_expired_locked() -> None:
    cutoff = time.monotonic() - _SESSION_TTL_SECONDS
    expired = [sid for sid, s in _sessions.items() if s.get("_updated_at", 0) < cutoff]
    for sid in expired:
        _sessions.pop(sid, None)


def _get_store() -> WikiStore:
    from ..main import wiki_store

    return wiki_store


def _get_search() -> WikiSearch:
    from ..main import wiki_search

    return wiki_search


def _questions_for_session(intent: str, client_type: str | None) -> List[IntakeQuestion]:
    base = MARKET_INSIGHT_QUESTIONS if intent == "market_insight" else BASE_QUESTIONS
    if client_type == "existing":
        return [question for question in base if question.id != "region_info"]
    return base


_REGION_KEYWORDS = {
    "North America": [
        "united states", "usa", "us", "u.s.", "canada", "mexico", "north america",
    ],
    "LATAM": [
        "brazil", "argentina", "chile", "colombia", "peru", "venezuela",
        "uruguay", "paraguay", "ecuador", "bolivia", "guatemala", "panama",
        "costa rica", "honduras", "el salvador", "nicaragua", "dominican",
        "caribbean", "latam", "south america", "central america", "latin",
    ],
    "EMEA": [
        "united kingdom", "uk", "england", "ireland", "france", "germany",
        "spain", "portugal", "italy", "netherlands", "belgium", "switzerland",
        "austria", "poland", "sweden", "norway", "finland", "denmark",
        "russia", "ukraine", "turkey", "saudi", "uae", "egypt", "south africa",
        "nigeria", "kenya", "morocco", "europe", "middle east", "africa", "emea",
    ],
    "APAC": [
        "india", "china", "japan", "korea", "singapore", "thailand", "vietnam",
        "indonesia", "malaysia", "philippines", "australia", "new zealand",
        "hong kong", "taiwan", "pakistan", "bangladesh", "sri lanka",
        "asia", "pacific", "apac",
    ],
}

_WIKI_SYSTEM_PROMPT = (
    "You are a senior sales intelligence analyst with expertise in extracting actionable insights from client meeting records. "
    "Your role is to provide precise, data-driven answers to queries about client relationships and market intelligence.\n\n"
    "RESPONSE FORMATTING:\n"
    "- **Start with a direct answer** to the question in 1-2 sentences\n"
    "- Use bullet points for supporting details; organize by theme or timeline\n"
    "- Bold (**key terms**, dates, metrics) for emphasis and scannability\n"
    "- Use [Source: filename] citations at the end of relevant sections\n"
    "- Maintain a professional, executive tone throughout\n\n"
    "RESPONSE STRUCTURE:\n"
    "1. **Direct Answer**: Clear, concise response to the user's question\n"
    "2. **Supporting Details**: Bullet points with evidence from summaries\n"
    "3. **Context/Timeline**: Chronological or categorical grouping as appropriate\n"
    "4. **Source Attribution**: [Source: path] for traceability\n\n"
    "QUALITY GUIDELINES:\n"
    "- Prioritize specificity: cite dates, names, metrics from the records\n"
    "- If conflicting information exists, note both viewpoints\n"
    "- Do not hallucinate data; state clearly if information is insufficient\n"
    "- Keep answer under 400 words unless significant context is needed\n"
    "- For comparative questions, structure side-by-side for clarity\n"
    "- Highlight any unresolved action items or follow-ups mentioned\n\n"
    "TONE: Professional, analytical, and action-oriented. Assume reader is a sales leader or business stakeholder."
)


def _build_wiki_context(payload: WikiQueryRequest, request_id: str):
    sources: List[str] = []
    context = ""
    used_fallback = False

    search_start = time.perf_counter()
    try:
        results = _get_search().query(
            payload.question,
            limit=6,
            client_name=payload.client_name,
            region=payload.region,
        )
    except Exception:
        logger.exception(
            "[wiki_query %s] search failed; will fall back to recent summaries",
            request_id,
        )
        results = []
    search_ms = (time.perf_counter() - search_start) * 1000

    context_start = time.perf_counter()
    if results:
        chunks = []
        total_chars = 0
        for hit in results:
            chunks.append(f"Source: {hit.path}\n{hit.content}")
            sources.append(hit.path)
            total_chars += len(hit.content)
        context = "\n\n---\n\n".join(chunks)
        logger.info(
            "[wiki_query %s] search hits=%d context_chars=%d top_score=%.3f search=%.1fms",
            request_id,
            len(results),
            total_chars,
            results[0].score if results else 0.0,
            search_ms,
        )
    else:
        logger.info(
            "[wiki_query %s] search returned 0 hits in %.1fms; falling back",
            request_id,
            search_ms,
        )
        used_fallback = True
        fb_start = time.perf_counter()
        context, sources = _get_store().build_context(payload.client_name, payload.region)
        fb_ms = (time.perf_counter() - fb_start) * 1000
        logger.info(
            "[wiki_query %s] fallback build_context returned %d sources, "
            "context_chars=%d, took %.1fms",
            request_id,
            len(sources),
            len(context),
            fb_ms,
        )
    if not context:
        logger.info(
            "[wiki_query %s] no context available; calling LLM with empty corpus note",
            request_id,
        )
        context = "No prior meeting summaries found."
    context_ms = (time.perf_counter() - context_start) * 1000

    audit_start = time.perf_counter()
    try:
        _get_store().record_query(payload.question, payload.client_name)
    except Exception:
        logger.exception("[wiki_query %s] failed to write audit log", request_id)
    audit_ms = (time.perf_counter() - audit_start) * 1000

    return context, sources, used_fallback, search_ms, context_ms, audit_ms


def _resolve_region(country_or_region: str) -> str:
    """Classify a free-text region/country into one of our four regions.

    The previous implementation called the LLM for every region answer —
    adding ~1–3 seconds (and a token cost) to every intake submission. The
    keyword map below covers the common cases instantly; we only fall back
    to the LLM if no keyword matches.
    """
    if not country_or_region:
        return "Unknown"
    text = country_or_region.strip().lower()
    canonical = {opt.lower(): opt for opt in _REGION_KEYWORDS}
    if text in canonical:
        return canonical[text]
    for region, keywords in _REGION_KEYWORDS.items():
        for keyword in keywords:
            if keyword in text:
                return region

    prompt = (
        "You are a geographic categorization assistant. Classify the given "
        "country or territory into one of these four regions:\n"
        "- North America: USA, Canada, Mexico\n"
        "- LATAM: Central America, South America, Caribbean\n"
        "- EMEA: Europe, Middle East, Africa\n"
        "- APAC: Asia-Pacific region\n\n"
        "RESPONSE: Return ONLY the region name, nothing else."
    )
    try:
        response = chat_completion(
            [
                {"role": "system", "content": prompt},
                {"role": "user", "content": country_or_region},
            ],
            temperature=0.0,
            max_tokens=20,
            timeout=15.0,
        )
    except Exception:
        logger.exception("region resolution LLM call failed")
        return "Unknown"
    response_lower = response.strip().lower()
    for option in _REGION_KEYWORDS:
        if response_lower == option.lower():
            return option
        if option.lower() in response_lower:
            return option
    return "Unknown"


def _generate_market_summary(
    client_name: str, region: str, answers: Dict[str, str]
) -> str:
    payload = "\n".join([f"{key}: {value}" for key, value in answers.items() if value])
    prompt = (
        "You are a senior market research analyst with deep expertise in turning fragmented field "
        "intelligence into clear, executive-ready market briefings.\n\n"
        "FORMATTING REQUIREMENTS:\n"
        "- Use Markdown with proper hierarchy: ## for main sections, ### for subsections\n"
        "- Lead with a 2-sentence executive snapshot on the first line\n"
        "- Use bullet points (•) for clarity; never numbered lists\n"
        "- Use **bold** for key metrics, dates, regulations and named entities\n"
        "- Maintain professional tone: business language, no filler\n"
        "- Maximum 220 words total (this is a strict limit)\n\n"
        "CONTENT STRUCTURE (include sections that have content):\n"
        "## Insight Snapshot\n"
        "[Two sentences: what is the market and the headline takeaway]\n\n"
        "## Key Trends\n"
        "• [The most important market shifts]\n\n"
        "## Competitive Landscape\n"
        "• [Competitor moves, new entrants, M&A]\n\n"
        "## Regulatory & Risk Signals\n"
        "• [Compliance / macro / geopolitical changes]\n\n"
        "## Buyer Priorities\n"
        "• [What buyers are prioritising and why]\n\n"
        "## Opportunities & Recommended Actions\n"
        "• [Opportunity implications for our team]\n"
        "• [Concrete next-step actions and owners]\n\n"
        "## Confidence Assessment\n"
        "[High / Medium / Low — single sentence reasoning]\n\n"
        "CRITICAL RULES:\n"
        "- Extract only facts from the notes; do not speculate\n"
        "- Highlight quantitative datapoints in **bold** when present\n"
        "- Be concise: every sentence must add value\n"
        "- Omit sections that have no relevant data (except Insight Snapshot)\n"
    )
    return chat_completion(
        [
            {"role": "system", "content": prompt},
            {
                "role": "user",
                "content": (
                    f"Client / Account: **{client_name}**\nFocus Region: **{region}**\n\n"
                    f"Field Intelligence Notes:\n{payload}"
                ),
            },
        ],
        temperature=0.2,
        max_tokens=550,
    )


def _generate_summary(client_name: str, region: str, answers: Dict[str, str]) -> str:
    payload = "\n".join([f"{key}: {value}" for key, value in answers.items() if value])
    prompt = (
        "You are a professional sales executive with 15+ years of experience in client relationship management and deal analysis. "
        "Your task is to create a structured, executive-ready meeting summary from sales meeting notes.\n\n"
        "FORMATTING REQUIREMENTS:\n"
        "- Use Markdown with proper hierarchy: ## for main sections, ### for subsections\n"
        "- Lead with a 2-sentence executive summary on the first line\n"
        "- Use bullet points (•) for clarity; never use numbered lists\n"
        "- Use **bold** for key metrics, dates, and names\n"
        "- Maintain professional tone: business language, no filler\n"
        "- Maximum 180 words total (this is a strict limit)\n\n"
        "CONTENT STRUCTURE (include all relevant sections):\n"
        "## Meeting Objective\n"
        "[1-2 sentences on the primary goal]\n\n"
        "## Market Insights & Competitive Landscape\n"
        "• [Key trends discussed]\n"
        "• [Competitor mentions]\n\n"
        "## Challenges & Pain Points\n"
        "• [Client's key challenges]\n\n"
        "## Opportunities & Next Steps\n"
        "• [Identified opportunities]\n"
        "• [Action items and ownership]\n\n"
        "## Client Sentiment\n"
        "[One line: positive/neutral/negative with context]\n\n"
        "CRITICAL RULES:\n"
        "- Extract only facts from the notes; avoid speculation\n"
        "- Highlight any numerical commitments, timelines, or budgets in **bold**\n"
        "- Be concise: every sentence must add value\n"
        "- Do not add external knowledge; use only provided information\n"
        "- Omit sections if no relevant data exists (except Objective)\n"
    )
    return chat_completion(
        [
            {"role": "system", "content": prompt},
            {
                "role": "user",
                "content": f"Client: **{client_name}**\nRegion: **{region}**\n\nMeeting Notes:\n{payload}",
            },
        ],
        temperature=0.2,
        max_tokens=500,
    )


def _client_picker_question(intent: str) -> IntakeQuestion:
    if intent == "market_insight":
        return IntakeQuestion(
            id="client_picker",
            section="Client Info",
            prompt=(
                "Which client or account is this market insight associated with? "
                "Pick from existing clients or enter a new one."
            ),
        )
    return IntakeQuestion(
        id="client_name",
        section="Client Info",
        prompt="Which client is this meeting about?",
    )


@router.post("/intake/start", response_model=IntakeStartResponse)
def start_intake(payload: IntakeStartRequest) -> IntakeStartResponse:
    session_id = str(uuid4())
    intent = payload.intent or "client_meeting"

    if intent == "market_insight" and not payload.client_type:
        client_type = "new"
    else:
        client_type = payload.client_type

    session = {
        "intent": intent,
        "client_type": client_type,
        "client_name": payload.client_name,
        "region": payload.region,
        "answers": {},
        "question_index": 0,
        "pending_client_picker": intent == "market_insight" and not payload.client_name,
        "pending_client_name": (
            intent != "market_insight" and not payload.client_name
        ),
        "questions": _questions_for_session(intent, client_type),
    }
    _store_session(session_id, session)

    total_steps = len(session["questions"]) + 2

    if session["pending_client_picker"]:
        return IntakeStartResponse(
            session_id=session_id,
            question=_client_picker_question(intent),
            step=1,
            total=total_steps,
        )

    if session["pending_client_name"]:
        question = IntakeQuestion(
            id="client_name",
            section="Client Info",
            prompt="What is the client name?",
        )
        return IntakeStartResponse(
            session_id=session_id, question=question, step=1, total=total_steps
        )

    question = session["questions"][0]
    return IntakeStartResponse(
        session_id=session_id, question=question, step=2, total=total_steps
    )


@router.post("/intake/next", response_model=IntakeNextResponse)
def next_question(payload: IntakeNextRequest) -> IntakeNextResponse:
    session = _get_session(payload.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    intent = session.get("intent", "client_meeting")
    total_steps = len(session["questions"]) + 2

    if session.get("pending_client_picker"):
        client_name = payload.answer.strip()
        if not client_name:
            return IntakeNextResponse(
                completed=False,
                question=_client_picker_question(intent),
                step=1,
                total=total_steps,
            )
        existing_region = _get_store().get_client_region(client_name)
        session["client_name"] = client_name
        session["client_type"] = "existing" if existing_region else "new"
        if existing_region:
            session["region"] = existing_region
        session["questions"] = _questions_for_session(intent, session["client_type"])
        total_steps = len(session["questions"]) + 2
        session["pending_client_picker"] = False
        session["question_index"] = 0
        question = session["questions"][0]
        _store_session(payload.session_id, session)
        return IntakeNextResponse(
            completed=False, question=question, step=2, total=total_steps
        )

    if session.get("pending_client_name"):
        client_name = payload.answer.strip()
        if not client_name:
            question = IntakeQuestion(
                id="client_name",
                section="Client Info",
                prompt="Please share the client name.",
            )
            return IntakeNextResponse(
                completed=False, question=question, step=1, total=total_steps
            )
        session["client_name"] = client_name
        session["pending_client_name"] = False
        if session.get("client_type") == "existing":
            session["region"] = (
                _get_store().get_client_region(client_name) or "Unknown"
            )
        session["question_index"] = 0
        question = session["questions"][0]
        _store_session(payload.session_id, session)
        return IntakeNextResponse(
            completed=False, question=question, step=2, total=total_steps
        )

    question_index = session["question_index"]
    question = session["questions"][question_index]
    session["answers"][question.id] = payload.answer.strip()

    if question.id == "region_info":
        session["region"] = _resolve_region(payload.answer.strip())

    session["question_index"] += 1
    if session["question_index"] >= len(session["questions"]):
        region = session.get("region") or "Unknown"
        client_name = session.get("client_name", "Unknown Client")
        try:
            if intent == "market_insight":
                summary_text = _generate_market_summary(
                    client_name, region, session["answers"]
                )
            else:
                summary_text = _generate_summary(
                    client_name, region, session["answers"]
                )
        except Exception:
            logger.exception("summary generation failed")
            summary_text = "Summary unavailable due to an error generating the report."
        meeting = MeetingRecord(
            meeting_id=str(uuid4()),
            client_name=client_name,
            region=region,
            timestamp=_utcnow(),
            answers=session["answers"],
            record_type=intent,
        )
        _get_store().save_meeting(meeting, summary_text=summary_text)
        _drop_session(payload.session_id)
        return IntakeNextResponse(
            completed=True, question=None, step=total_steps, total=total_steps
        )

    next_q = session["questions"][session["question_index"]]
    _store_session(payload.session_id, session)
    return IntakeNextResponse(
        completed=False,
        question=next_q,
        step=session["question_index"] + 2,
        total=total_steps,
    )


@router.post("/wiki/query", response_model=WikiQueryResponse)
def query_wiki(payload: WikiQueryRequest) -> WikiQueryResponse:
    request_id = uuid4().hex[:8]
    overall_start = time.perf_counter()
    logger.info(
        "[wiki_query %s] start question=%r client=%s region=%s",
        request_id,
        (payload.question or "")[:120],
        payload.client_name,
        payload.region,
    )

    (
        context,
        sources,
        used_fallback,
        search_ms,
        context_ms,
        audit_ms,
    ) = _build_wiki_context(payload, request_id)

    user_prompt = f"Question: {payload.question}\n\nMeeting Summaries:\n{context}"

    llm_start = time.perf_counter()
    try:
        answer = chat_completion(
            [
                {"role": "system", "content": _WIKI_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
            max_tokens=4000,
            label=f"wiki_query:{request_id}",
        )
    except Exception:
        llm_ms = (time.perf_counter() - llm_start) * 1000
        total_ms = (time.perf_counter() - overall_start) * 1000
        logger.exception(
            "[wiki_query %s] LLM call failed after %.0fms (total %.0fms)",
            request_id,
            llm_ms,
            total_ms,
        )
        raise HTTPException(
            status_code=502,
            detail="The language model is currently unavailable. Please try again.",
        )
    llm_ms = (time.perf_counter() - llm_start) * 1000

    total_ms = (time.perf_counter() - overall_start) * 1000
    logger.info(
        "[wiki_query %s] DONE total=%.0fms breakdown: search=%.0fms "
        "context=%.0fms audit=%.0fms llm=%.0fms | sources=%d fallback=%s "
        "answer_chars=%d",
        request_id,
        total_ms,
        search_ms,
        context_ms,
        audit_ms,
        llm_ms,
        len(sources),
        used_fallback,
        len(answer),
    )
    return WikiQueryResponse(answer=answer, sources=sources)


@router.post("/wiki/query/stream")
def stream_wiki_query(payload: WikiQueryRequest):
    request_id = uuid4().hex[:8]
    overall_start = time.perf_counter()
    logger.info(
        "[wiki_query %s] start question=%r client=%s region=%s (stream)",
        request_id,
        (payload.question or "")[:120],
        payload.client_name,
        payload.region,
    )

    (
        context,
        sources,
        used_fallback,
        search_ms,
        context_ms,
        audit_ms,
    ) = _build_wiki_context(payload, request_id)

    user_prompt = f"Question: {payload.question}\n\nMeeting Summaries:\n{context}"

    def _event_stream():
        llm_start = time.perf_counter()
        answer_chars = 0
        try:
            for chunk in chat_completion_stream(
                [
                    {"role": "system", "content": _WIKI_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.2,
                max_tokens=4000,
                label=f"wiki_query:{request_id}",
            ):
                answer_chars += len(chunk)
                yield chunk
        finally:
            llm_ms = (time.perf_counter() - llm_start) * 1000
            total_ms = (time.perf_counter() - overall_start) * 1000
            logger.info(
                "[wiki_query %s] DONE total=%.0fms breakdown: search=%.0fms "
                "context=%.0fms audit=%.0fms llm=%.0fms | sources=%d fallback=%s "
                "answer_chars=%d stream=True",
                request_id,
                total_ms,
                search_ms,
                context_ms,
                audit_ms,
                llm_ms,
                len(sources),
                used_fallback,
                answer_chars,
            )

    headers = {"X-Wiki-Sources": ",".join(sources)} if sources else {}
    return StreamingResponse(_event_stream(), media_type="text/plain", headers=headers)
