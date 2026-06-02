# LearnApp

A personal AI-powered learning platform that builds curricula, delivers lectures, and adaptively quizzes you using spaced repetition. Powered by Claude.

## How It Works

1. **Build a Curriculum** — Describe what you want to learn in a chat. The LLM helps you design a structured topic tree.
2. **Study** — Select any topic for an interactive lecture with examples, analogies, and Q&A.
3. **Quiz** — The system picks topics due for review and generates questions scaled to your mastery level (recall → synthesis → derivation → teach-back). Answers are graded on accuracy, concision, and completeness.
4. **Spaced Repetition** — Quiz results update your knowledge model. Topics you struggle with come back sooner; mastered topics space out over time.

## Tech Stack

- **Backend**: FastAPI, SQLite (via SQLModel), Claude API (claude-sonnet-4-6)
- **Frontend**: React, TypeScript, Tailwind CSS, Vite
- **Auth**: Single-user password login with JWT

## Setup

### Prerequisites

- Python 3.12+
- Node.js 24+ (LTS)
- An [Anthropic API key](https://console.anthropic.com/)

### Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
uvicorn app.main:app --reload
```

The default password is `changeme`. To set your own:

```bash
python -c "import bcrypt; print(bcrypt.hashpw(b'yourpassword', bcrypt.gensalt()).decode())"
```

Paste the output as `USER_PASSWORD_HASH` in `.env`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The Vite dev server proxies `/api` requests to the backend on port 8000.

## Project Structure

```
backend/
  app/
    main.py              # FastAPI app, CORS, router registration
    models.py            # SQLModel tables (Curriculum, Topic, UserTopicRecord, etc.)
    auth.py              # Single-user JWT auth with bcrypt
    database.py          # SQLite engine and session
    services/
      llm.py             # Claude API wrapper and system prompts
    routers/
      auth_router.py     # POST /api/auth/login
      curriculum.py      # Curriculum CRUD + chat-based builder
      lecture.py          # Lecture chat + mark-as-studied
      quiz.py             # Adaptive quiz generation + grading + spaced repetition
      dashboard.py        # Stats and review queue
frontend/
  src/
    api.ts               # API client and TypeScript types
    App.tsx              # Routes and auth guard
    components/
      Layout.tsx         # Nav bar and page shell
      ChatWindow.tsx     # Reusable chat UI with markdown rendering
    pages/
      LoginPage.tsx
      DashboardPage.tsx
      CurriculumBuilderPage.tsx
      CurriculumViewPage.tsx
      LecturePage.tsx
      QuizPage.tsx
```
