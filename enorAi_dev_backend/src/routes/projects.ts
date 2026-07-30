import { Router } from "express";
import { prisma } from "../lib/prisma.js";
import { requireSession } from "../middleware/requireSession.js";

const router = Router();

router.post("/api/v1/projects", requireSession, async (req, res) => {
  try {
    if (!req.body.name || typeof req.body.name !== 'string') {
      res.status(400).json({ error: "Project name is required" });
      return;
    }
    const project = await prisma.project.create({
      data: { ownerId: req.userId!, name: req.body.name.trim() },
    });
    res.status(201).json(project);
  } catch (err: any) {
    console.error("Error creating project:", err);
    res.status(500).json({ error: err?.message || "Failed to create project" });
  }
});

router.get("/api/v1/projects", requireSession, async (req, res) => {
  try {
    const projects = await prisma.project.findMany({
      where: { ownerId: req.userId! },
      orderBy: { createdAt: "desc" },
    });
    res.json(projects);
  } catch (err: any) {
    console.error("Error fetching projects:", err);
    res.status(500).json({ error: err?.message || "Failed to fetch projects" });
  }
});

export default router;
