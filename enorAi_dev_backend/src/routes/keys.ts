import { Router } from "express";
import { prisma } from "../lib/prisma.js";
import { requireSession } from "../middleware/requireSession.js";
import { generateApiKey } from "../lib/apiKeys.js";

const router = Router();

router.post("/api/v1/keys/create", requireSession, async (req, res) => {
  const { projectId, name, scopes } = req.body;

  const project = await prisma.project.findFirst({
    where: { id: projectId, ownerId: req.userId! },
  });
  if (!project) {
    res.status(404).json({ error: "project not found" });
    return;
  }

  const { rawKey, prefix, lastFour, hashedKey } = generateApiKey();
  await prisma.apiKey.create({
    data: {
      projectId,
      name,
      prefix,
      lastFour,
      hashedKey,
      scopes: scopes ?? ["clinical:read"],
    },
  });

  res.status(201).json({ rawKey, prefix, lastFour, scopes: scopes ?? ["clinical:read"] });
});

router.get("/api/v1/keys", requireSession, async (req, res) => {
  const { projectId } = req.query;

  const project = await prisma.project.findFirst({
    where: { id: String(projectId), ownerId: req.userId! },
  });
  if (!project) {
    res.status(404).json({ error: "project not found" });
    return;
  }

  const keys = await prisma.apiKey.findMany({
    where: { projectId: String(projectId) },
    select: {
      id: true,
      name: true,
      prefix: true,
      lastFour: true,
      scopes: true,
      revokedAt: true,
      lastUsedAt: true,
      createdAt: true,
    },
  });
  res.json(keys);
});

router.delete("/api/v1/keys/:id", requireSession, async (req, res) => {
  const key = await prisma.apiKey.findFirst({
    where: { id: req.params.id, project: { ownerId: req.userId! } },
  });
  if (!key) {
    res.status(404).json({ error: "key not found" });
    return;
  }

  await prisma.apiKey.update({
    where: { id: key.id },
    data: { revokedAt: new Date() },
  });
  res.status(204).send();
});

export default router;
