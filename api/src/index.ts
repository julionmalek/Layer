import express from "express";
import cors from "cors";
import dotenv from "dotenv";

dotenv.config();

const app = express();
const PORT = process.env.PORT ?? 3001;

app.use(cors());
app.use(express.json());

// ── Health check ──────────────────────────────────────────────────────────────

app.get("/health", (_req, res) => {
  res.json({ status: "ok", service: "layer-api", timestamp: new Date().toISOString() });
});

// ── Placeholder routes (to be implemented) ────────────────────────────────────

// POST /projects              — create project
// GET  /projects/:id          — get project + version list
// POST /projects/:id/versions — upload .als → returns S3 presigned URL + enqueues parse job
// GET  /projects/:id/versions/:versionId        — get version metadata
// GET  /projects/:id/versions/:versionId/diff   — get semantic diff vs parent

app.listen(PORT, () => {
  console.log(`layer-api listening on port ${PORT}`);
});

export default app;
