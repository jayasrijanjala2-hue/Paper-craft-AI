"""FastAPI entry point for the Paper Craft AI backend."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from database import SessionLocal, get_db, init_db
from document_extractor import extract_document_text
from models import Question
from question_generator import get_gemini_model, is_gemini_configured
from question_service import (
    approve_question,
    generate_paper,
    list_questions,
    list_subjects_and_units,
    reject_question,
    swap_question,
)
from schemas import (
    GeneratePaperRequest,
    GeneratePaperResponse,
    HealthResponse,
    QuestionOut,
    QuestionReviewResponse,
    SubjectUnitsItem,
    SwapQuestionRequest,
    SwapQuestionResponse,
)
from seed import seed_database

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("paper_craft_ai")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite tables and insert sample seed questions on startup."""
    init_db()
    db = SessionLocal()
    try:
        inserted = seed_database(db)
        if inserted:
            logger.info("Seeded %d sample question(s) into SQLite.", inserted)
    finally:
        db.close()
    yield


app = FastAPI(
    title="Paper Craft AI API",
    description=(
        "AI-powered question paper generator that prioritizes SQLite bank questions "
        "and falls back to Google Gemini strictly grounded in teacher-provided syllabus/notes."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

_raw_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
allowed_origins = [origin.strip() for origin in _raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/api/documents/extract", tags=["Documents"])
async def extract_document(file: UploadFile = File(...)):
    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The uploaded file is empty.")
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="The uploaded file exceeds 10 MB.")
    try:
        text = extract_document_text(file.filename or "", content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    if len(text) < 15:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No readable text could be extracted from this document.",
        )
    return {"filename": file.filename, "text": text[:25000], "character_count": len(text)}


@app.get("/api/health", response_model=HealthResponse, tags=["System"])
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """Verify API health, SQLite connectivity, question counts, and Gemini configuration."""
    db_ok = True
    approved_count = 0
    pending_count = 0
    try:
        db.execute(text("SELECT 1"))
        approved_count = db.query(Question).filter(Question.review_status == "approved").count()
        pending_count = db.query(Question).filter(Question.review_status == "pending").count()
    except Exception:
        logger.exception("Database health check failed")
        db_ok = False

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        database_connected=db_ok,
        approved_questions=approved_count,
        pending_ai_questions=pending_count,
        gemini_configured=is_gemini_configured(),
        gemini_model=get_gemini_model(),
    )


@app.get("/api/questions/subjects", response_model=List[SubjectUnitsItem], tags=["Questions"])
def get_subjects_and_units(db: Session = Depends(get_db)) -> List[SubjectUnitsItem]:
    """List approved subjects and units available in the database for quick selection."""
    return list_subjects_and_units(db)


@app.get("/api/questions", response_model=List[QuestionOut], tags=["Questions"])
def get_questions(
    subject: Optional[str] = Query(default=None),
    unit: Optional[str] = Query(default=None),
    marks: Optional[int] = Query(default=None, ge=1),
    difficulty: Optional[str] = Query(default=None),
    source: Optional[str] = Query(default=None),
    review_status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[QuestionOut]:
    """Inspect questions in the database with optional filters."""
    return list_questions(
        db=db,
        subject=subject,
        unit=unit,
        marks=marks,
        difficulty=difficulty,
        source=source,
        review_status=review_status,
    )


@app.post(
    "/api/papers/generate",
    response_model=GeneratePaperResponse,
    status_code=status.HTTP_200_OK,
    tags=["Paper Generation"],
)
def generate_question_paper(
    payload: GeneratePaperRequest,
    db: Session = Depends(get_db),
) -> GeneratePaperResponse:
    """Generate a paper from DB questions, using Gemini AI only for missing questions."""
    return generate_paper(db=db, request=payload)


@app.post(
    "/api/questions/swap",
    response_model=SwapQuestionResponse,
    status_code=status.HTTP_200_OK,
    tags=["Paper Generation"],
)
def swap_single_question(
    payload: SwapQuestionRequest,
    db: Session = Depends(get_db),
) -> SwapQuestionResponse:
    """Replace one question with a different question preserving subject, unit, marks, and difficulty."""
    return swap_question(db=db, request=payload)


@app.post(
    "/api/questions/{question_id}/approve",
    response_model=QuestionReviewResponse,
    status_code=status.HTTP_200_OK,
    tags=["AI Review"],
)
def approve_ai_question(
    question_id: int,
    db: Session = Depends(get_db),
) -> QuestionReviewResponse:
    """Approve an AI-generated question so it is saved in the reusable question bank."""
    try:
        return approve_question(db=db, question_id=question_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@app.post(
    "/api/questions/{question_id}/reject",
    response_model=QuestionReviewResponse,
    status_code=status.HTTP_200_OK,
    tags=["AI Review"],
)
def reject_ai_question(
    question_id: int,
    db: Session = Depends(get_db),
) -> QuestionReviewResponse:
    """Reject an AI-generated question and remove it from the database."""
    try:
        return reject_question(db=db, question_id=question_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
