"""Core business logic for database matching, AI fallback, swap, and review."""

from __future__ import annotations

import logging
import random
from typing import Dict, List, Optional, Sequence, Set, Tuple

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import Question
from question_generator import (
    GeminiGenerationError,
    generate_questions_with_gemini,
    is_gemini_configured,
    normalize_question_text,
)
from schemas import (
    GeneratePaperRequest,
    GeneratePaperResponse,
    QuestionOut,
    QuestionReviewResponse,
    SubjectUnitsItem,
    SwapQuestionRequest,
    SwapQuestionResponse,
)

logger = logging.getLogger(__name__)


def _query_matching_approved_questions(
    db: Session,
    subject: str,
    unit: str,
    marks: int,
    difficulty: str,
    exclude_ids: Optional[Set[int]] = None,
) -> List[Question]:
    """Fetch approved bank questions matching subject, unit, marks, and difficulty.

    Subject and unit comparisons are case-insensitive and trimmed so teachers
    get reliable matches even if capitalization differs slightly.
    """
    query = db.query(Question).filter(
        Question.review_status == "approved",
        func.lower(func.trim(Question.subject)) == subject.strip().lower(),
        func.lower(func.trim(Question.unit)) == unit.strip().lower(),
        Question.marks == marks,
        Question.difficulty == difficulty,
    )
    if exclude_ids:
        query = query.filter(~Question.id.in_(exclude_ids))
    return query.all()


def _deduplicate_questions(
    questions: Sequence[Question],
    excluded_texts: Optional[Set[str]] = None,
) -> List[Question]:
    """Keep only unique question texts, ignoring case and extra whitespace."""
    seen: Set[str] = set(excluded_texts or set())
    unique: List[Question] = []
    for item in questions:
        norm = normalize_question_text(item.question)
        if not norm or norm in seen:
            continue
        seen.add(norm)
        unique.append(item)
    return unique


def _persist_ai_questions(
    db: Session,
    subject: str,
    unit: str,
    marks: int,
    difficulty: str,
    ai_items,
) -> List[Question]:
    """Save validated Gemini questions with source='ai_generated' and pending review."""
    saved: List[Question] = []
    for item in ai_items:
        new_question = Question(
            subject=subject.strip(),
            unit=unit.strip(),
            question=item.question.strip(),
            answer=item.answer.strip(),
            marks=marks,
            difficulty=difficulty,
            source="ai_generated",
            review_status="pending",
        )
        db.add(new_question)
        try:
            db.commit()
            db.refresh(new_question)
            saved.append(new_question)
        except IntegrityError:
            db.rollback()
            logger.info("Skipped duplicate AI-generated question for %s / %s", subject, unit)
    return saved


