"""Google Gemini API integration and strict validation for Paper Craft AI.

Security note:
    The Gemini API key is loaded exclusively on the backend from environment
    variables (backend/.env or OS environment). It is never exposed to React.
"""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import List, Optional, Sequence

from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

from schemas import DifficultyLevel, GeneratedQuestionBatch, GeneratedQuestionItem


class _GeminiQuestionItem(BaseModel):
    """Minimal schema sent to Gemini structured output (avoids Optional/anyOf quirks)."""

    question: str
    answer: str


class _GeminiQuestionBatch(BaseModel):
    """Top-level schema sent to Gemini structured output."""

    questions: List[_GeminiQuestionItem]

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
_PLACEHOLDER_KEYS = {
    "",
    "your_gemini_api_key_here",
    "your-api-key-here",
    "replace_me",
}


class GeminiGenerationError(Exception):
    """Raised when Gemini cannot generate valid questions."""


def get_gemini_api_key() -> str:
    """Return the configured Gemini API key (empty string if unset/placeholder)."""
    load_dotenv(BASE_DIR / ".env", override=False)
    key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if key.lower() in _PLACEHOLDER_KEYS:
        return ""
    return key


def get_gemini_model() -> str:
    """Return the configured Gemini model name from environment variables."""
    load_dotenv(BASE_DIR / ".env", override=False)
    model = (os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()
    return model or DEFAULT_GEMINI_MODEL


def is_gemini_configured() -> bool:
    """Return True when a non-placeholder Gemini API key is available."""
    return bool(get_gemini_api_key())


def normalize_question_text(text: str) -> str:
    """Normalize question text for reliable duplicate comparison."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip().lower())
    return cleaned.rstrip("?.! ")


def _strip_markdown_fences(raw_text: str) -> str:
    """Remove accidental ```json ... ``` markdown wrappers from model output."""
    text = (raw_text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _build_prompt(
    subject: str,
    unit: str,
    syllabus_text: str,
    count: int,
    marks: int,
    difficulty: DifficultyLevel,
    existing_questions: Sequence[str],
) -> str:
    """Construct a strict grounding prompt for Gemini."""
    existing_block = (
        "\n".join(f"- {q.strip()}" for q in existing_questions if q.strip())
        if existing_questions
        else "(None yet)"
    )

    difficulty_guidance = {
        "Easy": "Recall, definitions, basic terminology, or simple direct explanations.",
        "Medium": "Conceptual understanding, comparisons, working steps, or short applications.",
        "Hard": "Deep analysis, design tradeoffs, complex problem-solving, or multi-step reasoning.",
    }[difficulty]

    return f"""You are an experienced academic exam-paper setter.

Generate EXACTLY {count} unique exam question(s) using ONLY the teacher-provided syllabus/notes below.

STRICT RULES:
1. Ground EVERY question and answer STRICTLY in the provided SYLLABUS / NOTES.
2. Do NOT introduce unrelated topics, chapters, algorithms, or facts outside the provided material.
3. Match the metadata exactly:
   - Subject: {subject}
   - Unit: {unit}
   - Marks per question: {marks}
   - Difficulty level: {difficulty} ({difficulty_guidance})
4. Ensure each question is clear, unambiguous, properly scoped for {marks} mark(s), and includes a concise, accurate suggested answer derived from the notes.
5. Do NOT repeat, paraphrase, or overlap with ANY question listed under EXISTING QUESTIONS.
6. Do NOT generate duplicate questions within this batch.
7. Return ONLY valid JSON matching the requested schema with a top-level "questions" array of length {count}.

EXISTING QUESTIONS TO AVOID:
{existing_block}

SYLLABUS / NOTES:
\"\"\"
{syllabus_text.strip()}
\"\"\"
"""


def _format_api_error(exc: Exception) -> str:
    """Convert low-level Gemini SDK exceptions into safe, user-friendly messages."""
    raw = str(exc)
    lower = raw.lower()
    if "api_key" in lower or "api key" in lower or "unauthenticated" in lower or "401" in lower:
        return (
            "Gemini API authentication failed. Verify that GEMINI_API_KEY in backend/.env "
            "is valid and active."
        )
    if "quota" in lower or "resource_exhausted" in lower or "429" in lower or "rate limit" in lower:
        return (
            "Gemini API rate limit or quota was exceeded. Please wait a moment and try again, "
            "or check your Google AI Studio quota."
        )
    if "permission" in lower or "403" in lower:
        return (
            "Gemini API denied access (403). Check your API key permissions and model availability."
        )
    if "not found" in lower or "404" in lower:
        return (
            f"Configured Gemini model '{get_gemini_model()}' was not found. "
            "Check GEMINI_MODEL in backend/.env."
        )
    if "timeout" in lower or "connect" in lower or "network" in lower or "dns" in lower:
        return "Could not reach the Gemini API due to a network error. Please check your connection."
    return "Gemini API request failed unexpectedly. Please try again later."


def _parse_and_validate_response(
    response,
    expected_marks: int,
    expected_difficulty: DifficultyLevel,
    existing_questions: Sequence[str],
    max_count: int,
) -> List[GeneratedQuestionItem]:
    """Validate structured Gemini output with Pydantic and enforce uniqueness."""
    parsed_batch: Optional[GeneratedQuestionBatch] = None

    raw_parsed = getattr(response, "parsed", None)
    if isinstance(raw_parsed, (_GeminiQuestionBatch, GeneratedQuestionBatch)):
        parsed_batch = GeneratedQuestionBatch.model_validate(raw_parsed.model_dump())
    elif isinstance(raw_parsed, dict):
        try:
            parsed_batch = GeneratedQuestionBatch.model_validate(raw_parsed)
        except ValidationError as exc:
            logger.warning("Gemini parsed dict failed validation: %s", exc)

    if parsed_batch is None:
        raw_text = getattr(response, "text", None) or ""
        cleaned_text = _strip_markdown_fences(raw_text)
        if not cleaned_text:
            raise GeminiGenerationError(
                "Gemini returned an empty response. Please try again with clearer syllabus notes."
            )
        try:
            payload = json.loads(cleaned_text)
            parsed_batch = GeneratedQuestionBatch.model_validate(payload)
        except (json.JSONDecodeError, ValidationError) as exc:
            logger.warning("Gemini raw text validation failed: %s", exc)
            raise GeminiGenerationError(
                "Gemini returned data that did not match the required question format. "
                "No unvalidated AI output was saved."
            ) from exc

    seen_texts = {normalize_question_text(q) for q in existing_questions if q and q.strip()}
    validated_items: List[GeneratedQuestionItem] = []

    for item in parsed_batch.questions:
        norm = normalize_question_text(item.question)
        if not norm or norm in seen_texts:
            continue
        seen_texts.add(norm)
        validated_items.append(
            GeneratedQuestionItem(
                question=item.question.strip(),
                answer=item.answer.strip(),
                marks=expected_marks,
                difficulty=expected_difficulty,
            )
        )
        if len(validated_items) >= max_count:
            break

    if not validated_items:
        raise GeminiGenerationError(
            "Gemini did not return any new unique questions distinct from those already in the paper."
        )

    return validated_items


def generate_questions_with_gemini(
    subject: str,
    unit: str,
    syllabus_text: str,
    count: int,
    marks: int,
    difficulty: DifficultyLevel,
    existing_questions: Optional[Sequence[str]] = None,
) -> List[GeneratedQuestionItem]:
    """Generate `count` grounded exam questions from teacher-supplied syllabus notes.

    Raises:
        GeminiGenerationError: When the API key is missing, SDK is unavailable,
            the API call fails, or the returned output fails validation.
    """
    if count <= 0:
        return []

    if not syllabus_text or len(syllabus_text.strip()) < 15:
        raise GeminiGenerationError(
            "Please paste sufficient syllabus content or notes (at least 15 characters) "
            "so Gemini can generate grounded questions."
        )

    api_key = get_gemini_api_key()
    if not api_key:
        raise GeminiGenerationError(
            "GEMINI_API_KEY is not configured in backend/.env. "
            "Add a valid Google Gemini API key to enable AI fallback generation."
        )

    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise GeminiGenerationError(
            "The official 'google-genai' SDK is not installed. "
            "Run 'pip install -r requirements.txt' in the backend folder."
        ) from exc

    model_name = get_gemini_model()
    prompt = _build_prompt(
        subject=subject,
        unit=unit,
        syllabus_text=syllabus_text,
        count=count,
        marks=marks,
        difficulty=difficulty,
        existing_questions=existing_questions or [],
    )

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=_GeminiQuestionBatch,
                temperature=0.3,
            ),
        )
    except Exception as exc:
        logger.error("Gemini API call failed: %s", type(exc).__name__)
        raise GeminiGenerationError(_format_api_error(exc)) from exc

    return _parse_and_validate_response(
        response=response,
        expected_marks=marks,
        expected_difficulty=difficulty,
        existing_questions=existing_questions or [],
        max_count=count,
    )
