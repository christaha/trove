# Trove — Implementation Plan

Phases are ordered so each one produces working, runnable software. Start a new phase only when the previous one is complete and tested locally.

---

## Phase 1 — Project Scaffold & Local Infrastructure

Goal: empty repo boots locally with Postgres and Redis running.

### 1.1 Repo structure

```
trove/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI app factory
│   │   ├── config.py        # settings via pydantic-settings
│   │   ├── models/          # SQLModel table models
│   │   ├── schemas/         # Pydantic request/response schemas
│   │   ├── routers/         # FastAPI routers (jobs, books, reading_list)
│   │   ├── workers/         # Celery tasks
│   │   └── services/        # business logic (ingestion, transcription, ocr, analysis)
│   ├── alembic/             # migrations
│   ├── tests/
│   ├── pyproject.toml
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── api/             # typed fetch wrappers
│   │   ├── components/
│   │   ├── pages/
│   │   └── main.tsx
│   ├── index.html
│   ├── vite.config.ts
│   └── package.json
├── docker-compose.yml       # local dev: postgres + redis
└── .env.example
```

### 1.2 Tasks

- [ ] Create repo, add `.gitignore` (Python + Node)
- [ ] `docker-compose.yml` with `postgres:16` and `redis:7` services
- [ ] Backend: `cd backend && uv init`; set `requires-python = ">=3.12"` in `pyproject.toml`
  - `uv add fastapi uvicorn[standard] sqlmodel alembic celery[redis] pydantic-settings httpx anthropic yt-dlp faster-whisper paddlepaddle paddleocr pillow rapidfuzz`
  - `uv add --dev pytest pytest-asyncio httpx`
- [ ] Backend: `app/config.py` — load all env vars (`DATABASE_URL`, `REDIS_URL`, `ANTHROPIC_API_KEY`, `WHISPER_MODEL`)
- [ ] Backend: `app/main.py` — bare FastAPI app, `/healthz` endpoint, CORS middleware
- [ ] Frontend: `npm create vite@latest frontend -- --template react-ts`; add Tailwind CSS, React Router v7, TanStack Query
- [ ] Confirm `docker compose up` → Postgres + Redis healthy; `uvicorn app.main:app` → 200 on `/healthz`

---

## Phase 2 — Database Models & Migrations

Goal: all four tables exist in Postgres; migrations run cleanly.

### 2.1 SQLModel models (`app/models/`)

- [ ] `user.py` — `User` table (id UUID, email, hashed_password, is_active, is_verified, created_at)
- [ ] `video.py` — `Video` table (id, user_id FK, tiktok_url, post_type, title, author_name, thumbnail_url, transcript, job_status, job_error, created_at)
- [ ] `book_mention.py` — `BookMention` table (id, video_id FK, title, author, sentiment, evidence, source_type, created_at)
- [ ] `reading_list_item.py` — `ReadingListItem` table (id, user_id FK, book_title, book_author, source_video_id FK nullable, added_at); unique constraint on (user_id, book_title)

### 2.2 Alembic

- [ ] `alembic init alembic` inside `backend/`; configure `env.py` to use `DATABASE_URL` and import all SQLModel metadata
- [ ] Generate initial migration: `alembic revision --autogenerate -m "initial"`
- [ ] Verify `alembic upgrade head` creates all four tables

---

## Phase 3 — Authentication

Goal: users can register and log in immediately; protected endpoints return 401 for anonymous requests.

No email verification and no OAuth in v1 — both deferred.

### 3.1 FastAPI Users setup

- [ ] Add `fastapi-users[sqlalchemy]` to `pyproject.toml`
- [ ] `app/auth.py` — configure `FastAPIUsers` with:
  - `SQLModelUserDatabase` adapter
  - `BearerTransport` + `JWTStrategy` (1 hour access token, 30 day refresh)
  - Email + password backend; set `is_verified` to `True` by default (verification disabled)
- [ ] Mount auth routes in `main.py`: `/auth/register`, `/auth/login`, `/auth/logout`, `/users/me`
- [ ] Add `current_active_user` dependency for use in protected routers
- [ ] Write tests: register → login → `GET /users/me` → 200; unauthed `GET /users/me` → 401

---

## Phase 4 — Celery Workers (Processing Pipeline)

Goal: submitting a video URL triggers the full pipeline end-to-end; `job_status` progresses to `COMPLETE` and `book_mentions` rows are written.

Build and test each task in isolation before chaining them.

### 4.1 Celery app

- [ ] `app/workers/celery_app.py` — create Celery instance, configure Redis broker and backend, autodiscover tasks

### 4.2 Task: `fetch_metadata`

File: `app/workers/tasks.py`

