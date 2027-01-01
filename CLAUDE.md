# Polycognia — notes for working on this repo

Polycognia is a small personal learning app: generate a curriculum, study topics, take
oral-style exams, do optional homework. The app's value is in the knowledge model
(what the user actually understands) and the exam questions, not in the curriculum itself.

## Keep it small and readable

- **Understandable beats "best practice."** A reader should follow any file top to
  bottom without jumping around. Prefer plain functions, explicit code, and a short
  comment explaining *why* over abstractions, indirection, or clever generic helpers.
- **Minimal bloat.** Don't add a dependency, file, endpoint, table, or config option
  unless it's clearly needed. Delete dead code instead of leaving it around.
- No new layers (repositories, service classes, DI containers, state libraries, etc.).
  Routers may talk to the database directly.
- Keep the stack: FastAPI + SQLModel + SQLite backend, React + Tailwind frontend,
  OpenAI for the LLM and speech-to-text, the official `mcp` SDK for the Claude connector.
- LLM prompts and JSON schemas all live in `backend/app/services/llm.py`, so the
  "what we ask the model" part of the app is in one place.

## Product rules

- Exam questions are **never multiple choice**. They are open-ended and meant to be
  answered out loud, like an oral comprehensive exam: explaining clearly matters.
- Long calculations and written work belong in the optional **homework**, not in the exam.
- Every graded answer (exam, free play or homework) should update the knowledge model
  (`backend/app/services/knowledge.py`).
- The **chat** (home screen, "free play" in code, `routers/freeplay.py`) is the main
  interface. Each turn it gets an overview of the app's data (`app_overview`,
  `learner_profile`), so it can answer "what should I study?". It quizzes too, and it
  names the concept each grade belongs to. The connector's `get_overview` returns the
  same overview, so Claude sees what the web chat sees.
- Both can run in the web app (OpenAI examines) or through the Claude connector
  (`backend/app/connector.py`, Claude examines). All paths follow the same rules
  (`QUESTION_RULES`, `FOLLOW_UP_RULES`, `GRADING_RULES` in `llm.py`) and save results
  through the same functions (`exam.save_grade`, `freeplay.save_concept_grade`,
  `homework.save_homework_grade`).

## Running

`./dev.sh` starts backend (port 8000) and frontend (port 5173).
Reset the login password: `cd backend && venv/bin/python -m app.set_password <new-password>`.

Schema changes: new *columns* on existing tables are added automatically at startup
(`database.py`). Anything bigger (renames, type changes) needs a manual migration.
