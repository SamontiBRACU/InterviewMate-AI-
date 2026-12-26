/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "");
  return {
    plugins: [react(), tailwindcss()],
    server: {
      host: true,
      port: 5173,
      // Same origin in development and production, so the auth cookie stays same-site.
      proxy: { "/api": { target: env.API_PROXY_TARGET || "http://localhost:8000", xfwd: true } },
    },
    test: { environment: "jsdom", include: ["src/**/*.test.tsx"] },
  };
});
