import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, test, vi } from "vitest";
import Report, { type ReportData } from "./Report";

vi.mock("../auth", () => ({ useAuth: () => ({ user: { ai_consent: true }, setUser: vi.fn() }) }));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("shows scores, and a dash where a score does not apply", async () => {
  const report: ReportData = {
    status: "ready", rubric_version: "v1", overall: 72.4, technical: null, communication: 70, grammar: 80,
    fluency: null, relevance: 75, total_questions: 3, answered: 1, scored: 1, dimensions: [], strongest: [],
    weakest: [], improve: ["Revise."], grammar_patterns: {}, practice_topics: [],
    answers: [{ position: 1, question: "Why?", answer: "Because.", answer_id: "a", overall: 72.4, state: "scored", improved_answer: null }],
  };
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify(report))));
  render(
    <MemoryRouter>
      <Report />
    </MemoryRouter>,
  );
  expect(await screen.findByText("72/100")).toBeTruthy();
  expect(screen.getAllByText("–")).toHaveLength(2);
});