- [ ] Use `yt_dlp.YoutubeDL` with `download=False` to extract info dict
- [ ] Detect `post_type`: `VIDEO` if formats are audio/video, `PHOTO` if all formats are image types
- [ ] Call TikTok oEmbed endpoint via `httpx` to get `title`, `author_name`, `thumbnail_url`
- [ ] Update `Video` row: set `post_type`, `title`, `author_name`, `thumbnail_url`, `job_status = "TRANSCRIBING"`
- [ ] Chain to `extract_content.si(video_id)`

### 4.3 Task: `extract_content`

Branches on `post_type`.

**Video branch:**
- [ ] `app/services/transcription.py`
  - Download audio-only to a temp file using yt-dlp
  - Load `faster_whisper.WhisperModel(settings.WHISPER_MODEL, device="cpu", compute_type="int8")`
  - Transcribe; join segment texts into a single string
  - Delete temp file in `finally` block
  - Return plain-text transcript

**Photo branch:**
- [ ] `app/services/ocr.py`
  - Download slide images to a temp directory using yt-dlp
  - For each image: open with Pillow, convert to RGB JPEG, save to temp path
  - Run `PaddleOCR(use_angle_cls=True, lang="en")` on each image
  - Concatenate results: `"[Slide 1]\n{text}\n\n[Slide 2]\n{text}\n..."`
  - Delete temp directory in `finally` block
  - Return combined OCR text

- [ ] Update `Video.transcript` with the extracted text
- [ ] Chain to `analyze_content.si(video_id)`

### 4.4 Task: `analyze_content`

- [ ] `app/services/analysis.py`
  - Fetch `Video.transcript` from DB
  - Call Claude API using tool use to enforce `BookMention` schema:
    ```python
    client.messages.create(
        model="claude-sonnet-4-6",
        tools=[book_extraction_tool],   # JSON schema of BookMention list
        tool_choice={"type": "tool", "name": "extract_books"},
        messages=[{"role": "user", "content": PROMPT.format(text=transcript)}]
    )
    ```
  - Parse tool call result into `list[BookMention]`
  - Deduplicate titles with `rapidfuzz.process.dedupe` (threshold 90)
  - Write `BookMention` rows to DB with `source_type` = `TRANSCRIPT` or `OCR_IMAGE`
  - Set `Video.job_status = "COMPLETE"`
- [ ] On any unhandled exception in any task: set `Video.job_status = "FAILED"`, store error message in `Video.job_error`

### 4.5 Test the pipeline

- [ ] Unit test `transcription.py` with a short local audio file
- [ ] Unit test `ocr.py` with a local image containing known text
- [ ] Unit test `analysis.py` with a fixture transcript
- [ ] Integration test: enqueue a real TikTok video URL, poll until `COMPLETE`, assert `book_mentions` rows exist

---

## Phase 5 — Backend API Routes

Goal: all six REST endpoints work and are protected by auth where required.

### 5.1 Jobs router (`app/routers/jobs.py`)

- [ ] `POST /api/jobs`
  - Accept `JobCreate(urls: list[HttpUrl])`
  - For each URL: create `Video` row (`job_status = "PENDING"`, `user_id` from auth)
  - Enqueue `fetch_metadata.delay(video_id)` for each
  - Return `list[JobStatus]` with ids and `PENDING` status
- [ ] `GET /api/jobs/{id}`
  - Return `JobStatus` (id, status, book_mentions, error)
  - 404 if not found or belongs to a different user

### 5.2 Books router (`app/routers/books.py`)

- [ ] `GET /api/books`
  - Return all `BookMention` rows from videos owned by the current user
  - Support query params: `sentiment` filter, `q` text search on title

### 5.3 Reading list router (`app/routers/reading_list.py`)

- [ ] `POST /api/reading-list` — upsert `ReadingListItem`; return 409 if already present (or silently ignore — decide at impl time)
- [ ] `GET /api/reading-list` — return all items for current user, ordered by `added_at desc`
- [ ] `DELETE /api/reading-list/{book_id}` — delete item; 404 if not found or not owned by user

### 5.4 Tests

- [ ] Test each endpoint: happy path, auth required (401), not-found (404), wrong-user isolation

---

## Phase 6 — Frontend

Goal: a user can paste a URL, watch it process, see extracted books, and save to their reading list.

Build pages in order of the core user flow.

### 6.1 Foundation

- [ ] `src/api/client.ts` — base `fetch` wrapper; attaches `Authorization: Bearer` header from localStorage; handles 401 by redirecting to login
- [ ] `src/api/` — typed functions for each endpoint (`submitJob`, `getJob`, `getBooks`, `getReadingList`, `addToReadingList`, `removeFromReadingList`)
- [ ] `src/contexts/AuthContext.tsx` — stores JWT token, current user; exposes `login`, `logout`, `register`
- [ ] React Router v7 routes wired up in `main.tsx`; `ProtectedRoute` wrapper for auth-required pages

