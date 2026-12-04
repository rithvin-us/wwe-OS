import { createPrivateKey } from "node:crypto";

import { expect, test } from "@playwright/test";
import { SignJWT } from "jose";

async function signed(tokenType: "access" | "refresh", expiresIn = "15m"): Promise<string> {
  const key = createPrivateKey(process.env.E2E_JWT_PRIVATE_KEY ?? "");
  return new SignJWT({ token_type: tokenType, user_id: "e2e" })
    .setProtectedHeader({ alg: "RS256" })
    .setIssuedAt()
    .setExpirationTime(expiresIn)
    .sign(key);
}

test("the login page renders", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByPlaceholder("you@company.com").first()).toBeVisible();
});

test("the privacy page is public", async ({ page }) => {
  const response = await page.goto("/privacy");
  expect(response?.status()).toBe(200);
  await expect(page).toHaveURL(/\/privacy$/);
});

test("a signed-out visitor is sent to login with the page to return to", async ({ page }) => {
  await page.goto("/hr/employees?tab=active");
  await expect(page).toHaveURL(/\/login\?next=%2Fhr%2Femployees%3Ftab%3Dactive$/);
});

test("the dashboard redirects to login without a next parameter", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);
});

test("forged cookies are refused and cleared", async ({ page, context, baseURL }) => {
  await context.addCookies([
    { name: "access_token", value: "forged.token.value", url: baseURL },
    { name: "refresh_token", value: "forged.token.value", url: baseURL },
  ]);
  await page.goto("/purchase");
  await expect(page).toHaveURL(/\/login\?next=%2Fpurchase$/);
  const names = (await context.cookies()).map((cookie) => cookie.name);
  expect(names).not.toContain("access_token");
  expect(names).not.toContain("refresh_token");
});

test("an expired access token with a valid refresh token passes the edge", async ({ request }) => {
  const access = await signed("access", "-1m");
  const refresh = await signed("refresh", "7d");
  const response = await request.get("/purchase", {
    headers: { cookie: `access_token=${access}; refresh_token=${refresh}` },
    maxRedirects: 0,
  });
  // The edge lets it through; whatever the page does next, it is not the
  // edge's redirect to /login with cookies cleared.
  const location = response.headers().location ?? "";
  expect(location).not.toContain("/login?next=");
});

test("a refresh token presented as the access token is refused", async ({ request }) => {
  const refreshAsAccess = await signed("refresh", "7d");
  const response = await request.get("/purchase", {
    headers: { cookie: `access_token=${refreshAsAccess}` },
    maxRedirects: 0,
  });
  expect(response.status()).toBe(307);
  expect(response.headers().location).toContain("/login?next=%2Fpurchase");
});

test("public pages fit mobile viewport with no horizontal overflow", async ({ page }) => {
  for (const path of ["/login", "/privacy"]) {
    await page.goto(path);
    const hasOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth + 1,
    );
    expect(hasOverflow, `Horizontal overflow on ${path}`).toBe(false);
  }
});
