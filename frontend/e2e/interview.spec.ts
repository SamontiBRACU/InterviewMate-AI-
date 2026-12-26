import { expect, test } from "@playwright/test";
import { emailedLink } from "./mail";

test("a text interview runs end to end", async ({ page, request }) => {
  const email = `interview-${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full name").fill("Test Learner");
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

  await page.getByRole("link", { name: "Interviews", exact: true }).click();
  await page.getByLabel("Job position").fill("Software Developer");
  await page.getByLabel("Industry").fill("Software");
  await page.getByLabel("Category").selectOption("technical");
  await page.getByLabel("Length").selectOption("9");
  await page.getByRole("button", { name: "Start interview" }).click();

  for (const n of [1, 2, 3]) {
    await expect(page.getByText(`Question ${n} of 3`)).toBeVisible();
    await page.getByLabel("Your answer").fill(`Answer number ${n}. I planned the work with my team and we finished every task on time.`);
    if (n === 2) {
      await page.getByRole("button", { name: "Pause" }).click();
      await page.getByRole("button", { name: "Resume" }).click();
      await page.reload(); // the session survives a reload
      await page.getByLabel("Your answer").fill("Answer number 2. I planned the work with my team and we finished every task on time.");
    }
    await page.getByRole("button", { name: "Submit answer" }).click();
  }
  await expect(page.getByText("3 of 3 answered")).toBeVisible();

  await page.getByRole("button", { name: "Get feedback" }).first().click();
  const feedback = page.getByRole("region", { name: "Feedback" });
  await expect(feedback).toContainText("words", { timeout: 20_000 });
  await feedback.getByRole("button", { name: "I agree, send my answers" }).click();

  await page.getByRole("link", { name: "View report" }).click();
  const summary = page.getByRole("region", { name: "Summary" });
  await expect(summary).toContainText("3 questions", { timeout: 20_000 });
  await expect(summary).toContainText("No overall score"); // no AI key in tests

  await page.getByRole("link", { name: "Dashboard" }).click();
  await expect(page.getByTestId("stat-Interviews completed")).toHaveText("1");
  await expect(page.getByTestId("stat-Average score")).toHaveText("–");
  await expect(page.getByRole("region", { name: "This week's plan" }).getByRole("article")).toHaveCount(5);
});