### 6.2 Auth pages

- [ ] `/login` — email + password form; calls `POST /auth/login`; stores token; redirects to `/`
- [ ] `/register` — email + password form; calls `POST /auth/register`; shows "check your email" message

### 6.3 Home page `/` — URL submission

- [ ] `UrlSubmitForm` component
  - Textarea (one URL per line)
  - Client-side validation: each line must match `https://www.tiktok.com/...` pattern
  - On submit: call `submitJob`; navigate to `/jobs/{id}` for each returned job
- [ ] If unauthenticated, show a banner: "Log in to save books to your reading list"

### 6.4 Job results page `/jobs/:id`

- [ ] `JobStatusPoller` — TanStack Query with `refetchInterval: 3000`; stops polling when status is `COMPLETE` or `FAILED`
- [ ] Progress indicator: step-by-step status display (`Pending → Fetching metadata → Extracting content → Analyzing → Done`)
- [ ] On `FAILED`: show error message
- [ ] On `COMPLETE`: render list of `BookCard` components

### 6.5 `BookCard` component

- [ ] Title + author
- [ ] Sentiment badge (green / red / gray)
- [ ] Expandable evidence quote
- [ ] "Add to Reading List" button — calls `addToReadingList`; button changes to "Saved" on success; disabled if not logged in

### 6.6 Books page `/books`

- [ ] Lists all `BookMention` rows for the current user across all submitted posts
- [ ] Filter bar: All / Recommended / Not Recommended / Mentioned
- [ ] Search input filtered client-side by title

### 6.7 Reading list page `/reading-list`

- [ ] Sorted list of saved books (most recently added first)
- [ ] Remove button per item
- [ ] "Export CSV" button — generates and downloads a CSV with columns: Title, Author, Added

---

## Phase 7 — Hardening

Goal: the app handles failures gracefully and is safe to share.

- [ ] Celery task retry policy: retry up to 3 times with exponential backoff on transient errors (network, rate limits); set `max_retries=3`, `default_retry_delay=10`
- [ ] Rate limiting on `POST /api/jobs`: max 10 URLs per request, max 50 jobs per user per day (use a Redis counter)
- [ ] Validate that submitted URLs are TikTok domains before enqueueing (prevent SSRF)
- [ ] Set a max audio duration (10 min) and max slide count (50) in worker; fail gracefully with a clear error message if exceeded
- [ ] Add structured logging (use `structlog`) to all workers; log `video_id`, `post_type`, task name, duration
- [ ] Frontend: global error boundary; toast notifications for API errors

---

## Phase 8 — Deployment

Goal: the app runs in production with a real domain.

### 8.1 Backend Docker image

- [ ] `backend/Dockerfile` — multi-stage build:
  - Base: `python:3.12-slim`
  - Install system deps: `ffmpeg` (required by faster-whisper), `libgomp1` (required by PaddlePaddle)
  - `uv sync --no-dev`
  - Pre-download faster-whisper model at build time: `RUN python -c "from faster_whisper import WhisperModel; WhisperModel('medium', device='cpu')"` — avoids cold-start on first job
  - Pre-download PaddleOCR models similarly
- [ ] Ensure `docker build` completes and `docker run` starts cleanly

### 8.2 Railway / Fly.io config

- [ ] Three services from the same Docker image, different start commands:
  - `api` — `uvicorn app.main:app --host 0.0.0.0 --port 8000`
  - `worker` — `celery -A app.workers.celery_app worker --loglevel=info`
  - `beat` (optional, for future scheduled tasks) — `celery -A app.workers.celery_app beat`
- [ ] Managed Postgres and Redis add-ons (Railway provides both)
- [ ] Set all env vars as Railway/Fly secrets
- [ ] Run `alembic upgrade head` as a release command before each deploy

### 8.3 Frontend (Cloudflare Pages)

- [ ] Set `VITE_API_BASE_URL` to the production FastAPI URL
- [ ] Configure build command: `npm run build`; output dir: `dist`
- [ ] Add a `_redirects` file (or Cloudflare Pages routing rule) to serve `index.html` for all routes (SPA fallback)

### 8.4 Smoke test

- [ ] Register a user on production
- [ ] Submit a known BookTok video URL
- [ ] Confirm job completes, books appear, reading list saves

---

## Dependency order summary

```
Phase 1 (scaffold)
  └─ Phase 2 (DB models)
       └─ Phase 3 (auth)
            └─ Phase 5 (API routes)  ←─ Phase 4 (workers) must be done first
                 └─ Phase 6 (frontend)
                      └─ Phase 7 (hardening)
                           └─ Phase 8 (deployment)
```

Phase 4 (workers) can be developed in parallel with Phase 3 (auth) since workers don't depend on auth — they take a `video_id` and talk directly to the DB.
