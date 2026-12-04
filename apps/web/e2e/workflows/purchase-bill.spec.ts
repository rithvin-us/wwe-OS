import { expect, test } from "@playwright/test";

test("purchase bill review, approval for payment, and history tab", async ({ page }) => {
  await page.goto("/purchase");
  await expect(page.getByText("Kaveri Pipes & Fittings").first()).toBeVisible({ timeout: 15_000 });

  // Open the bill review dialog from the table row
  await page.getByText("KP-E2E-001").first().click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByRole("button", { name: /^approve$/i })).toBeVisible();

  // Verify the RecordHistory panel loads cleanly
  await dialog.getByRole("button", { name: /^history$/i }).click();
  await expect(dialog.getByText(/loading/i)).not.toBeVisible({ timeout: 10_000 });

  // Switch back to Details and approve
  await dialog.getByRole("button", { name: /^details$/i }).click();
  await dialog.getByRole("button", { name: /^approve$/i }).click();
  await expect(dialog.getByText(/approved/i).first()).toBeVisible({ timeout: 10_000 });
});
