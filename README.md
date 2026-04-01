# Trove

Trove extracts book recommendations from TikTok (BookTok) posts. Submit one or more TikTok URLs and Trove will transcribe the video or OCR the slideshow images, then use Claude AI to identify every book mentioned along with the creator's sentiment — recommended, not recommended, or just mentioned. Save books you're interested in to a personal reading list.

## How it works

1. Submit one or more TikTok post URLs
2. Trove detects whether the post is a video or photo slideshow
3. Audio is transcribed (Whisper) or images are OCR'd (PaddleOCR)
4. Claude analyzes the text and extracts structured book mentions with sentiment
5. View extracted books, filter by sentiment, and save to your reading list

## Tech stack

| Layer | Technologies |
|---|---|
| Backend | FastAPI, SQLModel, PostgreSQL 16, Celery, Redis 7 |
| AI | Anthropic Claude API, faster-whisper, PaddleOCR |
| Frontend | React 19, Vite, TanStack Query, Tailwind CSS |
| Infrastructure | Docker Compose (local), uv (Python deps) |

## Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (for PostgreSQL and Redis)
- Python 3.12+
- Node.js 18+
- [uv](https://docs.astral.sh/uv/getting-started/installation/) — install with `curl -LsSf https://astral.sh/uv/install.sh | sh`
- An [Anthropic API key](https://console.anthropic.com/)

## Local setup

### 1. Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and set your Anthropic API key. The other defaults work for local development:

```env
ANTHROPIC_API_KEY=your-key-here
DATABASE_URL=postgresql+asyncpg://trove:trove@localhost:5432/trove
REDIS_URL=redis://localhost:6379/0
SECRET_KEY=change-me-to-a-long-random-string-in-production
WHISPER_MODEL=medium
```

### 2. Start the database and Redis

```bash
docker-compose up -d
```

### 3. Set up and run the backend

In one terminal:

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

In a second terminal, start the Celery worker:

```bash
cd backend
uv run celery -A app.workers.celery_app worker --loglevel=info
```

The API will be available at `http://localhost:8000`. Interactive docs are at `http://localhost:8000/docs`.

### 4. Set up and run the frontend

In a third terminal:

```bash
cd frontend
npm install
npm run dev
```

The app will be available at `http://localhost:5173`.

## Usage

1. Go to `http://localhost:5173/register` and create an account
2. Log in and paste a BookTok TikTok URL on the home page
3. Click submit and watch the job progress through transcription and analysis
4. View the extracted books with sentiment badges and evidence quotes
5. Add books to your reading list and view them at `/reading-list`

## Common commands

### Backend

```bash
# Run tests
uv run pytest

# Create a new database migration
uv run alembic revision --autogenerate -m "description"

# Apply migrations
uv run alembic upgrade head
```

### Frontend

```bash
npm run build      # Production build
npm run preview    # Preview the production build locally
```

### Docker

```bash
docker-compose up -d      # Start services
docker-compose down       # Stop services
docker-compose ps         # Check service status
```
