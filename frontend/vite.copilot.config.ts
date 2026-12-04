import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath } from "node:url";

export default defineConfig({
  root: fileURLToPath(new URL("./copilot", import.meta.url)),
  plugins: [react(), tailwindcss()],
  build: {
    outDir: fileURLToPath(new URL("../churn_copilot/web_dist", import.meta.url)),
    emptyOutDir: true,
  },
  server: {
    port: 3000,
    proxy: Object.fromEntries(
      ["/sample", "/score", "/connect", "/check/customer", "/check/export", "/check/flagged"].map(
        (path) => [path, { target: "http://127.0.0.1:8000", changeOrigin: true }],
      ),
    ),
  },
});
