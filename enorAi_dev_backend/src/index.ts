import express from "express";
import cors from "cors";
import projectsRouter from "./routes/projects.js";
import keysRouter from "./routes/keys.js";
import v1Router from "./routes/v1.js";

const app = express();
const PORT = parseInt(process.env.PORT || "8787", 10);

app.use(cors());
app.use(express.json());

app.use(projectsRouter);
app.use(keysRouter);
app.use(v1Router);

app.get("/health", (_req, res) => {
  res.json({ status: "ok" });
});

app.listen(PORT, () => {
  console.log(`enorAi_dev_backend listening on port ${PORT}`);
});

export default app;
