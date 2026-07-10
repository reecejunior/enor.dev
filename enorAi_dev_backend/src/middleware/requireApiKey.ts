import { prisma } from "../lib/prisma.js";
import { hashPresentedKey } from "../lib/apiKeys.js";
import type { Request, Response, NextFunction } from "express";

export async function requireApiKey(req: Request, res: Response, next: NextFunction) {
  const auth = req.headers.authorization;
  const rawKey = auth?.startsWith("Bearer ") ? auth.slice(7) : null;
  if (!rawKey) {
    res.status(401).json({ error: "missing api key" });
    return;
  }

  const key = await prisma.apiKey.findUnique({
    where: { hashedKey: hashPresentedKey(rawKey) },
  });

  if (!key || key.revokedAt) {
    res.status(401).json({ error: "invalid or revoked api key" });
    return;
  }

  prisma.apiKey.update({
    where: { id: key.id },
    data: { lastUsedAt: new Date() },
  }).catch(() => {});

  req.apiKey = key;
  next();
}
