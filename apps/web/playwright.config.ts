import { generateKeyPairSync } from "node:crypto";

import { defineConfig, devices } from "@playwright/test";

/**
 * Smoke tests against a production build (`next start`). No backend runs:
 * the tests cover what the web app decides on its own (public pages, the
 * edge login check).
 *
 * The runner makes one RSA key pair per run. The server gets the public half
 * as JWT_PUBLIC_KEY; tests sign tokens with the private half, which workers
 * inherit through the environment.
 */
if (!process.env.E2E_JWT_PRIVATE_KEY) {
  const { privateKey, publicKey } = generateKeyPairSync("rsa", { modulusLength: 2048 });
  process.env.E2E_JWT_PRIVATE_KEY = privateKey.export({ type: "pkcs8", format: "pem" }).toString();
  process.env.E2E_JWT_PUBLIC_KEY = publicKey.export({ type: "spki", format: "pem" }).toString();
}

const PORT = Number(process.env.E2E_PORT ?? 3100);

export default defineConfig({
  testDir: "./e2e",
  testIgnore: "**/workflows/**",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: {
    baseURL: `http://localhost:${PORT}`,
    trace: "retain-on-failure",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] } },
  ],
  webServer: {
    command: `./node_modules/.bin/next start -p ${PORT}`,
    url: `http://localhost:${PORT}/login`,
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
    env: {
      JWT_PUBLIC_KEY: process.env.E2E_JWT_PUBLIC_KEY ?? "",
      INTERNAL_API_URL: "http://127.0.0.1:9",
    },
  },
});
