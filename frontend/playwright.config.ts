import { defineConfig } from "@playwright/test";

// Expects the stack to be running (docker compose up).
export default defineConfig({
  testDir: "e2e",
  use: { baseURL: process.env.APP_URL ?? "http://localhost:5173", trace: "retain-on-failure" },
});
