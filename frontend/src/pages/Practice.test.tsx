import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { ExerciseCard, type Exercise } from "./Practice";

vi.mock("../auth", () => ({ useAuth: () => ({ user: { explanation_language: "bn" }, setUser: vi.fn() }) }));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("shows the Bengali note and explains a wrong choice", async () => {
  const exercise: Exercise = {
    id: "1", type: "grammar", level: "beginner", title: "Agreement", kind: "choice", done_today: false,
    content: { question: "Choose.", options: ["She work.", "She works."] }, explanation_bn: "ব্যাখ্যা",
  };
  const reply = { id: "a", status: "done", heard: null, score: 0, result: { correct: false, answer: 1, why: "Add -s." } };
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(reply))));
  render(<ExerciseCard exercise={exercise} onDone={() => {}} />);
  expect(screen.getByText("ব্যাখ্যা")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "She work." }));
  expect((await screen.findByRole("status")).textContent).toContain('The answer is "She works."');
});
