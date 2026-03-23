# Layer — Technical Architecture

## Overview

Layer is a microservice-based platform with a clear separation between the parse/diff pipeline (Python) and the product API (Node.js). The reason for the split: the Python ecosystem has significantly better tooling for XML processing, structural diffing, and future ML-based analysis of project content. The Node.js API handles everything user-facing — auth, project management, version history queries, and serving the web client.

---

## Parse Pipeline

```
                  ┌─────────────────────────────────────────────────────┐
                  │                  Parser Microservice (Python)        │
                  │                                                       │
  .als upload ──▶ │  1. decompress      gzip.open() → raw XML bytes      │
                  │                                                       │
                  │  2. parse           xml.etree.ElementTree → DOM       │
                  │                                                       │
                  │  3. normalise       strip volatile fields →           │
                  │                    stable XML for diffing             │
                  │                                                       │
                  │  4. extract         tracks, tempo, time sig,          │
                  │                     clip counts, plugin flags         │
                  │                                                       │
                  │  5. serialise       → JSON metadata snapshot          │
                  └───────────────────────────┬─────────────────────────┘
                                              │
                              ┌───────────────▼───────────────┐
                              │        Diff Engine            │
                              │  structural XML diff +        │
                              │  semantic interpretation      │
                              └───────────────┬───────────────┘
                                              │
                          ┌───────────────────▼──────────────────────┐
                          │    Storage                                 │
                          │  PostgreSQL: version metadata (JSONB)     │
                          │  S3: raw .als files (immutable objects)   │
                          └──────────────────────────────────────────┘
```

### Step 1 — Decompress

`.als` files are gzip-compressed XML. Python's `gzip.open()` handles them natively. No external libraries needed for the spike. The decompressed bytes are valid UTF-8 XML.

### Step 2 — Parse

`xml.etree.ElementTree` (stdlib) is sufficient for the spike and early production use. If XPath query complexity grows, `lxml` is a drop-in upgrade with a richer selector API. The XML schema is well-structured and consistent across Ableton versions we care about (Live 10+).

### Step 3 — Normalise

Critical step. Ableton writes several fields on every save that are not creative changes:

| Field | Why it's volatile |
|---|---|
| `OverwriteProtectionNumber` | Increments on every save |
| `LastModifiedDate` | Wall clock timestamp |
| Scroll positions | UI state |
| View state flags | UI state |
| `Creator` attribute | Can change with minor updates |

These are stripped before producing the normalised XML that feeds the diff engine. This ensures a changeset between two versions reflects only deliberate edits.

Third-party plugin state (VST/AU/VST3) is stored as opaque hex blobs. These are not parsed — they're treated as atomic values. If the blob changes between versions, the diff flags "plugin state changed on track X" without attempting to decode it.

### Step 4 — Extract

Semantic metadata extracted per version:

- Ableton Live version (from `<Ableton MajorVersion MinorVersion>`)
- Tempo (from `LiveSet > MasterTrack > DeviceChain > Mixer > Tempo > Value`)
- Time signature (numerator + denominator-as-power-of-2-index)
- Track list: name, type (`AudioTrack`, `MidiTrack`, `ReturnTrack`, `MasterTrack`), clip count, plugin presence flag

### Step 5 — Serialise

Output is a JSON snapshot stored in PostgreSQL. This snapshot is queryable — you can ask "show me all versions where tempo was between 120–130" without touching S3 or re-parsing.

---

## Diff Engine

The diff engine operates on normalised XML, not raw bytes. Two passes:

