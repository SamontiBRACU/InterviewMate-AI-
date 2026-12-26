import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { TrendSection } from "./Dashboard";

afterEach(cleanup);

test("lists the same values as the chart and does not overclaim", () => {
  globalThis.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
  const point = { grammar: 80, fluency: null, vocabulary: 60 };
  render(
    <TrendSection
      trends={{
        recurring_mistakes: [], words: [],
        series: [{ rubric_version: "v1", category: "hr", difficulty: "beginner", language: "en",
          points: [{ date: "2026-12-01", overall: 60, ...point }, { date: "2026-12-08", overall: 66.4, ...point }] }],
      }}
    />,
  );
  expect(screen.getByRole("table").textContent).toContain("66");
  expect(screen.getByText(/6 points higher/).textContent).toContain("not proof");
});
