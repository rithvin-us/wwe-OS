import fs from "node:fs";
import path from "node:path";

import { chromium, expect } from "@playwright/test";
import type { FullConfig } from "@playwright/test";

export default async function globalSetup(config: FullConfig) {
  const baseURL = config.projects[0]?.use?.baseURL ?? "http://localhost:3100";
  const email = process.env.E2E_EMAIL ?? "e2e@wwe-ops.local";
  const password = process.env.E2E_PASSWORD ?? "E2ePassw0rd!";
  const authDir = path.join(__dirname, ".auth");
  fs.mkdirSync(authDir, { recursive: true });

  const browser = await chromium.launch();
  const page = await browser.newPage({ baseURL });
  await page.goto("/login");
  await page.getByPlaceholder("you@company.com").first().fill(email);
  await page.locator('input[type="password"]').first().fill(password);
  await page
    .getByRole("button", { name: /sign in/i })
    .first()
    .click();

  await expect(page).not.toHaveURL(/\/login/, { timeout: 15_000 });
  await page.context().storageState({ path: path.join(authDir, "owner.json") });
  await browser.close();
}
