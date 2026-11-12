import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  fullyParallel: false,
  workers: 1,
  forbidOnly: Boolean(process.env.CI),
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:8766",
    trace: "retain-on-failure",
  },
  webServer: {
    command: "./e2e/start-server.sh",
    url: "http://127.0.0.1:8766/api/v1/health",
    reuseExistingServer: false,
    timeout: 60_000,
  },
  projects: [{ name: "iphone-webkit", use: { ...devices["iPhone 13"] } }],
});
