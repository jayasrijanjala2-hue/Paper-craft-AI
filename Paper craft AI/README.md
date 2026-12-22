# Paper Craft AI — AI-Powered Question Paper Generator

Paper Craft AI is a full-stack educational hackathon project that helps teachers generate structured exam question papers from an existing SQLite question bank and their own syllabus or lecture notes.

It prioritizes **approved database questions first**, invokes **Google Gemini** strictly for the missing count when the database does not have enough matches, lets teachers **swap any single question in one click**, and requires teachers to **review (approve or reject)** every AI-generated question before it becomes part of the reusable question bank.

---

## Core Specialised Features

### 1. Paste Syllabus / Notes — AI Fallback (Gemini API)
- Teachers paste unit syllabus content or lecture notes along with subject, unit, question count, marks per question, and difficulty (`Easy`, `Medium`, or `Hard`).
- The backend searches the SQLite database first for **approved** questions matching those exact criteria (case-insensitive on subject and unit).
- If fewer than the requested number exist, the backend asks **Google Gemini (`google-genai`)** to generate **only the missing count**, strictly grounded in the teacher's pasted notes.
- Gemini output is enforced as structured JSON and validated with **Pydantic** before saving or displaying.
- AI-generated questions are saved with `source = "ai_generated"` and `review_status = "pending"` so unapproved drafts are never reused automatically.
- Teachers review each AI question and click **Approve & Save** (makes it reusable in future DB queries) or **Reject** (deletes it from SQLite).
- The Gemini API key lives only in `backend/.env` and is never exposed in frontend code.

### 2. One-Click Swap Question
- Every question card has a visible **Swap Question** button.
- Swapping preserves the original question's **subject, unit, marks, and difficulty**, avoids duplicating the replaced question or any other question currently in the paper, and replaces **only** that single card.
- It checks the SQLite database first for an unused approved replacement. If none exists, it falls back to Gemini using the original syllabus/notes.
- If no valid replacement can be found or generated, the original question is retained and a clear message is displayed.

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| Frontend | React 18, Vite 6, JavaScript, HTML5, CSS3, Axios |
| Backend | Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2 |
| Database | SQLite |
| AI Integration | Google Gemini API via official `google-genai` SDK |

---

## Folder Structure

```text
Paper craft AI/
├── backend/
│   ├── main.py                 # FastAPI app, CORS, startup seed, API routes
│   ├── database.py             # SQLite engine, SessionLocal, Base, get_db
│   ├── models.py               # SQLAlchemy Question model & constraints
│   ├── schemas.py              # Pydantic request, response, and AI validation schemas
│   ├── question_generator.py   # Gemini API integration (google-genai) & validation
│   ├── question_service.py     # DB search, duplicate prevention, fallback, swap & review
│   ├── seed.py                 # Idempotent sample data loader (24 academic questions)
│   ├── tests/
│   │   └── test_api.py         # Automated pytest suite covering core & error scenarios
│   ├── requirements.txt        # Python dependencies
│   ├── .env.example            # Backend environment variable template
│   └── .gitignore
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── QuestionForm.jsx   # Configuration form, presets & syllabus textarea
│   │   │   ├── QuestionCard.jsx   # Card with badges, answer toggle, Swap & Approve/Reject
│   │   │   ├── QuestionPaper.jsx  # Paper summary header, stats, warnings & card list
│   │   │   └── Notification.jsx   # Accessible dismissible notifications
│   │   ├── services/
│   │   │   └── api.js             # Dedicated Axios API client
│   │   ├── App.jsx                # Workspace state & API orchestration
│   │   ├── App.css                # Responsive educational SaaS styling + print CSS
│   │   └── main.jsx
│   ├── vite.config.js          # Vite config with /api dev proxy to FastAPI
│   ├── package.json
│   └── index.html
│
├── .gitignore
└── README.md
```

**Why two extra files were added:**
- `frontend/vite.config.js` configures Vite's React plugin and proxies `/api` requests to `http://127.0.0.1:8000` during local development.
- `backend/tests/test_api.py` provides automated regression tests covering DB-only generation, partial DB fallback, approval/rejection, swap metadata preservation, duplicate prevention, invalid inputs, missing API key handling, and Gemini error handling.

---

## Environment Variables (`backend/.env`)

Copy `backend/.env.example` to `backend/.env` and set your values:

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `GEMINI_API_KEY` | For AI fallback | *(empty)* | Google AI Studio API key. Never commit or expose to frontend. |
| `GEMINI_MODEL` | No | `gemini-2.5-flash` | Configurable Gemini model name. |
| `DATABASE_URL` | No | `sqlite:///./paper_craft.db` | SQLAlchemy database connection URL. |
| `ALLOWED_ORIGINS` | No | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated CORS origins allowed by FastAPI. |

Optional frontend variable (`frontend/.env`):

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `VITE_API_BASE_URL` | No | *(empty — uses Vite proxy)* | Override backend origin when deploying separately. |

---

## Windows 11 Installation & Run Commands

### Prerequisites
- **Python 3.11+** (verify with `python --version`; if missing, install via `winget install Python.Python.3.12` and reopen PowerShell)
- **Node.js 18+** (verify with `node --version`)

