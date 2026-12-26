import { expect, test } from "@playwright/test";
import { emailedLink } from "./mail";

test("no CSP violations", async ({ page, request }) => {
  const violations: string[] = [];
  page.on("console", (m) => m.text().includes("Content Security Policy") && violations.push(m.text()));
  const email = `csp-${Date.now()}@example.com`;
  await page.goto("/");
  await page.goto("/register");
  await page.getByLabel("Full name").fill("Csp");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel(/^Password/).fill("first-long-password");
  await page.getByRole("button", { name: "Register" }).click();
  await page.goto(await emailedLink(request, email, "verify-email"));
  await page.getByRole("button", { name: "Verify" }).click();
  await expect(page.getByRole("status")).toContainText("verified");
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("first-long-password");
  await page.getByRole("form").getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("region", { name: "Weekly activity" })).toBeVisible();
  await page.waitForTimeout(1500);
  expect(violations).toEqual([]);
});
