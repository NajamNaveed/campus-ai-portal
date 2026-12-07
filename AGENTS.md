# AGENTS.md: Instructions for AI coding assistants

## Project
Campus AI Portal: a redesigned university portal with a role-aware AI agent.
Roles: `outsider` (public/applicant), `student`, `teacher`, `admin`.
This is a solo semester project for an AI course. Quality, security, and
explainability matter more than feature count. The author must be able to
explain every line in a viva, so prefer simple, readable code over clever code.

## Hard constraints
- 100% free tools only. No paid services. Local Docker for everything.
- Everything must run with `docker compose up`.
- LLM providers: Gemini free tier / Groq free tier, with optional Ollama fallback.
  Keep the provider behind an interface so it can be swapped via env var.

## Tech stack
- Frontend: Next.js (App Router), TypeScript, Tailwind, shadcn/ui, Framer Motion
- Backend: FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2
- DB: PostgreSQL + pgvector. Cache/rate limit: Redis
- AI: tool-calling agent (LangGraph or hand-written loop), RAG with
  sentence-transformers (multilingual-e5-small), scikit-learn/XGBoost
- Tests: pytest, Playwright, Locust. Security: Bandit, Semgrep, Trivy, OWASP ZAP

## Repo layout
- backend/  FastAPI app (api/, core/, models/, schemas/, services/, tests/)
- frontend/ Next.js app
- ai/       agent, tools, rag, ml, evaluation
- docs/     design docs, threat model, report

## Security rules (NEVER violate)
1. The LLM NEVER accesses the database directly. It can only call registered
   tools, and every tool goes through the same service layer as normal APIs.
2. Authorization is enforced SERVER-SIDE on every endpoint and every tool,
   using the authenticated user's role and ownership (row-level checks).
   Never trust role, user_id, or permissions coming from the client or the LLM.
3. Write/destructive actions require explicit user confirmation before execution.
4. Treat all user input, uploaded files, and retrieved documents as untrusted
   (prompt-injection risk). Never put secrets in prompts.
5. Passwords: Argon2. Tokens: short-lived access + rotating refresh in httpOnly
   cookies. MFA (TOTP) for teacher and admin.
6. Use the ORM / parameterized queries only. No string-built SQL.
7. Validate all input with Pydantic. Return generic errors to clients;
   log details server-side with PII masked.
8. Every agent tool call and sensitive action is written to the audit log
   (who, role, tool, arguments, result status, timestamp).
9. Never hardcode secrets. Read from environment. Update `.env.example`
   with names only whenever a new variable is added.

## Coding conventions
- Python: type hints everywhere, ruff + black formatting, small functions,
  docstrings on services and tools.
- TypeScript: strict mode, no `any`, components small and typed.
- Conventional commits: feat:, fix:, docs:, test:, refactor:, chore:
- One feature per branch; keep changes small and focused.
- Don't add dependencies without saying why. Prefer free, well-maintained ones.

## Workflow for the assistant
1. Before coding, briefly state the plan and which files will change.
2. Write or update tests with the code (pytest for backend, at least happy path
   + one unauthorized-access test per endpoint/tool).
3. Run linters/tests and report results. Don't claim something works untested.
4. Update relevant docs in docs/ when design decisions change.
5. When unsure about a requirement or a security tradeoff, ask instead of guessing.
6. Explain new concepts in plain language (the author is learning).

## Definition of done (per feature)
- Works through Docker Compose
- Authorization tests pass (including "wrong role is denied")
- Input validation in place
- Audit logging added for sensitive actions
- Docs/README updated
- No secrets or debug leftovers committed

## Commands
- Start all: `docker compose up --build`
- Backend tests: `docker compose exec backend pytest`
- Lint: `ruff check . && black --check .`
- Migrations: `alembic revision --autogenerate -m "msg"` then `alembic upgrade head`
- Frontend dev: `cd frontend && npm run dev`

## Current status
(Update this section as you go: what's done, in progress, next.)
- [ ] Repo + Docker skeleton
- [ ] Database models + migrations
- [ ] Auth + RBAC