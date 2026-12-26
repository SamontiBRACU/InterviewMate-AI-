import { expect, test } from "@playwright/test";

test("the landing page works without an account", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Edit the sample answer").fill("Um, I mean, yes");
  await expect(page.getByRole("status")).toContainText("2 fillers");
  await page.getByRole("link", { name: "Start practising" }).click();
  await expect(page.getByRole("form", { name: "Create account" })).toBeVisible();
});
