# Trove — Technical Specification

**Trove** is an app that scans BookTok (TikTok's book community) posts — both spoken videos and photo slideshows — extracts book mentions, assesses whether each book is recommended, and lets users save those books to a personal reading list.

---

## Table of Contents

1. [Product Overview](#1-product-overview)
2. [Architecture Overview](#2-architecture-overview)
3. [TikTok Data Ingestion](#3-tiktok-data-ingestion)
4. [Content Extraction Pipeline](#4-content-extraction-pipeline)
5. [AI Analysis Pipeline](#5-ai-analysis-pipeline)
6. [Backend API](#6-backend-api)
7. [Database Schema](#7-database-schema)
8. [Frontend](#8-frontend)
9. [Authentication](#9-authentication)
10. [Tech Stack](#10-tech-stack)
11. [Key Constraints & Tradeoffs](#11-key-constraints--tradeoffs)
12. [Phased Rollout](#12-phased-rollout)

---

## 1. Product Overview

### Core User Flow

1. User submits one or more TikTok post URLs.
2. The app detects whether the post is a **spoken video** or a **photo slideshow** and routes accordingly:
   - Video: audio is transcribed via Whisper.
   - Photo slideshow: images are passed to Claude's vision for OCR text extraction.
3. Claude extracts book titles from the content and rates each as **recommended**, **not recommended**, or **mentioned** (neutral).
4. The user sees a card for each book with the sentiment badge and a clip of the relevant quote or image text.
5. The user can add any book to their personal reading list with one tap.

### Out of Scope (v1)

- Automatic feed crawling without user-supplied URLs
- Purchasing / library integrations
- Social features (sharing lists with other users)

---

## 2. Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                        Browser                          │
│                      React SPA                          │
│                  (Vite + React Router)                  │
└───────────────────────┬─────────────────────────────────┘
                        │ HTTPS / JSON
┌───────────────────────▼─────────────────────────────────┐
│                   FastAPI Service                       │
│                    (Python 3.12)                        │
│                                                         │
│  ┌─────────────────┐   ┌────────────────────────────┐  │
│  │  Job Endpoints  │   │ Book / Reading List CRUD   │  │
│  └────────┬────────┘   └────────────────────────────┘  │
└───────────┼─────────────────────────────────────────────┘
            │ enqueue
┌───────────▼─────────────────────────────────────────────┐
│                  Celery Workers                         │
│                                                         │
│  1. Fetch metadata + detect post type (yt-dlp)         │
│                                                         │
│     VIDEO path          │    PHOTO SLIDESHOW path       │
│  2a. Download audio     │  2b. Download images          │
│  3a. Whisper transcribe │  3b. PaddleOCR → text         │
│                         │                               │
│  4. Claude: extract books + sentiment (text input)      │
└───────────┬─────────────────────────────────────────────┘
            │
    ┌───────▼──────────────┐   ┌────────────────┐
    │   PostgreSQL (data)  │   │  Redis (broker)│
    └──────────────────────┘   └────────────────┘
```

Processing is **asynchronous**: the user submits URLs, gets a job ID back immediately, and polls (or receives a WebSocket push) for results.

---

## 3. TikTok Data Ingestion

### Constraint

The official TikTok API **does not allow video file downloads**. It provides metadata and embed links only.

### Approach: User-Provided URLs + oEmbed

For v1, the user supplies individual post URLs. The backend first determines post type, then routes to the appropriate extraction path.

### Post Type Detection

Use **yt-dlp** (Python library) to fetch post metadata. The returned info dict's `_type` and format list reveal whether the post is a video or a photo slideshow:

```python
info = ydl.extract_info(url, download=False)
is_photo_post = info.get("_type") == "playlist" or all(
    f.get("ext") in ("jpg", "jpeg", "png", "webp")
    for f in info.get("formats", [])
)
```

Store `post_type` as `VIDEO` or `PHOTO` on the `videos` table row.

Also call the **TikTok oEmbed endpoint** (`https://www.tiktok.com/oembed?url=<url>`) for display metadata:
- `title`, `author_name`, `thumbnail_url`, `embed_html`

### Video Audio Extraction

Use yt-dlp to download the audio-only stream (`m4a`). Delete the file immediately after transcription completes.

### Photo Slideshow Image Extraction

Use yt-dlp to download the individual slide images (JPEG/PNG). Pass them directly to Claude vision — no intermediate OCR library needed. Delete images after analysis.

> **Legal note:** yt-dlp use for personal, non-redistributed processing of publicly available content is a widely accepted developer practice. Do not cache or redistribute downloaded media; delete it after processing completes. Review TikTok ToS implications before a public launch.

For future compliance, the **TikTok Research API** (requires academic/institutional approval) natively provides voice-to-text transcripts and can replace yt-dlp + Whisper for video posts entirely.

---

## 4. Content Extraction Pipeline

The pipeline branches based on `post_type` detected during ingestion.

### Path A — Video: Whisper Transcription

**Tool:** OpenAI Whisper (self-hosted via `faster-whisper`, or the OpenAI Transcriptions API)

```
VIDEO post URL
   │
   ▼
yt-dlp: download audio-only (m4a, max 10 min)
   │
   ▼
Whisper: audio → plain-text transcript
   │
   ▼
delete audio file
   │
   ▼
store transcript in DB → hand off to AI Analysis (Section 5, text path)
```

#### Whisper Model Choice

| Model | Size | Quality | Latency |
|-------|------|---------|---------|
| `base` | 74M | Good for clear speech | ~5s/min audio |
| `medium` | 769M | Better for accents, fast speech | ~15s/min audio |
| `large-v3` | 1550M | Best | ~30s/min audio |

Recommended default: `medium`. Override via env var `WHISPER_MODEL`.

faster-whisper runs on CPU in the Celery worker process — no GPU required, though a GPU will significantly reduce latency if available.

### Path B — Photo Slideshow: PaddleOCR

**Tool:** PaddleOCR (self-hosted Python library)

```
PHOTO post URL
   │
   ▼
yt-dlp: download slide images (JPEG/PNG, up to ~35 slides)
   │
   ▼
Pillow: normalize to RGB JPEG (handles edge cases like RGBA PNGs)
   │
   ▼
PaddleOCR: extract text from each slide
   │
   ▼
concatenate per-slide text with slide separators → combined OCR text
   │
   ▼
delete image files
   │
   ▼
store OCR text in DB (same `transcript` column) → hand off to AI Analysis (Section 5, text path)
```

PaddleOCR handles stylized fonts and text-on-image overlays well — both common in TikTok slides. Run with `use_angle_cls=True` to handle rotated text.

Both paths now produce plain text before reaching Claude, so **Claude only ever receives text input**. This keeps analysis cost near-zero per post (~$0.005) regardless of post type.

> **Future (cover art analysis):** When visual analysis is added, re-introduce a vision model (Claude vision or a dedicated image classifier) as an additional parallel step on the downloaded images before they are deleted. PaddleOCR stays in place for text; the vision model handles color/imagery signals.

---

## 5. AI Analysis Pipeline

**Tool:** Claude API (`claude-sonnet-4-6`)

Both post types converge here as plain text. The prompt is the same regardless of whether the text came from Whisper or PaddleOCR; the `source_type` field on `book_mentions` records the origin.

### Prompt

```
You are analyzing content from a BookTok post.

Identify every book mentioned by title (include the author if determinable).
For each book, classify the creator's sentiment:
  - RECOMMENDED — creator suggests others read it
  - NOT_RECOMMENDED — creator advises against it or expresses disappointment
  - MENTIONED — referenced with no clear recommendation

For each book return:
  "title", "author" (or null), "sentiment", "evidence" (verbatim quote or paraphrase)

Content:
<TEXT>
```

### Output Schema

Use Claude's **tool use / structured output** to enforce the schema and eliminate parsing errors.

```python
class BookMention(BaseModel):
    title: str
    author: str | None
    sentiment: Literal["RECOMMENDED", "NOT_RECOMMENDED", "MENTIONED"]
    evidence: str
```

### Book Deduplication

After extraction, normalize titles using **rapidfuzz** (Python) so that "The Midnight Library" and "midnight library" collapse to one entry across multiple videos.

---

## 6. Backend API

Built with **FastAPI** (Python 3.12). All request/response bodies are validated via **Pydantic v2** models. Auto-generated OpenAPI docs available at `/docs`.

### Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/jobs` | Submit one or more TikTok URLs for processing |
| `GET` | `/api/jobs/{id}` | Poll job status and results |
| `GET` | `/api/books` | List all books extracted for the authenticated user's submitted videos |
| `POST` | `/api/reading-list` | Add a book to the user's reading list |
| `GET` | `/api/reading-list` | Get the user's reading list |
| `DELETE`| `/api/reading-list/{book_id}` | Remove a book from the reading list |

### Pydantic Schemas (examples)

```python
class JobCreate(BaseModel):
    urls: list[HttpUrl]  # one or more TikTok video URLs

class JobStatus(BaseModel):
    id: UUID
    status: Literal["PENDING", "TRANSCRIBING", "ANALYZING", "COMPLETE", "FAILED"]
    book_mentions: list[BookMention] = []
    error: str | None = None

class BookMention(BaseModel):
    title: str
    author: str | None
    sentiment: Literal["RECOMMENDED", "NOT_RECOMMENDED", "MENTIONED"]
    evidence: str

class ReadingListItem(BaseModel):
    id: UUID
    book_title: str
    book_author: str | None
    source_video_id: UUID | None
    added_at: datetime
```

### Job State Machine

```
PENDING → TRANSCRIBING → ANALYZING → COMPLETE
                                   ↘ FAILED
```

### Queue

Use **Celery** (Redis broker) to manage async processing. Two task chains per job:

- `download_and_transcribe(video_id)` — runs yt-dlp + Whisper, updates status to `TRANSCRIBING` then hands off
- `analyze_transcript(video_id)` — runs Claude API call, writes `book_mentions`, sets status to `COMPLETE`

Celery is the natural choice here since the rest of the backend is Python — yt-dlp, faster-whisper, and the Anthropic SDK are all Python libraries, so workers share code with the API service directly.

---

## 7. Database Schema

PostgreSQL with **SQLModel** (built on SQLAlchemy 2.0 + Pydantic). Models double as Pydantic schemas where shapes align, reducing boilerplate.

```sql
-- Users
users (
  id          UUID PRIMARY KEY,
  email       TEXT UNIQUE NOT NULL,
  created_at  TIMESTAMPTZ DEFAULT now()
)

-- Submitted posts (videos or photo slideshows)
videos (
  id            UUID PRIMARY KEY,
  user_id       UUID REFERENCES users(id),
  tiktok_url    TEXT NOT NULL,
  post_type     TEXT,               -- 'VIDEO' | 'PHOTO' | null (unknown until fetched)
  title         TEXT,
  author_name   TEXT,
  thumbnail_url TEXT,
  transcript    TEXT,               -- populated for VIDEO posts
  job_status    TEXT NOT NULL DEFAULT 'PENDING',
  created_at    TIMESTAMPTZ DEFAULT now()
)

-- Extracted book mentions
book_mentions (
  id           UUID PRIMARY KEY,
  video_id     UUID REFERENCES videos(id),
  title        TEXT NOT NULL,
  author       TEXT,
  sentiment    TEXT NOT NULL,   -- RECOMMENDED | NOT_RECOMMENDED | MENTIONED
  evidence     TEXT,
  source_type  TEXT NOT NULL,   -- 'TRANSCRIPT' | 'OCR_IMAGE'
  created_at   TIMESTAMPTZ DEFAULT now()
)

-- User reading list
reading_list_items (
  id               UUID PRIMARY KEY,
  user_id          UUID REFERENCES users(id),
  book_title       TEXT NOT NULL,
  book_author      TEXT,
  source_video_id  UUID REFERENCES videos(id),
  added_at         TIMESTAMPTZ DEFAULT now(),
  UNIQUE(user_id, book_title)
)
```

---

## 8. Frontend

### Pages / Views

| Route | Description |
|-------|-------------|
| `/` | Landing / submit URL form |
| `/jobs/:id` | Live-updating results page for a job |
| `/books` | Aggregated view of all extracted books, filterable by sentiment |
| `/reading-list` | The user's saved reading list |

Built with **Vite + React 19 + React Router v7** and **Tailwind CSS**. Communicates with the FastAPI backend via `fetch` / **TanStack Query** for caching and background refetching.

### Key Components

- **UrlSubmitForm** — accepts one or more TikTok URLs (textarea, one per line); validates format before submitting.
- **JobStatusPoller** — uses TanStack Query's `refetchInterval` to poll `GET /api/jobs/{id}` every 3s until status is `COMPLETE` or `FAILED`; shows a progress indicator.
- **BookCard** — displays book title, author, sentiment badge (color-coded), evidence quote, and an "Add to Reading List" button.
- **ReadingList** — sortable/filterable list of saved books; supports export to CSV.

### Sentiment Badge Colors

| Sentiment | Color |
|-----------|-------|
| RECOMMENDED | Green |
| NOT_RECOMMENDED | Red |
| MENTIONED | Gray |

---

## 9. Authentication

Use **FastAPI Users** with **JWT bearer tokens** (stored in `localStorage` on the client). v1 supports email + password only.

- Email verification is deferred — users can log in immediately after registering.
- Google OAuth is deferred to a future phase.

**Flow:**
1. SPA exchanges credentials for a JWT access token (`POST /auth/jwt/login`).
2. Token is attached as `Authorization: Bearer <token>` on all subsequent requests.
3. Access tokens expire in 1 hour; a refresh token (httpOnly cookie) extends sessions.

FastAPI Users wires up `/auth/*`, `/users/me` automatically. Reading lists and submitted video history are scoped to the authenticated user. Unauthenticated users may submit URLs and view results but cannot save to a reading list.

---

## 10. Tech Stack

| Layer | Choice | Rationale |
|-------|--------|-----------|
| Repo | Monorepo (`backend/` + `frontend/`) | Single repo simplifies cross-cutting changes and CI |
| Frontend | Vite + React 19 + React Router v7 + Tailwind CSS | Lightweight SPA; plain Tailwind, no component library |
| State / Data Fetching | TanStack Query | Handles polling, caching, and background refetch cleanly |
| Backend API | FastAPI (Python 3.12) + Pydantic v2 | Fast, typed, auto-docs; shares Python runtime with workers |
| Python packaging | uv | Fast dependency management and virtualenv |
| Async Workers | Celery + Redis | Battle-tested task queue; workers share Python codebase with API |
| Database | PostgreSQL + SQLModel | SQLAlchemy 2.0 under the hood; models reusable as Pydantic schemas |
| Migrations | Alembic | Standard SQLAlchemy migration tool |
| Transcription | faster-whisper (self-hosted) | Cheaper than hosted API at scale; runs on CPU in workers |
| OCR | PaddleOCR (self-hosted Python library) | Handles stylized fonts and text overlays well; free at any scale |
| AI Extraction | Claude API (`claude-sonnet-4-6`) via `anthropic` Python SDK | Text-only input from both paths; cheap per-post cost |
| Media Download | yt-dlp (Python library) | Handles both video audio and photo slideshow image extraction; detects post type |
| Image Preprocessing | Pillow | Normalize images to RGB JPEG before PaddleOCR |
| Auth | FastAPI Users + JWT (email/password only) | v1: no email verification, no OAuth; both deferred to later phases |
| Deployment | Cloudflare Pages (SPA) + Railway or Fly.io (FastAPI + Celery + Redis + Postgres) | Static SPA deploys anywhere; Railway/Fly.io handles containerized Python services |

---

## 11. Key Constraints & Tradeoffs

### TikTok ToS

Using yt-dlp to download audio may violate TikTok's Terms of Service in certain interpretations. For a production/commercial product, pursue **TikTok Research API** approval or build a browser-extension flow where the user captures and uploads the audio themselves.

### Transcript Quality

Whisper performs well on clear speech but degrades with heavy music backgrounds, fast speech, or multiple overlapping voices (common in TikTok). Consider:
- Filtering videos < 60s where background noise is more manageable.
- Providing a manual transcript correction UI for power users.

### Book Title Ambiguity

Some titles are common phrases. Claude will sometimes extract false positives. Mitigations:
- Validate extracted titles against the **Open Library API** or **Google Books API**.
- Show confidence scores and let users dismiss incorrect extractions.

### Cost

| Post type | Component | Estimated cost |
|-----------|-----------|----------------|
| Video | Whisper API (5 min) | ~$0.03 |
| Video | Claude text analysis (~1,500 tokens) | ~$0.005 |
| Photo | PaddleOCR (self-hosted) | $0 |
| Photo | Claude text analysis (~1,000 tokens of OCR output) | ~$0.003 |

Photo posts now cost a fraction of a cent in API fees. The only cost is compute time on the worker running PaddleOCR, which is CPU-bound and fast for typical slide counts (~35 slides in a few seconds).

---

## 12. Phased Rollout

### Phase 1 — MVP

- Single-URL submission
- Whisper transcription (OpenAI hosted)
- Claude extraction + sentiment
- Simple reading list (local storage, no auth)

### Phase 2 — Auth + Persistence

- FastAPI Users login (email/password + Google OAuth)
- PostgreSQL reading lists
- Multi-URL batch submission
- Job status polling UI

### Phase 3 — Quality & Scale

- Open Library / Google Books validation
- Fuzzy deduplication across videos
- Hashtag-based batch fetching (requires TikTok Research API approval)
- Reading list export (CSV / Goodreads-compatible)

### Phase 4 — Discovery

- Public "trending books on BookTok" feed aggregated from all users' submissions
- Weekly digest email
- Browser extension for one-click capture while browsing TikTok
