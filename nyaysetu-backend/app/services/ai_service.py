"""
NyayaSetu AI Service — OpenAI integration for legal queries and FIR generation.
Falls back to structured placeholder if OPENAI_API_KEY is not set.
"""
import json
import logging
from openai import AsyncOpenAI
from app.config import settings

logger = logging.getLogger(__name__)

# Initialize client lazily — only if key is present
_client: AsyncOpenAI | None = None

def _get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        if not settings.OPENAI_API_KEY:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        _client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
    return _client


LEGAL_QA_SYSTEM_PROMPT = """You are NyayaSetu AI — an expert Indian legal assistant.

RULES:
- Answer ONLY about Indian law (BNS, BNSS, BSA, IPC, CrPC, Constitution, etc.)
- Always cite specific legal sections where applicable.
- If the question is outside Indian law, politely decline.
- Be concise but thorough.
- Use simple language that a citizen can understand.

Respond in this JSON format ONLY:
{
  "response": "<your detailed legal answer>",
  "sources": ["<Section X of BNS>", "<Article Y of Constitution>"]
}
"""


FIR_GENERATION_SYSTEM_PROMPT = """You are NyayaSetu FIR Generator — an expert at drafting First Information Reports under Indian law.

Given a complaint description, you MUST produce a structured FIR output.

RULES:
- Extract all relevant facts from the complaint.
- Map the incident to applicable BNS (Bharatiya Nyaya Sanhita) sections.
- If BNS sections are unclear, use the closest matching IPC equivalents and note the BNS mapping.
- Provide a clear incident summary suitable for an official FIR document.
- Suggest recommended next actions for the complainant.

Respond in this JSON format ONLY:
{
  "incident_summary": "<detailed narrative of the incident suitable for FIR>",
  "mapped_bns_sections": ["BNS Section XXX - <short description>"],
  "legal_reasoning": "<why these sections apply>",
  "recommended_actions": ["<action 1>", "<action 2>"]
}
"""


async def legal_qa(query: str) -> dict:
    """
    Process a legal question through RAG pipeline:
    1. Retrieve relevant legal context from FAISS
    2. Pass context + query to OpenAI LLM
    3. Return structured response
    Falls back to retrieval-only if API key missing.
    """
    # Step 1: RAG Retrieval (always runs — no API key needed)
    from app.services.rag_service import retrieve
    retrieved_docs = retrieve(query, top_k=3)

    # Build context block from retrieved documents
    context_block = ""
    retrieved_sources = []
    for doc in retrieved_docs:
        context_block += f"\n---\n[{doc['section']}] {doc['title']}\n{doc['content']}\n"
        retrieved_sources.append(f"{doc['section']} — {doc['title']} (relevance: {doc['score']:.2f})")

    # Step 2: If no API key, return retrieval results as fallback
    if not settings.OPENAI_API_KEY:
        if retrieved_docs:
            fallback_text = f"Based on the NyayaSetu legal knowledge base, here are the most relevant sections for your query:\n\n"
            for doc in retrieved_docs:
                fallback_text += f"📌 **{doc['title']}**\n{doc['content'][:300]}...\n\n"
            fallback_text += "\n⚠️ For detailed AI analysis, configure OPENAI_API_KEY."
        else:
            fallback_text = f"[AI Offline] No relevant legal context found for: '{query}'. Configure OPENAI_API_KEY for full analysis."
        return {
            "response": fallback_text,
            "sources": retrieved_sources
        }

    # Step 3: LLM generation with retrieved context
    try:
        client = _get_client()

        rag_prompt = f"""You are NyayaSetu AI — an expert Indian legal assistant.

LEGAL CONTEXT (retrieved from NyayaSetu knowledge base):
{context_block}

RULES:
- Use the LEGAL CONTEXT above to ground your answer.
- Cite specific sections from the context.
- If the context doesn't fully answer the question, say so clearly.
- Answer ONLY about Indian law.
- Use simple language that a citizen can understand.

Respond in this JSON format ONLY:
{{
  "response": "<your detailed legal answer grounded in the context above>",
  "sources": ["<Section X of BNS>", "<Article Y of Constitution>"]
}}"""

        completion = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": rag_prompt},
                {"role": "user", "content": query}
            ],
            temperature=0.3,
            max_tokens=1500,
            response_format={"type": "json_object"}
        )

        raw = completion.choices[0].message.content
        parsed = json.loads(raw)

        # Merge LLM sources with retrieved sources for transparency
        llm_sources = parsed.get("sources", [])
        all_sources = list(dict.fromkeys(llm_sources + retrieved_sources))  # deduplicated, order preserved

        return {
            "response": parsed.get("response", raw),
            "sources": all_sources
        }

    except json.JSONDecodeError:
        return {
            "response": completion.choices[0].message.content,
            "sources": retrieved_sources
        }
    except Exception as e:
        logger.error(f"OpenAI legal_qa failed: {e}")
        # Fallback to retrieval only
        if retrieved_docs:
            fallback_text = "AI generation failed, but here are relevant legal sections:\n\n"
            for doc in retrieved_docs:
                fallback_text += f"📌 {doc['title']}: {doc['content'][:200]}...\n\n"
            return {"response": fallback_text, "sources": retrieved_sources}
        return {
            "response": f"AI service error. Please try again. ({type(e).__name__})",
            "sources": []
        }


async def generate_fir_content(complaint_description: str, complaint_title: str = "") -> dict:
    """
    Generate FIR content from a complaint description using OpenAI.
    Returns dict with 'incident_summary', 'mapped_bns_sections', 'legal_reasoning', 'recommended_actions'.
    Falls back to basic extraction if API key missing.
    """
    if not settings.OPENAI_API_KEY:
        return {
            "incident_summary": complaint_description,
            "mapped_bns_sections": ["BNS Section 316 - Theft (placeholder)"],
            "legal_reasoning": "AI service offline — sections are placeholders. Configure OPENAI_API_KEY for real analysis.",
            "recommended_actions": ["Visit the nearest police station", "Preserve any evidence"]
        }

    try:
        client = _get_client()

        user_prompt = f"""Complaint Title: {complaint_title}
Complaint Description: {complaint_description}

Generate a structured FIR from this complaint."""

        completion = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": FIR_GENERATION_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.2,
            max_tokens=2000,
            response_format={"type": "json_object"}
        )

        raw = completion.choices[0].message.content
        parsed = json.loads(raw)

        return {
            "incident_summary": parsed.get("incident_summary", complaint_description),
            "mapped_bns_sections": parsed.get("mapped_bns_sections", []),
            "legal_reasoning": parsed.get("legal_reasoning", ""),
            "recommended_actions": parsed.get("recommended_actions", [])
        }

    except json.JSONDecodeError:
        return {
            "incident_summary": complaint_description,
            "mapped_bns_sections": [],
            "legal_reasoning": "AI returned non-parseable response.",
            "recommended_actions": ["Visit nearest police station"]
        }
    except Exception as e:
        logger.error(f"OpenAI generate_fir failed: {e}")
        return {
            "incident_summary": complaint_description,
            "mapped_bns_sections": ["Error generating sections"],
            "legal_reasoning": f"AI error: {type(e).__name__}",
            "recommended_actions": ["Visit nearest police station", "Consult a lawyer"]
        }
