"""Automated API tests for Paper Craft AI covering core workflows and edge cases.

Run from the backend folder:
    pytest -v
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure backend modules are importable when pytest runs from backend/ or repo root
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import database  # noqa: E402
import main as main_module  # noqa: E402
import question_generator  # noqa: E402
import question_service  # noqa: E402
from models import Question  # noqa: E402
from schemas import GeneratedQuestionItem  # noqa: E402
from seed import seed_database  # noqa: E402

SAMPLE_SYLLABUS = (
    "Unit 1 covers static arrays, dynamic arrays with capacity doubling, amortized analysis, "
    "singly linked lists, doubly linked lists, circular linked lists, and Floyd cycle detection."
)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Provide a FastAPI TestClient backed by a fresh temporary SQLite database."""
    db_file = tmp_path / "test_paper_craft.db"
    test_engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=test_engine, future=True
    )

    monkeypatch.setattr(database, "engine", test_engine)
    monkeypatch.setattr(database, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(main_module, "SessionLocal", TestingSessionLocal)

    database.Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
    seed_database(db)
    db.close()

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    main_module.app.dependency_overrides[database.get_db] = override_get_db

    with TestClient(main_module.app) as test_client:
        yield test_client

    main_module.app.dependency_overrides.clear()
    test_engine.dispose()


def test_health_endpoint(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["database_connected"] is True
    assert data["approved_questions"] >= 20


def test_generate_paper_database_only(client):
    """Scenario 1: Enough matching DB questions exist."""
    res = client.post(
        "/api/papers/generate",
        json={
            "subject": "Data Structures",
            "unit": "Unit 1",
            "syllabus_text": "",
            "number_of_questions": 3,
            "marks": 5,
            "difficulty": "Medium",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["generated_count"] == 3
    assert data["database_count"] == 3
    assert data["ai_generated_count"] == 0
    assert data["total_marks"] == 15
    assert data["ai_used"] is False
    assert len({q["id"] for q in data["questions"]}) == 3
    assert all(q["source"] == "database" for q in data["questions"])


def test_generate_paper_partial_db_without_api_key(client, monkeypatch):
    """Scenario 2 & 14: Partial DB match when no Gemini API key is configured."""
    monkeypatch.setattr(question_service, "is_gemini_configured", lambda: False)
    res = client.post(
        "/api/papers/generate",
        json={
            "subject": "Data Structures",
            "unit": "Unit 1",
            "syllabus_text": SAMPLE_SYLLABUS,
            "number_of_questions": 4,
            "marks": 10,
            "difficulty": "Hard",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["database_count"] == 2
    assert data["ai_generated_count"] == 0
    assert data["total_marks"] == 20
    assert any("GEMINI_API_KEY" in w for w in data["warnings"])


def test_generate_paper_with_ai_fallback_approve_and_reject(client, monkeypatch):
    """Scenarios 3, 4, 5, 6: Gemini generates missing items; approve saves, reject deletes."""
    monkeypatch.setattr(question_service, "is_gemini_configured", lambda: True)

    def fake_gemini(subject, unit, syllabus_text, count, marks, difficulty, existing_questions):
        assert count == 2
        assert marks == 10
        assert difficulty == "Hard"
        return [
            GeneratedQuestionItem(
                question="Analyze the memory fragmentation tradeoffs between dynamic arrays and doubly linked lists during frequent insertions.",
                answer="Dynamic arrays minimize per-element overhead but may waste up to 50% reserved capacity and incur copy bursts; doubly linked lists avoid bulk copies but add two pointers per node and reduce cache locality.",
                marks=10,
                difficulty="Hard",
            ),
            GeneratedQuestionItem(
                question="Compare circular linked lists and singly linked lists for implementing round-robin schedulers, including edge-case handling.",
                answer="Circular lists let the scheduler advance continuously from tail to head without null checks, whereas singly linked lists require explicit wrap-around to head.",
                marks=10,
                difficulty="Hard",
            ),
        ]

    monkeypatch.setattr(question_service, "generate_questions_with_gemini", fake_gemini)

    gen = client.post(
        "/api/papers/generate",
        json={
            "subject": "Data Structures",
            "unit": "Unit 1",
            "syllabus_text": SAMPLE_SYLLABUS,
            "number_of_questions": 4,
            "marks": 10,
            "difficulty": "Hard",
        },
    )
    assert gen.status_code == 200
    data = gen.json()
    assert data["database_count"] == 2
    assert data["ai_generated_count"] == 2
    assert data["pending_review_count"] == 2
    assert data["total_marks"] == 40
    assert data["ai_used"] is True

    ai_cards = [q for q in data["questions"] if q["source"] == "ai_generated"]
    assert len(ai_cards) == 2
    assert all(q["review_status"] == "pending" for q in ai_cards)

    # Approve first AI question
    approve_id = ai_cards[0]["id"]
    app_res = client.post(f"/api/questions/{approve_id}/approve")
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "approved"
    assert app_res.json()["question"]["review_status"] == "approved"

    # Reject second AI question
    reject_id = ai_cards[1]["id"]
    rej_res = client.post(f"/api/questions/{reject_id}/reject")
    assert rej_res.status_code == 200
    assert rej_res.json()["status"] == "rejected"
    assert rej_res.json()["deleted"] is True

    # Verify approved exists in DB and rejected is removed
    all_q = client.get("/api/questions", params={"subject": "Data Structures", "unit": "Unit 1", "marks": 10}).json()
    ids = {q["id"] for q in all_q}
    assert approve_id in ids
    assert reject_id not in ids


def test_swap_question_uses_database_and_preserves_metadata(client):
    """Scenarios 7, 9, 10, 11: Swap from DB preserves unit/marks/difficulty and avoids duplicates."""
    paper = client.post(
        "/api/papers/generate",
        json={
            "subject": "Data Structures",
            "unit": "Unit 1",
            "syllabus_text": "",
            "number_of_questions": 3,
            "marks": 5,
            "difficulty": "Medium",
        },
    ).json()
    current_ids = [q["id"] for q in paper["questions"]]
    target = paper["questions"][0]

    swap_res = client.post(
        "/api/questions/swap",
        json={
            "current_question_id": target["id"],
            "subject": target["subject"],
            "unit": target["unit"],
            "marks": target["marks"],
            "difficulty": target["difficulty"],
            "syllabus_text": "",
            "exclude_ids": current_ids,
            "exclude_questions": [q["question"] for q in paper["questions"]],
        },
    )
    assert swap_res.status_code == 200
    body = swap_res.json()
    assert body["success"] is True
    assert body["replacement_source"] == "database"
    replacement = body["question"]
    assert replacement["id"] not in current_ids
    assert replacement["subject"] == target["subject"]
    assert replacement["unit"] == target["unit"]
    assert replacement["marks"] == target["marks"]
    assert replacement["difficulty"] == target["difficulty"]


def test_swap_question_falls_back_to_gemini(client, monkeypatch):
    """Scenario 8: Swap uses Gemini when no unused DB question exists."""
    monkeypatch.setattr(question_service, "is_gemini_configured", lambda: True)

    paper = client.post(
        "/api/papers/generate",
        json={
            "subject": "Data Structures",
            "unit": "Unit 1",
            "syllabus_text": SAMPLE_SYLLABUS,
            "number_of_questions": 2,
            "marks": 10,
            "difficulty": "Hard",
        },
    ).json()
    current_ids = [q["id"] for q in paper["questions"]]
    target = paper["questions"][0]

    monkeypatch.setattr(
        question_service,
        "generate_questions_with_gemini",
        lambda **kwargs: [
            GeneratedQuestionItem(
                question="Derive the worst-case pointer manipulation count when reversing a doubly linked list and compare it with a singly linked list.",
                answer="Reversing a doubly linked list swaps both prev and next pointers on each node (O(n) time, O(1) space), roughly double the pointer writes of a singly linked list.",
                marks=10,
                difficulty="Hard",
            )
        ],
    )

    swap_res = client.post(
        "/api/questions/swap",
        json={
            "current_question_id": target["id"],
            "subject": target["subject"],
            "unit": target["unit"],
            "marks": target["marks"],
            "difficulty": target["difficulty"],
            "syllabus_text": SAMPLE_SYLLABUS,
            "exclude_ids": current_ids,
            "exclude_questions": [q["question"] for q in paper["questions"]],
        },
    )
    assert swap_res.status_code == 200
    body = swap_res.json()
    assert body["success"] is True
    assert body["replacement_source"] == "ai_generated"
    assert body["used_ai"] is True
    assert body["question"]["review_status"] == "pending"
    assert body["question"]["marks"] == 10
    assert body["question"]["difficulty"] == "Hard"


def test_invalid_inputs_return_422(client):
    """Scenario 12: Pydantic rejects invalid requests."""
    res = client.post(
        "/api/papers/generate",
        json={
            "subject": "",
            "unit": "Unit 1",
            "syllabus_text": "",
            "number_of_questions": 0,
            "marks": -5,
            "difficulty": "Extreme",
        },
    )
    assert res.status_code == 422


def test_gemini_api_failure_handled_gracefully(client, monkeypatch):
    """Scenario 13: Gemini failure does not crash server and returns useful warning."""
    monkeypatch.setattr(question_service, "is_gemini_configured", lambda: True)

    def fail_gemini(**_kwargs):
        raise question_generator.GeminiGenerationError(
            "Gemini API rate limit or quota was exceeded."
        )

    monkeypatch.setattr(question_service, "generate_questions_with_gemini", fail_gemini)

    res = client.post(
        "/api/papers/generate",
        json={
            "subject": "Data Structures",
            "unit": "Unit 1",
            "syllabus_text": SAMPLE_SYLLABUS,
            "number_of_questions": 4,
            "marks": 10,
            "difficulty": "Hard",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["database_count"] == 2
    assert data["ai_generated_count"] == 0
    assert any("rate limit" in w.lower() for w in data["warnings"])


def test_cannot_reject_database_question(client):
    """Core database questions must be protected from AI reject deletion."""
    db_q = client.get("/api/questions", params={"source": "database"}).json()[0]
    res = client.post(f"/api/questions/{db_q['id']}/reject")
    assert res.status_code == 400