### Step 1: Start the Backend (PowerShell Terminal 1)

```powershell
cd "c:\Users\User\Desktop\Paper craft AI\backend"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend\.env` and add your `GEMINI_API_KEY` (optional for DB-only mode, required for AI fallback).

```powershell
# Optional: seed manually (the app also seeds automatically on startup if empty)
python seed.py

# Start FastAPI backend on http://127.0.0.1:8000
uvicorn main:app --reload --port 8000
```

Interactive Swagger docs are available at `http://127.0.0.1:8000/docs`.

### Step 2: Start the Frontend (PowerShell Terminal 2)

> **Windows PowerShell tip:** If `npm` fails with `running scripts is disabled on this system`, use `npm.cmd` as shown below.

```powershell
cd "c:\Users\User\Desktop\Paper craft AI\frontend"
npm.cmd install
npm.cmd run dev
```

Open `http://localhost:5173` in your browser.

### Step 3: Run Backend Tests (PowerShell)

```powershell
cd "c:\Users\User\Desktop\Paper craft AI\backend"
.\.venv\Scripts\Activate.ps1
pytest -v
```

### Step 4: Production Frontend Build Check

```powershell
cd "c:\Users\User\Desktop\Paper craft AI\frontend"
npm.cmd run build
```

---

## API Endpoints

### `GET /api/health`
Returns server status, SQLite connectivity, approved/pending question counts, whether `GEMINI_API_KEY` is configured (boolean only — never returns the key), and active `gemini_model`.

### `GET /api/questions/subjects`
Returns approved subjects, available units, marks options, and counts to power form autocomplete.

### `GET /api/questions`
Optional inspection endpoint supporting query parameters: `subject`, `unit`, `marks`, `difficulty`, `source`, `review_status`.

### `POST /api/papers/generate`
**Request body:**
```json
{
  "subject": "Data Structures",
  "unit": "Unit 1",
  "syllabus_text": "Static and dynamic arrays, capacity doubling, linked lists...",
  "number_of_questions": 4,
  "marks": 10,
  "difficulty": "Hard"
}
```
**Response:** Contains `questions`, `database_count`, `ai_generated_count`, `pending_review_count`, `total_marks`, `ai_used`, `warnings`, and `message`.

### `POST /api/questions/swap`
**Request body:**
```json
{
  "current_question_id": 10,
  "subject": "Data Structures",
  "unit": "Unit 1",
  "marks": 10,
  "difficulty": "Hard",
  "syllabus_text": "Original pasted notes...",
  "exclude_ids": [10, 11],
  "exclude_questions": ["Question 1 text", "Question 2 text"]
}
```
**Response:**
```json
{
  "success": true,
  "question": { "...": "replacement question object" },
  "replacement_source": "database",
  "used_ai": false,
  "message": "Swapped using a matching database question (Unit 1, 10 marks, Hard)."
}
```

### `POST /api/questions/{question_id}/approve`
Marks an AI-generated question as `review_status = "approved"` so it is permanently reusable in future database searches and swaps. Returns `404` if not found.

### `POST /api/questions/{question_id}/reject`
Deletes an AI-generated question from SQLite. Returns `404` if not found and `400` if called on a core `source = "database"` question.

---

## Sample Seed Data Included

The seed script inserts **24 approved database questions** tailored to test every demo flow immediately:

- **Data Structures — Unit 1 (`5` marks, `Medium`)**: 5 questions → ideal for DB-only generation (`3` Qs) + multiple DB swaps.
- **Data Structures — Unit 1 (`2` marks, `Easy`)**: 4 questions.
- **Data Structures — Unit 1 (`10` marks, `Hard`)**: 2 questions → ideal for **DB + AI Fallback** (`4` Qs requested = 2 DB + 2 Gemini).
- **Data Structures — Unit 2 (`5` marks, `Medium`)**: 3 questions.
- **Database Management Systems — Unit 1 (`5` marks, `Easy`)**: 4 questions.
- **Database Management Systems — Unit 2 (`5` marks, `Hard`)**: 2 questions.
- **Operating Systems — Unit 1 (`5` marks, `Medium`)**: 4 questions → ideal for **Swap Demo**.

---

## 3-Member Hackathon Team Division

| Team Member | Role | Owned Files & Responsibilities |
| --- | --- | --- |
| **Member 1** | Frontend Lead | `frontend/src/components/*`, `App.jsx`, `App.css`, `services/api.js` — responsive UI, validation, quick demo presets, print view, per-card swap state updates, notifications. |
| **Member 2** | Backend & Database Architect | `backend/main.py`, `database.py`, `models.py`, `schemas.py`, `question_service.py`, `seed.py` — SQLite schema & constraints, FastAPI endpoints, DB-first matching, duplicate prevention, swap & review persistence. |
| **Member 3** | AI Integration & QA Engineer | `backend/question_generator.py`, `backend/.env.example`, `backend/tests/test_api.py`, `README.md` — Gemini prompt engineering, structured JSON output, Pydantic validation, graceful error handling, live API testing & demo script. |
