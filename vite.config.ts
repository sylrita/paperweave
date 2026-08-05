import { configDefaults, defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

declare const process: { env: { PAPERWEAVE_API_URL?: string } };

const apiTarget = process.env.PAPERWEAVE_API_URL ?? "http://127.0.0.1:8765";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    watch: {
      ignored: ["**/.venv/**", "**/.worktrees/**", "**/dist/**", "**/data/**"],
    },
    proxy: {
      "/api": {
        target: apiTarget,
      },
    },
  },
  test: {
    environment: "jsdom",
    exclude: [...configDefaults.exclude, ".worktrees/**"],
    setupFiles: "./src/test/setup.ts",
  },
});