def generate_paper(db: Session, request: GeneratePaperRequest) -> GeneratePaperResponse:
    """Build a question paper prioritizing approved DB questions with Gemini fallback."""
    matching_db = _query_matching_approved_questions(
        db=db,
        subject=request.subject,
        unit=request.unit,
        marks=request.marks,
        difficulty=request.difficulty,
    )
    unique_db = _deduplicate_questions(matching_db)

    if len(unique_db) > request.number_of_questions:
        selected_db = random.sample(unique_db, request.number_of_questions)
    else:
        selected_db = list(unique_db)

    missing_count = request.number_of_questions - len(selected_db)
    warnings: List[str] = []
    ai_questions: List[Question] = []
    ai_used = False

    if missing_count > 0:
        existing_texts = [q.question for q in selected_db]
        if not request.syllabus_text or len(request.syllabus_text.strip()) < 15:
            warnings.append(
                f"Found {len(selected_db)} matching database question(s); "
                f"{missing_count} more needed. Paste syllabus or notes (at least 15 characters) "
                "so Gemini AI can generate the missing question(s)."
            )
        elif not is_gemini_configured():
            warnings.append(
                f"Found {len(selected_db)} matching database question(s); "
                f"{missing_count} more needed, but GEMINI_API_KEY is not configured in backend/.env. "
                "Add a valid key to enable AI fallback generation."
            )
        else:
            try:
                generated_items = generate_questions_with_gemini(
                    subject=request.subject,
                    unit=request.unit,
                    syllabus_text=request.syllabus_text,
                    count=missing_count,
                    marks=request.marks,
                    difficulty=request.difficulty,
                    existing_questions=existing_texts,
                )
                ai_questions = _persist_ai_questions(
                    db=db,
                    subject=request.subject,
                    unit=request.unit,
                    marks=request.marks,
                    difficulty=request.difficulty,
                    ai_items=generated_items,
                )
                ai_used = len(ai_questions) > 0
                if len(ai_questions) < missing_count:
                    shortfall = missing_count - len(ai_questions)
                    warnings.append(
                        f"Gemini returned {len(ai_questions)} unique new question(s) out of "
                        f"{missing_count} missing ({shortfall} could not be added due to duplicates "
                        "or validation)."
                    )
            except GeminiGenerationError as exc:
                warnings.append(str(exc))

    all_questions: List[Question] = selected_db + ai_questions
    db_count = len(selected_db)
    ai_count = len(ai_questions)
    pending_count = sum(1 for q in all_questions if q.review_status == "pending")
    total_marks = sum(q.marks for q in all_questions)

    if len(all_questions) == 0:
        message = (
            "No matching questions could be found or generated for the selected criteria. "
            "Check the warnings below."
        )
    elif ai_count == 0 and len(all_questions) == request.number_of_questions:
        message = (
            f"Generated {len(all_questions)} question(s) entirely from the existing question database."
        )
    elif ai_count > 0 and len(all_questions) == request.number_of_questions:
        message = (
            f"Generated {len(all_questions)} question(s): {db_count} from database and "
            f"{ai_count} AI-generated for your review."
        )
    else:
        message = (
            f"Generated {len(all_questions)} of {request.number_of_questions} requested question(s) "
            f"({db_count} from database, {ai_count} AI-generated)."
        )

    return GeneratePaperResponse(
        subject=request.subject,
        unit=request.unit,
        marks_per_question=request.marks,
        difficulty=request.difficulty,
        requested_count=request.number_of_questions,
        generated_count=len(all_questions),
        total_marks=total_marks,
        database_count=db_count,
        ai_generated_count=ai_count,
        pending_review_count=pending_count,
        ai_used=ai_used,
        questions=[QuestionOut.model_validate(q) for q in all_questions],
        warnings=warnings,
        message=message,
    )


def swap_question(db: Session, request: SwapQuestionRequest) -> SwapQuestionResponse:
    """Replace exactly one question while preserving subject, unit, marks, and difficulty."""
    excluded_ids: Set[int] = set(request.exclude_ids)
    if request.current_question_id is not None:
        excluded_ids.add(request.current_question_id)

    excluded_texts: Set[str] = {
        normalize_question_text(text) for text in request.exclude_questions if text and text.strip()
    }
    raw_existing_texts: List[str] = [
        text.strip() for text in request.exclude_questions if text and text.strip()
    ]

    # Ensure the question being replaced is never re-selected even if caller omitted its text
    if request.current_question_id is not None:
        current_row = db.get(Question, request.current_question_id)
        if current_row is not None:
            norm = normalize_question_text(current_row.question)
            if norm and norm not in excluded_texts:
                excluded_texts.add(norm)
                raw_existing_texts.append(current_row.question.strip())

    # 1. Try approved database candidates first
    candidates = _query_matching_approved_questions(
        db=db,
        subject=request.subject,
        unit=request.unit,
        marks=request.marks,
        difficulty=request.difficulty,
        exclude_ids=excluded_ids,
    )
    unique_candidates = _deduplicate_questions(candidates, excluded_texts=excluded_texts)

    if unique_candidates:
        replacement = random.choice(unique_candidates)
        return SwapQuestionResponse(
            success=True,
            question=QuestionOut.model_validate(replacement),
            replacement_source="database",
            used_ai=False,
            message=(
                f"Swapped using a matching database question "
                f"({request.unit}, {request.marks} marks, {request.difficulty})."
            ),
        )

    # 2. Fall back to Gemini API using the original syllabus/notes
    if not request.syllabus_text or len(request.syllabus_text.strip()) < 15:
        return SwapQuestionResponse(
            success=False,
            question=None,
            replacement_source=None,
            used_ai=False,
            message=(
                "No other matching database question is available for "
                f"{request.subject} / {request.unit} ({request.marks} marks, {request.difficulty}). "
                "Paste syllabus/notes in the form so Gemini AI can generate a replacement."
            ),
        )

    if not is_gemini_configured():
        return SwapQuestionResponse(
            success=False,
            question=None,
            replacement_source=None,
            used_ai=False,
            message=(
                "No other matching database question is available, and GEMINI_API_KEY is not "
                "configured in backend/.env. Original question retained."
            ),
        )

    try:
        ai_items = generate_questions_with_gemini(
            subject=request.subject,
            unit=request.unit,
            syllabus_text=request.syllabus_text,
            count=1,
            marks=request.marks,
            difficulty=request.difficulty,
            existing_questions=raw_existing_texts,
        )
    except GeminiGenerationError as exc:
        return SwapQuestionResponse(
            success=False,
            question=None,
            replacement_source=None,
            used_ai=False,
            message=f"{exc} Original question retained.",
        )

    saved = _persist_ai_questions(
        db=db,
        subject=request.subject,
        unit=request.unit,
        marks=request.marks,
        difficulty=request.difficulty,
        ai_items=ai_items,
    )
    if not saved:
        return SwapQuestionResponse(
            success=False,
            question=None,
            replacement_source=None,
            used_ai=False,
            message=(
                "Gemini generated a question that already exists in the database. "
                "Original question retained."
            ),
        )

    replacement = saved[0]
    return SwapQuestionResponse(
        success=True,
        question=QuestionOut.model_validate(replacement),
        replacement_source="ai_generated",
        used_ai=True,
        message=(
            "No unused database match was found, so Gemini generated a new replacement question "
            "for your review."
        ),
    )