1. **Structural diff** — compare DOM trees recursively. Flag added/removed/modified elements. Uses a keyed comparison (tracks are keyed by their internal `id` attribute, not position, so reordering tracks doesn't produce false positives).

2. **Semantic layer** — translate structural changes into human-readable descriptions:
   - "Added track: Pad (MidiTrack)"
   - "Tempo changed: 128 → 134 BPM"
   - "Plugin state changed on track: Bass (Serum.vst3)"
   - "Clip added to track: Kick (bar 17)"

The semantic layer is the product-differentiating piece. Raw XML diffs are unreadable; semantically interpreted changesets are what producers actually want to see in a commit history.

---

## Version Storage Model

### PostgreSQL schema (simplified)

```sql
-- Projects table
CREATE TABLE projects (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id    UUID NOT NULL REFERENCES users(id),
    name        TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Versions table — one row per .als upload
CREATE TABLE versions (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id   UUID NOT NULL REFERENCES projects(id),
    created_by   UUID NOT NULL REFERENCES users(id),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    message      TEXT,                          -- commit message
    s3_key       TEXT NOT NULL,                 -- raw .als location
    metadata     JSONB NOT NULL,                -- parsed snapshot
    parent_id    UUID REFERENCES versions(id)   -- NULL for initial commit
);

-- Diffs table — computed async, cached
CREATE TABLE diffs (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    from_id     UUID NOT NULL REFERENCES versions(id),
    to_id       UUID NOT NULL REFERENCES versions(id),
    changeset   JSONB NOT NULL,                 -- semantic diff output
    computed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (from_id, to_id)
);
```

### S3 storage

Raw `.als` files are stored as immutable objects keyed by version UUID:

```
s3://layer-projects/{project_id}/{version_id}.als
```

Objects are never overwritten. Rollback is: take the `.als` from a previous version's S3 key and present it for download. No re-processing needed.

---

## API / Parser Microservice Split

```
             ┌──────────────────────────────────────────────────────┐
             │                    API (Node.js + Express)           │
             │  - Auth (Auth0 JWT validation)                       │
             │  - Project / version CRUD                            │
             │  - Upload endpoint → S3 presigned URL                │
             │  - Enqueue parse job → BullMQ / Redis                │
             │  - Query version history, diffs                      │
             │  - Serve web client (or proxy to Next.js)            │
             └───────────────────┬──────────────────────────────────┘
                                 │ BullMQ job queue
             ┌───────────────────▼──────────────────────────────────┐
             │              Parser Microservice (Python + FastAPI)  │
             │  - Worker pulls jobs from Redis queue                │
             │  - Downloads .als from S3                            │
             │  - Runs parse pipeline                               │
             │  - Runs diff against parent version                  │
             │  - Writes metadata + diff to PostgreSQL              │
             │  - Signals API job complete via Redis pub/sub        │
             └──────────────────────────────────────────────────────┘
```

This split means the parser can be scaled independently (parse jobs are CPU-bound), updated without touching the API, and rewritten if a better approach emerges for the diff engine — without breaking the product API's contract.

---

## Stack Choices

| Decision | Choice | Rationale |
|---|---|---|
| Parser language | Python | `gzip`, `xml.etree`, `lxml` ecosystem; better for future ML/analysis work |
| API language | TypeScript/Node.js | Fast iteration; strong ORM/query builder options (Prisma, Drizzle) |
| Database | PostgreSQL + JSONB | Relational for users/projects/versions; JSONB for schema-flexible metadata |
| File storage | AWS S3 | Immutable object storage; versioning + lifecycle policies for cost control |
| Queue | BullMQ + Redis | Mature Node.js queue library; Redis also used for session/cache |
| Auth | Auth0 | Handles OAuth (future: log in with Spotify/Google), JWT, MFA — not worth building |
| Frontend | Next.js 14 + Tailwind | App Router for nested project/version layouts; Tailwind for rapid iteration |

---

## Round-Trip Constraint

Every parser change must preserve the round-trip invariant:

```
decompress(original) == decompress(re-compress(normalise(decompress(original))))
```

In practice: if you decompress an `.als`, run it through the normalisation pipeline, and re-gzip it, Ableton must be able to open the result without errors or data loss. This is tested explicitly and no parser change that breaks this constraint is acceptable.

The volatile fields stripped during normalisation are not written back to the round-tripped file — they'll be regenerated by Ableton on next open. This is the intended behaviour.
