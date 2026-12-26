import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import Admin from "./Admin";

vi.mock("../auth", () => ({ useAuth: () => ({ user: { id: "me" } }) }));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("offers no deactivate button for your own account", async () => {
  globalThis.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
  const row = { full_name: "A", role: "admin", is_active: true, verified: true, daily_ai_limit: 5, ai_requests_24h: 0 };
  const users = [{ ...row, id: "me", email: "me@x.test" }, { ...row, id: "other", email: "other@x.test" }];
  const usage = { days: [], operations: [] };
  vi.stubGlobal("fetch", vi.fn(async (url: string) => new Response(JSON.stringify(url.includes("/usage") ? usage : users))));
  render(<Admin />);
  fireEvent.click(screen.getByRole("button", { name: "Users" }));
  await screen.findByRole("listitem", { name: "other@x.test" });
  expect(screen.getAllByRole("button", { name: "Deactivate" })).toHaveLength(1);
});
