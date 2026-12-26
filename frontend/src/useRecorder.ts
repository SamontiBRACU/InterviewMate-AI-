import { useEffect, useRef, useState } from "react";

export const MAX_SECONDS = 180;
export type RecorderState = "idle" | "starting" | "recording" | "paused" | "recorded";

const TYPES = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"];

export function recordingSupported(): boolean {
  return typeof MediaRecorder !== "undefined" && !!navigator.mediaDevices?.getUserMedia;
}

function explain(error: unknown): string {
  const name = error instanceof DOMException ? error.name : "";
  if (name === "NotAllowedError") return "Microphone access was blocked. Allow it in your browser settings, or type your answer.";
  if (name === "NotFoundError") return "No microphone was found. Connect one, or type your answer.";
  if (name === "NotReadableError") return "Another program is using the microphone.";
  return "Recording failed. Try again, or type your answer.";
}

export function useRecorder() {
  const [state, setState] = useState<RecorderState>("idle");
  const [seconds, setSeconds] = useState(0);
  const [blob, setBlob] = useState<Blob | null>(null);
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");
  const recorder = useRef<MediaRecorder | null>(null);
  const generation = useRef(0); // ignores events from a recorder that was thrown away

  function release() {
    const current = recorder.current;
    recorder.current = null;
    if (!current) return;
    if (current.state !== "inactive") current.stop();
    current.stream.getTracks().forEach((track) => track.stop()); // turns the microphone light off
  }

  function reset() {
    generation.current += 1;
    release();
    setBlob(null);
    setSeconds(0);
    setError("");
    setState("idle");
  }

  async function start() {
    reset();
    const mine = generation.current;
    setState("starting");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (mine !== generation.current) return stream.getTracks().forEach((track) => track.stop());
      const type = TYPES.find((t) => MediaRecorder.isTypeSupported(t));
      const media = new MediaRecorder(stream, { mimeType: type, audioBitsPerSecond: 64000 });
      const chunks: Blob[] = [];
      media.ondataavailable = (event) => chunks.push(event.data);
      media.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        if (mine !== generation.current) return;
        setBlob(new Blob(chunks, { type: media.mimeType }));
        setState("recorded");
      };
      media.onerror = () => {
        reset();
        setError("Recording failed. Try again, or type your answer.");
      };
      recorder.current = media;
      media.start(1000);
      setState("recording");
    } catch (e) {
      if (mine !== generation.current) return;
      setState("idle");
      setError(explain(e));
    }
  }

  const pause = () => {
    recorder.current?.pause();
    setState("paused");
  };
  const resume = () => {
    recorder.current?.resume();
    setState("recording");
  };
  const stop = () => recorder.current?.stop();

  useEffect(() => {
    if (state !== "recording") return;
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, [state]);

  useEffect(() => {
    if (seconds >= MAX_SECONDS) stop();
  }, [seconds]);

  useEffect(() => {
    if (!blob) return setUrl("");
    const next = URL.createObjectURL(blob);
    setUrl(next);
    return () => URL.revokeObjectURL(next);
  }, [blob]);

  useEffect(
    () => () => {
      generation.current += 1;
      release();
    },
    [],
  );

  return { state, seconds, blob, url, error, start, pause, resume, stop, reset };
}
