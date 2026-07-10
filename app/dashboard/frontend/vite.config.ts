import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Served by FastAPI StaticFiles at /dashboard/ui/ in production.
export default defineConfig({
  plugins: [react()],
  base: "/dashboard/ui/",
  server: {
    // Local dev proxies API calls to the FastAPI dashboard app.
    proxy: { "/dashboard/requests": "http://localhost:8100", "/dashboard/overview": "http://localhost:8100" },
  },
  build: { outDir: "dist", emptyOutDir: true },
});
