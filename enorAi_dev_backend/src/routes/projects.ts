import { Router } from "express";
import { prisma } from "../lib/prisma.js";
import { requireSession } from "../middleware/requireSession.js";

const router = Router();

router.post("/api/v1/projects", requireSession, async (req, res) => {
  const project = await prisma.project.create({
    data: { ownerId: req.userId!, name: req.body.name },
  });
  res.status(201).json(project);
});

router.get("/api/v1/projects", requireSession, async (req, res) => {
  const projects = await prisma.project.findMany({
    where: { ownerId: req.userId! },
  });
  res.json(projects);
});

export default router;