def approve_question(db: Session, question_id: int) -> QuestionReviewResponse:
    """Approve an AI-generated question so it becomes reusable in future papers."""
    question = db.get(Question, question_id)
    if question is None:
        raise LookupError(f"Question with id {question_id} was not found.")

    if question.review_status == "approved":
        return QuestionReviewResponse(
            id=question.id,
            status="approved",
            deleted=False,
            message="Question is already approved and saved in the database.",
            question=QuestionOut.model_validate(question),
        )

    question.review_status = "approved"
    db.commit()
    db.refresh(question)

    return QuestionReviewResponse(
        id=question.id,
        status="approved",
        deleted=False,
        message="AI-generated question approved and saved to the reusable question bank.",
        question=QuestionOut.model_validate(question),
    )


def reject_question(db: Session, question_id: int) -> QuestionReviewResponse:
    """Reject and delete a pending AI-generated question from the database."""
    question = db.get(Question, question_id)
    if question is None:
        raise LookupError(f"Question with id {question_id} was not found.")

    if question.source == "database":
        raise ValueError(
            "Core database questions cannot be rejected through the AI review workflow."
        )

    db.delete(question)
    db.commit()

    return QuestionReviewResponse(
        id=question_id,
        status="rejected",
        deleted=True,
        message="AI-generated question rejected and removed from the database.",
        question=None,
    )


def list_subjects_and_units(db: Session) -> List[SubjectUnitsItem]:
    """Return available approved subjects, units, and marks for form autocomplete."""
    rows = (
        db.query(Question.subject, Question.unit, Question.marks)
        .filter(Question.review_status == "approved")
        .all()
    )
    grouped: Dict[str, Tuple[Set[str], Set[int], int]] = {}
    for subject, unit, marks in rows:
        entry = grouped.setdefault(subject, (set(), set(), 0))
        entry[0].add(unit)
        entry[1].add(marks)
        grouped[subject] = (entry[0], entry[1], entry[2] + 1)

    result: List[SubjectUnitsItem] = []
    for subject in sorted(grouped.keys()):
        units, marks_set, count = grouped[subject]
        result.append(
            SubjectUnitsItem(
                subject=subject,
                units=sorted(units),
                marks_options=sorted(marks_set),
                question_count=count,
            )
        )
    return result


def list_questions(
    db: Session,
    subject: Optional[str] = None,
    unit: Optional[str] = None,
    marks: Optional[int] = None,
    difficulty: Optional[str] = None,
    source: Optional[str] = None,
    review_status: Optional[str] = None,
) -> List[QuestionOut]:
    """List questions with optional filters for debugging or bank inspection."""
    query = db.query(Question)
    if subject:
        query = query.filter(func.lower(func.trim(Question.subject)) == subject.strip().lower())
    if unit:
        query = query.filter(func.lower(func.trim(Question.unit)) == unit.strip().lower())
    if marks is not None:
        query = query.filter(Question.marks == marks)
    if difficulty:
        query = query.filter(func.lower(Question.difficulty) == difficulty.strip().lower())
    if source:
        query = query.filter(Question.source == source)
    if review_status:
        query = query.filter(Question.review_status == review_status)

    rows = query.order_by(Question.subject.asc(), Question.unit.asc(), Question.id.asc()).all()
    return [QuestionOut.model_validate(row) for row in rows]
