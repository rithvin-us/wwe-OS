import { expect, test } from "@playwright/test";

test("payroll calculation run executes for the active month", async ({ page }) => {
  await page.goto("/hr/payroll");
  await expect(page.getByRole("button", { name: /run payroll/i })).toBeVisible({ timeout: 15_000 });
  await page.getByRole("button", { name: /run payroll/i }).click();
  await expect(page.getByText("Priya Nair").first()).toBeVisible({ timeout: 15_000 });
});
