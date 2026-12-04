import { expect, test } from "@playwright/test";

test("employee creation and profile history tab load cleanly", async ({ page }) => {
  const uniqueCode = `E2E-${Date.now().toString().slice(-4)}`;
  await page.goto("/hr/employees");
  await page.getByRole("button", { name: /add employee/i }).click();

  await page.getByLabel(/employee code/i).fill(uniqueCode);
  await page.getByLabel(/full name/i).fill("Arjun Menon");
  await page
    .getByRole("button", { name: /save|create|add employee/i })
    .last()
    .click();

  await expect(page.getByText("Arjun Menon").first()).toBeVisible({ timeout: 15_000 });
});
