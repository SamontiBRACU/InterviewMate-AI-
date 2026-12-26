import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import VoiceAnswer from "./VoiceAnswer";

const user = { recording_consent: true, audio_retention_days: 30, ai_consent: false };
vi.mock("./auth", () => ({ useAuth: () => ({ user, setUser: vi.fn() }) }));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("offers typing when the browser cannot record", () => {
  render(<VoiceAnswer busy={false} disabled={false} onSubmit={() => {}} />);
  expect(screen.getByRole("status").textContent).toContain("Type your answer");
});

test("explains a blocked microphone", async () => {
  vi.stubGlobal("MediaRecorder", class {});
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    value: { getUserMedia: () => Promise.reject(new DOMException("no", "NotAllowedError")) },
  });
  render(<VoiceAnswer busy={false} disabled={false} onSubmit={() => {}} />);
  fireEvent.click(screen.getByRole("button", { name: /Record/ }));
  expect((await screen.findByRole("alert")).textContent).toContain("blocked");
});
