---
name: Trove project overview
description: App that extracts book recommendations from TikTok (BookTok) videos using Whisper transcription and Claude analysis
type: project
---

The project is called **Trove**. It processes TikTok video URLs, transcribes audio via Whisper, uses Claude to extract book titles and classify sentiment (RECOMMENDED / NOT_RECOMMENDED / MENTIONED), and lets users save books to a reading list.

**Why:** User wants to capture book recommendations surfacing in the BookTok community.

**Tech stack decided in spec:** Next.js 15, Tailwind, BullMQ + Redis, PostgreSQL + Prisma, faster-whisper or OpenAI Whisper API, Claude API (claude-sonnet-4-6), yt-dlp for audio extraction, NextAuth for auth, deploy on Vercel + Railway/Fly.io.

**Key constraint:** TikTok's official API doesn't allow video downloads — spec uses yt-dlp as a pragmatic workaround for v1, with Research API as the compliant long-term path.

**Spec file:** `/home/christa/projects/trove/SPEC.md`

**How to apply:** Use the spec as the source of truth for implementation decisions. Phase 1 = single-URL, hosted Whisper, local storage reading list (no auth).
