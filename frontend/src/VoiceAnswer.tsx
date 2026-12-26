import { Mic, Pause, Play, Square } from "lucide-react";
import { useState } from "react";
import { request, type Me } from "./api";
import { useAuth } from "./auth";
import { MAX_SECONDS, recordingSupported, useRecorder } from "./useRecorder";

const button = "inline-flex items-center gap-2 rounded-lg border px-3 py-2 disabled:opacity-50";
const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

export default function VoiceAnswer(props: { busy: boolean; disabled: boolean; onSubmit: (audio: Blob) => void }) {
  const { user, setUser } = useAuth();
  const recorder = useRecorder();
  const [consentError, setConsentError] = useState("");
  const { state } = recorder;

  if (!recordingSupported()) {
    return <p role="status">This browser cannot record here. Type your answer instead.</p>;
  }
  if (!user?.recording_consent) {
    return (
      <div className="space-y-2">
        <p className="text-sm">
          To answer by voice, allow recording. Your audio is stored for {user?.audio_retention_days} days and sent to a
          speech-to-text service (Groq). You can delete it or withdraw permission at any time.
        </p>
        <button
          className={button}
          onClick={() =>
            request<Me>("/me/recording-consent", "POST").then(setUser, () => setConsentError("Could not save. Try again."))
          }
        >
          I agree, allow recording
        </button>
        {consentError && <p role="alert">{consentError}</p>}
      </div>
    );
  }

  const active = state === "recording" || state === "paused";
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-3">
        {!active && (
          <button className={button} disabled={props.disabled || state === "starting"} onClick={recorder.start}>
            <Mic size={16} /> {state === "recorded" ? "Record again" : "Record"}
          </button>
        )}
        {state === "recording" && (
          <button className={button} onClick={recorder.pause}>
            <Pause size={16} /> Pause recording
          </button>
        )}
        {state === "paused" && (
          <button className={button} onClick={recorder.resume}>
            <Play size={16} /> Resume recording
          </button>
        )}
        {active && (
          <button className={button} onClick={recorder.stop}>
            <Square size={16} /> Stop
          </button>
        )}
        <span role="timer">
          {clock(recorder.seconds)} / {clock(MAX_SECONDS)}
        </span>
        {state === "recording" && <span className="text-red-600">● Recording</span>}
      </div>
      {recorder.url && (
        <>
          <audio controls src={recorder.url} aria-label="Your recording" />
          <button
            className="block rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white disabled:opacity-50"
            disabled={props.busy || props.disabled}
            onClick={() => recorder.blob && props.onSubmit(recorder.blob)}
          >
            Submit recording
          </button>
        </>
      )}
      {recorder.error && <p role="alert" className="text-red-600">{recorder.error}</p>}
    </div>
  );
}
