import { expect, test } from "@playwright/test";
import { emailedLink } from "./mail";

test.skip(!process.env.E2E_FAKE_STT, "needs scripts/fake_stt.py and STT_BASE_URL pointing at it");
test.use({
  permissions: ["microphone"],
  launchOptions: { args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"] },
});

test("record, play back, submit and read the transcript", async ({ page, request }) => {
  const email = `voice-${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full name").fill("Voice Learner");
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
  await page.getByLabel("Job position").fill("Developer");
  await page.getByLabel("Industry").fill("Software");
  await page.getByLabel("Length").selectOption("9");
  await page.getByRole("button", { name: "Start interview" }).click();

  await page.getByRole("button", { name: "I agree, allow recording" }).click();
  await page.getByRole("button", { name: "Record", exact: true }).click();
  await page.getByRole("button", { name: "Pause recording" }).click();
  await page.getByRole("button", { name: "Resume recording" }).click();
  await expect(page.getByRole("timer")).toContainText("0:02");
  await page.getByRole("button", { name: "Stop" }).click();
  await expect(page.getByLabel("Your recording")).toBeVisible();
  await page.getByRole("button", { name: "Submit recording" }).click();

  await expect(page.getByText("This is the fake transcript.")).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("Question 2 of 3")).toBeVisible();
  await page.getByRole("button", { name: "Listen to your recording" }).click();
  await expect(page.getByLabel("Recording for question 1")).toBeVisible();
});
