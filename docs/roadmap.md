# Layer — Roadmap

## Phase 0 — Validation (current)

**Goal:** confirm the core technical bet before building product.

- [ ] Parser spike: decompress → parse → extract metadata → JSON
- [ ] Round-trip validation: re-gzip output opens cleanly in Ableton
- [ ] Diff engine prototype: two versions → semantic changeset

## Phase 1 — Core loop (private alpha)

**Goal:** one producer can version their own projects end-to-end.

- [ ] FastAPI wrapper around parser (REST endpoint + BullMQ worker)
- [ ] S3 upload + retrieval
- [ ] PostgreSQL schema: projects, versions, diffs
- [ ] Node.js API: upload, version list, diff endpoint
- [ ] Minimal Next.js UI: upload, version history, diff view
- [ ] Auth0 integration

## Phase 2 — Collaboration (beta)

**Goal:** two producers working on the same project.

- [ ] Project sharing / permissions model
- [ ] Contribution ledger (who added what, when)
- [ ] Conflict detection (two divergent versions from the same parent)
- [ ] Merge workflow (manual resolution for v1)

## Phase 3 — Scale & monetise

- [ ] Pricing model (storage-based tiers)
- [ ] Public project profiles
- [ ] Export: share a version history as a PDF or timeline
- [ ] DAW integrations (Ableton MIDI Remote Script for one-click commit)
