# Polycognia

A personal learning app built around an **oral exam**. Tell it what you want to learn and
it drafts a curriculum. Study topics with a tutor, then get examined out loud, the way you
would be in a comprehensive exam. Polycognia keeps a model of what you actually understand,
and that model decides what to ask you next.

## How it works

The home screen is a **chat** with Polycognia. Ask it anything: "what are my curricula?",
"what should I study next?", "what needs work?", "teach me Kalman filters", or "I'm prepping
for a robotics interview, quiz me". It sees your curricula and knowledge model, links you
to the right page, and quizzes you right there. The rest of the app is also available:

1. **Curriculum**: say what you want to learn in a sentence or two. Refine it later in
   plain language ("go deeper on routing").
2. **Study**: a tutor chat for any topic. It knows your strengths and gaps.
3. **Oral exam**: open-ended questions (never multiple choice), answered by voice or text.
   The examiner asks follow-ups, then grades **accuracy**, **depth**, and **clarity**. Scope:
   one topic, a whole curriculum, or whatever is due for review.
4. **Homework** (optional): after an exam, longer written problems (calculations,
   derivations, essays) to do on your own time.
5. **Chat quizzing** ("free play" in the code): no curriculum needed. The chat asks one
   question at a time, and every answer it grades is saved to the knowledge model, under
   a new or an existing concept.
6. **Knowledge model**: each concept tracks mastery, what you understand, your gaps, and
   when to review it (spaced repetition). See it on the Knowledge page.
7. **Profile**: a few sentences about your background, goals and how you like to learn.
   It's added to every prompt (and passed to Claude by the connector), so curricula,
   lessons and questions fit you. It shapes level and examples, never the grades.

## Setup

Needs Python 3.12+, Node 20+, and an OpenAI API key.

```bash
./dev.sh
```

The first run creates `backend/.env`. Put your `OPEN_AI_API_KEY` in it and run `./dev.sh`
again. Then open http://localhost:5173. The password on a fresh database is `changeme`. To change it:

```bash
cd backend && venv/bin/python -m app.set_password <new-password>
```

## Using it from the Claude app

Polycognia also runs as a **Claude connector** (an MCP server), so you can take exams in
the Claude app with dictation. In this mode Claude asks the questions and grades your
answers using the same rules as the web app, then saves results to your knowledge model.
No OpenAI API calls are made.

1. Deploy the backend somewhere reachable from the internet (e.g. Railway). Claude
   connects from Anthropic's servers, so a backend on `localhost` won't work.
2. In the web app, open the dashboard and copy the URL under "Use Polycognia from the
   Claude app". It looks like `https://<backend>/mcp/<secret-key>`.
3. In Claude: Settings → Connectors → Add custom connector → paste the URL.
4. Talk to it like the web app's chat: "what should I work on?", "examine me on
   networking", "quiz me for a robotics interview". Answer with dictation.

Keep the URL private: the key in it is the only protection. All of the connector code is
in `backend/app/connector.py`.

## Code map

```
backend/app/
  main.py               app setup, routers, error handling
  models.py             database tables (start here: the docstring explains how they relate)
  database.py           SQLite engine + automatic "add new columns" migration
  auth.py               single-password login (JWT)
  set_password.py       CLI to set the password
  services/llm.py       every LLM prompt and JSON schema, in one place
  services/knowledge.py the knowledge model: mastery, forgetting, review schedule
  routers/curriculum.py generate / revise curricula
  routers/lecture.py    tutor chat
  routers/exam.py       oral exam (questions, follow-ups, grading, transcription)
  routers/freeplay.py   the home-screen chat ("free play"): answers questions about your
                        progress, teaches, quizzes you, and saves grades
  routers/homework.py   optional long-form problems
  routers/dashboard.py  dashboard stats + knowledge overview
  connector.py          Claude connector (MCP tools for exams, free play and homework)
frontend/src/
  api.ts                every backend call + types
  pages/                one file per screen
  components/           Layout, ChatWindow, AnswerBox + MicButton (voice input), Markdown, Score
```

## Security notes for self-hosting

- Secrets live in `backend/.env` and in the SQLite database (password hash, JWT signing
  secret, connector key). Both are gitignored. Never commit them.
- Set a password before you deploy (`python -m app.set_password ...`). A fresh database
  accepts `changeme`.
- If `JWT_SECRET` isn't set, a random one is generated and stored in the database.
- The connector URL contains a secret key, so treat it like a password.

## Deployment

Backend on Railway (`railway.json`, `backend/nixpacks.toml`), frontend on Vercel
(`frontend/vercel.json`, set `VITE_API_URL` to the backend's `/api` URL).
