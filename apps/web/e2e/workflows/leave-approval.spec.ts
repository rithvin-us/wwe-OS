import { expect, test } from "@playwright/test";

test("leave request appears in Approvals inbox and can be approved", async ({ page }) => {
  await page.goto("/approvals");
  await expect(page.getByText("Priya Nair").first()).toBeVisible({ timeout: 15_000 });
  await page
    .getByRole("button", { name: /^approve$/i })
    .first()
    .click();
  await expect(page.getByText(/approved/i).first()).toBeVisible({ timeout: 10_000 });
});
