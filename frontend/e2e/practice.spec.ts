import { expect, test } from "@playwright/test";
import { emailedLink } from "./mail";

test("today's set loads and a grammar exercise is marked", async ({ page, request }) => {
  const email = `practice-${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full name").fill("Practice Learner");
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

  await page.getByRole("link", { name: "Practice", exact: true }).click();
  await expect(page.getByRole("article")).toHaveCount(5);
  await page.getByLabel("Practice", { exact: false }).first().selectOption("grammar");
  const card = page.getByRole("article", { name: "Agreement" });
  await card.getByRole("button", { name: "She works here." }).click();
  await expect(card.getByRole("status")).toContainText("Correct.");
  await expect(card).toContainText("done today");
});
