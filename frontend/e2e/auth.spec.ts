import { expect, test } from "@playwright/test";
import { emailedLink } from "./mail";

test("register, verify, edit profile, reset password, delete", async ({ page, request }) => {
  const email = `e2e-${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full name").fill("Test Learner");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel(/^Password/).fill("first-long-password");
  await page.getByRole("button", { name: "Register" }).click();
  await expect(page.getByRole("status")).toContainText("sent an email");

  await page.goto(await emailedLink(request, email, "verify-email"));
  await page.getByRole("button", { name: "Verify" }).click();
  await expect(page.getByRole("status")).toContainText("verified");

  async function logIn(password: string) {
    await page.goto("/login");
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password").fill(password);
    await page.getByRole("form").getByRole("button", { name: "Log in" }).click();
    await expect(page.getByRole("heading", { name: "Welcome, Test Learner" })).toBeVisible();
  }
  await logIn("first-long-password");

  await page.getByRole("link", { name: "Profile" }).click();
  await page.getByLabel("Explanation language").selectOption("bn");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByRole("status")).toHaveText("Profile saved.");
  await page.reload(); // the session and the change both survive a reload
  await expect(page.getByLabel("Explanation language")).toHaveValue("bn");
  await page.getByRole("button", { name: "Log out" }).click();

  await page.goto("/forgot-password");
  await page.getByLabel("Email").fill(email);
  await page.getByRole("button", { name: "Send email" }).click();
  await page.goto(await emailedLink(request, email, "reset-password"));
  await page.getByLabel(/^Password/).fill("second-long-password");
  await page.getByRole("button", { name: "Change password" }).click();
  await expect(page.getByRole("status")).toContainText("Password changed");
  await logIn("second-long-password");

  await page.getByRole("link", { name: "Profile" }).click();
  const remove = page.getByRole("form", { name: "Delete account" });
  await remove.getByLabel("Password").fill("second-long-password");
  await remove.getByRole("checkbox").check();
  await remove.getByRole("button").click();
  await expect(page.getByRole("form", { name: "Log in" })).toBeVisible();
});
