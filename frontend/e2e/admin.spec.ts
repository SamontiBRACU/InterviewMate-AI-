import { execSync } from "node:child_process";
import { expect, test } from "@playwright/test";
import { emailedLink } from "./mail";

// Outside Docker, set ADMIN_PROMOTE_CMD to run scripts.create_admin some other way.
const PROMOTE = process.env.ADMIN_PROMOTE_CMD ?? "docker compose exec -T api python -m scripts.create_admin";

test("feedback reaches an admin; a learner cannot open the admin page", async ({ page, request }) => {
  const email = `admin-${Date.now()}@example.com`;
  const subject = `Issue ${Date.now()}`;
  await page.goto("/register");
  await page.getByLabel("Full name").fill("Future Admin");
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

  await expect(page.getByRole("heading", { name: "Welcome, Future Admin" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Admin" })).toHaveCount(0);
  await page.goto("/admin");
  await expect(page).toHaveURL(/dashboard/);

  await page.getByRole("link", { name: "Feedback" }).click();
  await page.getByLabel("Subject").fill(subject);
  await page.getByRole("textbox", { name: "Message", exact: true }).fill("The recorder stopped after a few seconds.");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByRole("status")).toContainText("Sent");

  execSync(`${PROMOTE} ${email}`);
  await page.reload();
  await page.getByRole("link", { name: "Admin" }).click();
  await page.getByRole("button", { name: "Feedback", exact: true }).click();
  const item = page.getByRole("article", { name: subject });
  await item.getByLabel("Status").selectOption("done");
  await expect(item.getByLabel("Status")).toHaveValue("done");
});
