# Layer

**Version control and async collaboration for professional music producers.**

Layer brings the discipline of software engineering to music production — giving producers version history, semantic diffs, rollback, and an immutable contribution ledger for their Ableton Live projects.

---

## The Problem

Music producers work on complex, multi-track sessions that evolve over weeks or months. There's no standard way to:

- Track what changed between session versions
- Roll back to a previous arrangement without overwriting work
- Collaborate asynchronously without emailing zip files
- Know exactly what a collaborator contributed to a track

The current workflow is `Session_v2_FINAL_mastered_v3_USE_THIS.als`. Every producer knows it.

---

## The Insight

Ableton `.als` project files are **gzip-compressed XML**.

That means they're not a black box — they're parseable, diffable, and round-trippable with standard tools. Every track, clip, tempo value, and plugin state is structured data sitting inside a predictable schema.

Layer sits on top of that fact to build a proper version control layer for creative work.

---

## How It Works

```
.als file upload
      │
      ▼
  decompress (gzip)
      │
      ▼
   parse XML
      │
      ▼
  normalise (strip volatile fields: timestamps, scroll state, UI positions)
      │
      ▼
  extract semantic metadata (tracks, tempo, time sig, clip counts, plugins)
      │
      ▼
  store snapshot (PostgreSQL JSONB) + raw file (S3)
      │
      ▼
  diff against previous version → structured changeset
      │
      ▼
  serve via API → visualise in web UI
```

The normalisation step is critical: Ableton writes volatile fields like `OverwriteProtectionNumber` and `LastModifiedDate` on every save. Strip those before diffing so the changeset reflects actual creative decisions, not metadata noise.

---

## Current Status

**Validation phase — parser spike in progress.**

The core hypothesis (gzip → XML → parse → re-gzip → Ableton opens it cleanly) is being confirmed against real `.als` files. The round-trip must be lossless before anything else is built on top of it.

- [x] Architecture designed
- [x] Parser spike (Python) — in progress
- [ ] Round-trip validation against real project files
- [ ] FastAPI microservice wrapper
- [ ] Diff engine (structural XML diff + semantic layer)
- [ ] PostgreSQL schema + S3 storage
- [ ] Node.js/Express API
- [ ] Next.js frontend

---

## Tech Stack

| Layer | Technology | Rationale |
|---|---|---|
| Parser | Python 3.11 + FastAPI | Best XML/gzip tooling; isolated microservice |
| API | Node.js + Express + TypeScript | Fast iteration, strong ecosystem |
| Frontend | Next.js 14 + Tailwind CSS | SSR, App Router, rapid UI development |
| Database | PostgreSQL + JSONB | Structured queries over version metadata |
| File storage | AWS S3 | Scalable object storage for raw `.als` files |
| Job queue | BullMQ + Redis | Async parse jobs; decouple upload from processing |
| Auth | Auth0 | Battle-tested, handles OAuth + JWT |

---

## Project Structure

```
layer/
├── parser/          # Python microservice — gzip/XML parse, normalise, diff
├── api/             # Node.js/Express/TypeScript REST API
├── web/             # Next.js 14 frontend
└── docs/            # Architecture, roadmap, research
```

---

## Parser Quick Start

```bash
cd parser
pip install -r requirements.txt
python parser.py path/to/your/project.als
```

Output:

```json
{
  "ableton_version": "11.3.2",
  "tempo": 128.0,
  "time_signature": "4/4",
  "track_count": 12,
  "clip_count_total": 47,
  "tracks": [
    { "name": "Kick", "type": "AudioTrack", "clip_count": 8 },
    { "name": "Bass", "type": "MidiTrack", "clip_count": 6 }
  ]
}
```

---

## Why This Matters

Every serious producer has lost work. Every collab session has had a "which version is the real one" conversation. Layer makes that impossible — not by changing how producers work in Ableton, but by wrapping their existing workflow with the infrastructure it should have had from the start.

---

## Contact

Built by Julion Malek. Not yet open for contributions — validating the core loop first.
