import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  use: { baseURL: "http://localhost:3201", channel: process.env.CI ? undefined : "chrome" },
  webServer: [
    { command: "node e2e/mock-api.mjs", url: "http://localhost:8078/api/recordings" },
    {
      command: "next dev -p 3201",
      url: "http://localhost:3201",
      env: { PARITY_API: "http://localhost:8078" },
      timeout: 120_000,
    },
  ],
});
