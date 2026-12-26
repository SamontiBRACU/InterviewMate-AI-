import { useEffect, useRef, useState } from "react";
import { ApiError, request } from "../api";
import { useAuth } from "../auth";
import { speak } from "../speak";
import { card } from "../ui";
import VoiceAnswer from "../VoiceAnswer";

export type Exercise = {
  id: string;
  type: string;
  level: string;
  title: string;
  kind: "speak" | "choice";
  content: { text?: string; sound?: string; passage?: string; question?: string; options?: string[]; say?: string };
  explanation_bn: string | null;
  done_today: boolean;
};
type Attempt = {
  id: string;
  status: "queued" | "processing" | "done" | "failed" | "draft";
  heard: string | null;
  score: number | null;
  result: { correct?: boolean; answer?: number; why?: string; missed?: string[]; matched?: number; total?: number; error?: string } | null;
};

const TYPES: Record<string, string> = {
  read_aloud: "Read aloud",
  repetition: "Listen and repeat",
  phoneme: "Sound practice",
  minimal_pair: "Minimal pairs",
  word_stress: "Word stress",
  vocabulary: "Vocabulary",
  grammar: "Grammar",
  listen_speak: "Listen and answer",
};
const button = "rounded-lg border px-3 py-2 disabled:opacity-50";

export function ExerciseCard({ exercise, onDone }: { exercise: Exercise; onDone: () => void }) {
  const { user } = useAuth();
  const [attempt, setAttempt] = useState<Attempt | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const alive = useRef(true);
  const { content, type } = exercise;
  const bangla = user?.explanation_language === "bn";
  // What the browser voice says. For "listen and answer" the passage is heard, not shown.
  const spoken = content.say ?? content.passage ?? content.text;

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  async function run(work: () => Promise<Attempt>) {
    setBusy(true);
    setError("");
    try {
      let result = await work();
      setAttempt(result);
      for (let i = 0; i < 40 && alive.current && ["queued", "processing"].includes(result.status); i++) {
        await new Promise((done) => setTimeout(done, 1500));
        result = await request<Attempt>(`/attempts/${result.id}`);
        setAttempt(result);
      }
      if (result.status === "done") onDone();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Network error. Try again.");
    } finally {
      setBusy(false);
    }
  }

  function send(audio: Blob) {
    const form = new FormData();
    form.append("file", audio, "practice");
    run(() => request<Attempt>(`/exercises/${exercise.id}/recordings`, "POST", form));
  }

  const result = attempt?.result;
  const waiting = attempt && ["queued", "processing"].includes(attempt.status);

  return (
    <article className={card} aria-label={exercise.title}>
      <p className="text-sm">
        {TYPES[type]} · {exercise.level}
        {exercise.done_today && " · done today"}
      </p>
      <h3 className="font-semibold">
        {exercise.title}
        {content.sound && ` (/${content.sound}/)`}
      </h3>
      {bangla && exercise.explanation_bn && <p lang="bn">{exercise.explanation_bn}</p>}
      {content.text && <p className="text-lg">{content.text}</p>}
      {content.question && <p>{content.question}</p>}
      {spoken && (
        <div className="flex flex-wrap gap-2">
          <button className={button} onClick={() => !speak(spoken, "en") && setError("This browser has no speech voice.")}>
            Listen
          </button>
          <button className={button} onClick={() => speak(spoken, "en", 0.7)}>
            Listen slowly
          </button>
        </div>
      )}
      {content.options && (
        <div className="flex flex-wrap gap-2">
          {content.options.map((option, choice) => (
            <button
              key={option}
              className={button}
              disabled={busy}
              onClick={() => run(() => request<Attempt>(`/exercises/${exercise.id}/attempts`, "POST", { choice }))}
            >
              {option}
            </button>
          ))}
        </div>
      )}
      {exercise.kind === "speak" && (
        <>
          <VoiceAnswer busy={busy} disabled={false} onSubmit={send} />
          <p className="text-sm">This checks which words were recognised. It does not score pronunciation or accent.</p>
        </>
      )}
      {waiting && <p role="status">Checking…</p>}
      {attempt?.status === "failed" && <p role="alert">{result?.error}</p>}
      {attempt?.status === "done" && result && (
        <div role="status">
          {result.correct !== undefined ? (
            <p>
              {result.correct ? "Correct." : `Not quite. The answer is "${content.options?.[result.answer!]}".`} {result.why}
            </p>
          ) : (
            <>
              <p>
                {type === "listen_speak" ? "Key words found" : "Words recognised"}: {result.matched} of {result.total}
              </p>
              {!!result.missed?.length && <p>Not heard: {result.missed.join(", ")}</p>}
              <p>Heard: {attempt.heard}</p>
            </>
          )}
        </div>
      )}
      {error && <p role="alert">{error}</p>}
    </article>
  );
}

export default function Practice() {
  const [type, setType] = useState("daily");
  const [level, setLevel] = useState("beginner");
  const [items, setItems] = useState<Exercise[] | null>(null);
  const [version, setVersion] = useState(0);
  const [error, setError] = useState("");
  const path = type === "daily" ? "/exercises/daily" : `/exercises?type=${type}&level=${level}`;

  useEffect(() => {
    setItems(null);
  }, [path]);

  useEffect(() => {
    let current = true;
    request<Exercise[]>(path).then(
      (data) => current && (setItems(data), setError("")),
      () => current && setError("Could not load exercises. Reload to try again."),
    );
    return () => {
      current = false;
    };
  }, [path, version]);

  const select = "rounded-lg border bg-transparent p-2";
  return (
    <>
      <div className="flex flex-wrap gap-3">
        <label>
          Practice{" "}
          <select className={select} value={type} onChange={(e) => setType(e.target.value)}>
            <option value="daily">Today's set</option>
            {Object.entries(TYPES).map(([value, name]) => (
              <option key={value} value={value}>
                {name}
              </option>
            ))}
          </select>
        </label>
        {type !== "daily" && (
          <label>
            Level{" "}
            <select className={select} value={level} onChange={(e) => setLevel(e.target.value)}>
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
          </label>
        )}
      </div>
      {error && <p role="alert">{error}</p>}
      {!items && !error && <p role="status">Loading…</p>}
      {items?.map((exercise) => (
        <ExerciseCard key={exercise.id} exercise={exercise} onDone={() => setVersion((v) => v + 1)} />
      ))}
    </>
  );
}
