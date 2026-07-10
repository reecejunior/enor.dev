import { Router } from "express";
import { prisma } from "../lib/prisma.js";
import { requireApiKey } from "../middleware/requireApiKey.js";

const ENGINE_URL = process.env.ENGINE_URL!;
const ENGINE_SERVICE_KEY = process.env.ENGINE_SERVICE_KEY!;

async function forwardToEngine(path: string, body: unknown) {
  return fetch(`${ENGINE_URL}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Enorai-Service-Key": ENGINE_SERVICE_KEY,
    },
    body: JSON.stringify(body),
  });
}

function checkScope(apiKey: { scopes: string[] }, required: string): boolean {
  return apiKey.scopes.includes(required);
}

const router = Router();

router.post("/v1/tokenize", requireApiKey, async (req, res) => {
  if (!checkScope(req.apiKey!, "clinical:read")) {
    res.status(403).json({ error: "insufficient scopes" });
    return;
  }
  const engineRes = await forwardToEngine("/engine/v1/tokenize", req.body);
  prisma.usageLog.create({
    data: { apiKeyId: req.apiKey!.id, route: "/v1/tokenize", status: engineRes.status },
  }).catch(() => {});
  const body = await engineRes.json();
  res.status(engineRes.status).json(body);
});

router.post("/v1/validate", requireApiKey, async (req, res) => {
  if (!checkScope(req.apiKey!, "clinical:read")) {
    res.status(403).json({ error: "insufficient scopes" });
    return;
  }
  const engineRes = await forwardToEngine("/engine/v1/validate", req.body);
  prisma.usageLog.create({
    data: { apiKeyId: req.apiKey!.id, route: "/v1/validate", status: engineRes.status },
  }).catch(() => {});
  const body = await engineRes.json();
  res.status(engineRes.status).json(body);
});

router.post("/v1/chat", requireApiKey, async (req, res) => {
  if (!checkScope(req.apiKey!, "clinical:read")) {
    res.status(403).json({ error: "insufficient scopes" });
    return;
  }
  const engineRes = await forwardToEngine("/engine/v1/chat", req.body);
  prisma.usageLog.create({
    data: { apiKeyId: req.apiKey!.id, route: "/v1/chat", status: engineRes.status },
  }).catch(() => {});
  const body = await engineRes.json();
  res.status(engineRes.status).json(body);
});

export default router;
