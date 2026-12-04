import { expect, test } from "@playwright/test";

const MINIMAL_PDF = Buffer.from("%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n", "utf-8");

test("bulk invoice import upload and review grid with FakeProvider", async ({ page }) => {
  await page.goto("/invoices/import");
  await page.getByRole("button", { name: /bulk import/i }).click();

  const fileInput = page.locator('input[type="file"]').last();
  await fileInput.setInputFiles({
    name: "sample-invoice.pdf",
    mimeType: "application/pdf",
    buffer: MINIMAL_PDF,
  });

  await page.getByRole("button", { name: /upload 1 scan/i }).click();
  await expect(page).toHaveURL(/\/invoices\/import\//, { timeout: 15_000 });
  await expect(
    page.getByText(/sample-invoice\.pdf|Metro Water Works|G\/M\/901/i).first(),
  ).toBeVisible({
    timeout: 15_000,
  });
});
