import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, expect, test, vi } from "vitest";
import App from "./App";
import { request } from "./api";
import { AuthProvider } from "./auth";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

const stubApi = () => vi.stubGlobal("fetch", vi.fn(async () => json({}, 401)));

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  );
}

test("the landing demo counts fillers as you type", async () => {
  stubApi();
  renderAt("/");
  fireEvent.change(screen.getByLabelText("Edit the sample answer"), { target: { value: "Um, I mean, yes" } });
  expect(screen.getByRole("status").textContent).toContain("4 words · 2 fillers");
});

test("sends a logged-out visitor from a private page to log in", async () => {
  stubApi();
  renderAt("/profile");
  expect(await screen.findByRole("form", { name: "Log in" })).toBeTruthy();
});

test("refreshes once on 401 and retries", async () => {
  const replies = [json({}, 401), json({ access_token: "t" }), json({ ok: true })];
  const fetch = vi.fn(async () => replies.shift()!);
  vi.stubGlobal("fetch", fetch);
  expect(await request("/me")).toEqual({ ok: true });
  expect(fetch).toHaveBeenCalledTimes(3);
});
