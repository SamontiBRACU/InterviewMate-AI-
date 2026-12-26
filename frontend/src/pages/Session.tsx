import { Volume2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, request, requestBlob } from "../api";
import { canSpeak, speak } from "../speak";
import { card } from "../ui";
import Feedback from "../Feedback";
import VoiceAnswer from "../VoiceAnswer";

type Question = {
  id: string;
  position: number;
  text: string;
  source: "ai" | "bank";
  answer: string | null;
  mode: "voice" | "text" | null;
  processing: "queued" | "processing" | "done" | "failed" | null;
  error: string | null;
  recording_id: string | null;
  answer_id: string | null;
  is_follow_up: boolean;
};
export type SessionState = {
  id: string;
  status: "in_progress" | "paused" | "completed" | "abandoned" | "evaluating" | "failed";
  language: "en" | "bn";
  total: number;
  answered: Question[];
  current: Question | null;
};

const button = "rounded-lg border px-3 py-2 disabled:opacity-50";
const area = "mt-1 block w-full rounded-lg border border-slate-300 bg-white p-2 dark:border-slate-700 dark:bg-slate-900";

type Props = { q: Question; canFollowUp: boolean; run: (call: Promise<SessionState>) => Promise<void> };

function Answer({ q, canFollowUp, run }: Props) {
  const [url, setUrl] = useState("");
  const [typed, setTyped] = useState("");
  const [error, setError] = useState("");
  const waiting = q.processing === "queued" || q.processing === "processing";

  useEffect(() => () => URL.revokeObjectURL(url), [url]);

  return (
    <div className="space-y-2">
      <p className="font-medium">
        {q.position}. {q.is_follow_up && "Follow-up: "}
        {q.text}
      </p>
      {waiting && <p role="status">Transcribing…</p>}
      {q.answer && <p className="whitespace-pre-wrap">{q.answer}</p>}
      {q.recording_id &&
        (url ? (
          <audio controls src={url} aria-label={`Recording for question ${q.position}`} />
        ) : (
          <button
            className="underline"
            onClick={() =>
              requestBlob(`/recordings/${q.recording_id}/audio`).then(
                (blob) => setUrl(URL.createObjectURL(blob)),
                () => setError("Could not load the recording."),
              )
            }
          >
            Listen to your recording
          </button>
        ))}
      {q.processing === "done" && q.answer_id && (
        <Feedback
          answerId={q.answer_id}
          answer={q.answer ?? ""}
          onFollowUp={canFollowUp ? () => run(request(`/questions/${q.id}/follow-up`, "POST")) : undefined}
        />
      )}
      {q.processing === "failed" && (
        <>
          <p role="alert" className="text-red-600">{q.error}</p>
          <button className={button} onClick={() => run(request(`/questions/${q.id}/retry`, "POST"))}>
            Retry transcription
          </button>
          <textarea className={area} aria-label={`Type answer ${q.position}`} value={typed} maxLength={5000} onChange={(e) => setTyped(e.target.value)} />
          <button className={button} disabled={!typed.trim()} onClick={() => run(request(`/questions/${q.id}/submit`, "POST", { text: typed }))}>
            Use typed answer
          </button>
        </>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}

export default function Session() {
  const { id } = useParams();
  const [state, setState] = useState<SessionState | null>(null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [autoRead, setAutoRead] = useState(false);
  const [noVoice, setNoVoice] = useState(false);

  async function run(call: Promise<SessionState>, after?: () => void) {
    setBusy(true);
    setError("");
    try {
      setState(await call);
      after?.();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Network error. Your answer is still here; try again.");
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    run(request<SessionState>(`/sessions/${id}`));
  }, [id]);

  // Check every 2 seconds while a transcription is pending.
  const pending = state?.answered.some((q) => q.processing === "queued" || q.processing === "processing");
  useEffect(() => {
    if (!pending) return;
    const timer = setTimeout(() => {
      request<SessionState>(`/sessions/${id}`).then(setState, () => setState((s) => s && { ...s }));
    }, 2000);
    return () => clearTimeout(timer);
  }, [pending, state, id]);

  const question = state?.current;
  useEffect(() => {
    if (autoRead && question && state) setNoVoice(!speak(question.text, state.language));
    return () => {
      if (canSpeak()) speechSynthesis.cancel();
    };
  }, [question?.id, autoRead]);

  if (!state) return <p role={error ? "alert" : "status"}>{error || "Loading…"}</p>;
  const current = state.current;
  const paused = state.status === "paused";
  const act = (action: string) => run(request<SessionState>(`/sessions/${state.id}/${action}`, "POST"));

  async function sendRecording(questionId: string, audio: Blob) {
    const form = new FormData();
    form.append("file", audio, "answer");
    const saved = await request<{ id: string }>(`/questions/${questionId}/recordings`, "POST", form);
    return request<SessionState>(`/questions/${questionId}/submit`, "POST", { recording_id: saved.id });
  }

  return (
    <>
      {current ? (
        <section className={card}>
          <p className="text-sm">
            Question {current.position} of {state.total} · {current.source === "ai" ? "AI generated" : "question bank"} ·{" "}
            {paused ? "Paused" : "In progress"}
          </p>
          <h2 className="text-lg font-semibold" lang={state.language}>
            {current.text}
          </h2>
          {canSpeak() && (
            <div className="flex flex-wrap items-center gap-3">
              <button className={button} aria-label="Read question aloud" onClick={() => setNoVoice(!speak(current.text, state.language))}>
                <Volume2 size={16} />
              </button>
              <label className="text-sm">
                <input type="checkbox" checked={autoRead} onChange={(e) => setAutoRead(e.target.checked)} /> Read each question aloud
              </label>
              {noVoice && <span role="status">No voice for this language on this device.</span>}
            </div>
          )}
          {/* key: a new question starts with a fresh recorder */}
          <VoiceAnswer
            key={current.id}
            busy={busy}
            disabled={paused}
            onSubmit={(audio) => run(sendRecording(current.id, audio), () => setText(""))}
          />
          <label className="block text-sm font-medium">
            Or type your answer
            <textarea className={area} rows={5} maxLength={5000} value={text} disabled={paused} onChange={(e) => setText(e.target.value)} />
          </label>
          <div className="flex flex-wrap gap-3">
            <button
              className="rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white disabled:opacity-50"
              disabled={busy || paused || !text.trim()}
              onClick={() => run(request<SessionState>(`/questions/${current.id}/submit`, "POST", { text }), () => setText(""))}
            >
              Submit answer
            </button>
            <button className={button} disabled={busy} onClick={() => act(paused ? "resume" : "pause")}>
              {paused ? "Resume" : "Pause"}
            </button>
            <button className={button} disabled={busy} onClick={() => act("finish")}>
              Finish early
            </button>
          </div>
        </section>
      ) : (
        <section className={card}>
          <h2 className="text-lg font-semibold">Interview ended</h2>
          <p>
            {state.answered.length} of {state.total} answered. Get feedback on each answer below, or open the full report.
          </p>
          {state.status === "completed" && (
            <Link className="mr-4 underline" to={`/sessions/${state.id}/report`}>
              View report
            </Link>
          )}
          <Link className="underline" to="/interviews">
            Back to interviews
          </Link>
        </section>
      )}
      {error && <p role="alert" className="text-red-600">{error}</p>}
      {state.answered.length > 0 && (
        <section className={card}>
          <h2 className="font-semibold">Your answers</h2>
          {state.answered.map((q) => (
            <Answer key={q.id} q={q} canFollowUp={state.status !== "abandoned"} run={(call) => run(call)} />
          ))}
        </section>
      )}
    </>
  );
}
