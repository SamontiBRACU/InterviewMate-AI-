import { useEffect, useRef, useState } from "react";
import { ApiError, request, type Me } from "./api";
import { useAuth } from "./auth";

type Analysis = {
  status: "pending" | "ready";
  feedback: {
    note?: "too_short" | "consent_required" | "not_configured" | "daily_limit" | "provider_error" | null;
    metrics?: {
      word_count: number;
      words_per_minute?: number;
      long_pauses?: number;
      fillers?: Record<string, number>;
    };
    improved_answer?: string;
    follow_up_question?: string;
    tips?: string[];
    phrasing?: string[];
    practice_topics?: string[];
    vocabulary?: { word: string; suggestion: string; reason: string }[];
  };
  scores: { dimension: string; score: number | null; source: string; evidence: { quote?: string } }[];
  grammar_errors: { original: string; correction: string; explanation: string }[];
};

const NOTES = {
  too_short: "Not enough speech to score. Aim for at least 15 words.",
  consent_required: "AI feedback is off, so only measured results are shown.",
  not_configured: "AI feedback is not set up on this server, so only measured results are shown.",
  daily_limit: "Daily AI limit reached. Try again tomorrow.",
  provider_error: "The AI service did not answer. Try again in a minute.",
};
const LABELS: Record<string, string> = {
  relevance: "Relevance",
  knowledge: "Role knowledge",
  completeness: "Completeness and coherence",
  grammar: "Grammar",
  fluency: "Fluency",
  vocabulary: "Vocabulary and professionalism",
};
const button = "rounded-lg border px-3 py-2 disabled:opacity-50";

function List({ title, items }: { title: string; items?: string[] }) {
  if (!items?.length) return null;
  return (
    <div>
      <h4 className="font-medium">{title}</h4>
      <ul className="list-disc pl-5">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

export default function Feedback(props: { answerId: string; answer: string; onFollowUp?: () => void }) {
  const { user, setUser } = useAuth();
  const [data, setData] = useState<Analysis | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const alive = useRef(true);

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  async function load() {
    setBusy(true);
    setError("");
    try {
      let result = await request<Analysis>(`/answers/${props.answerId}/analyze`, "POST");
      for (let tries = 0; result.status === "pending" && tries < 45 && alive.current; tries++) {
        await new Promise((done) => setTimeout(done, 2000));
        result = await request<Analysis>(`/answers/${props.answerId}/analysis`);
      }
      if (result.status === "pending") setError("Still working. Try again shortly.");
      else setData(result);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Network error. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function allow() {
    try {
      setUser(await request<Me>("/me/ai-consent", "POST"));
      await load();
    } catch {
      setError("Could not save. Try again.");
    }
  }

  const feedback = data?.feedback;
  const metrics = feedback?.metrics;
  const fillers = Object.entries(metrics?.fillers ?? {});

  return (
    <div className="space-y-3 text-sm">
      {(!data || (feedback?.note && feedback.note !== "too_short")) && (
        <button className={button} disabled={busy} onClick={load}>
          {busy ? "Analysing…" : data ? "Try AI feedback again" : "Get feedback"}
        </button>
      )}
      {error && <p role="alert">{error}</p>}
      {data && (
        <section aria-label="Feedback" className="space-y-3 rounded-lg border p-3">
          {feedback?.note && <p role="status">{NOTES[feedback.note]}</p>}
          {!user?.ai_consent && feedback?.note === "consent_required" && (
            <div>
              <p>Allowing this sends your question and answer text to Google Gemini. On its free tier Google may use them to improve its products.</p>
              <button className={button} onClick={allow}>
                I agree, send my answers
              </button>
            </div>
          )}
          {metrics && (
            <p>
              {metrics.word_count} words
              {metrics.words_per_minute !== undefined && ` · ${metrics.words_per_minute} words per minute`}
              {metrics.long_pauses !== undefined && ` · ${metrics.long_pauses} long pauses`}
              {fillers.length > 0 && ` · fillers: ${fillers.map(([w, n]) => `${w} ×${n}`).join(", ")}`}
            </p>
          )}
          <ul>
            {data.scores
              .filter((s) => s.score !== null)
              .map((s) => (
                <li key={s.dimension}>
                  <span className="flex justify-between">
                    <span>
                      {LABELS[s.dimension]} <em>({s.source === "measured" ? "measured" : s.source === "combined" ? "measured and AI" : "AI rating"})</em>
                    </span>
                    <strong>{Math.round(s.score!)}/100</strong>
                  </span>
                  <progress className="w-full" max={100} value={s.score!} aria-label={LABELS[s.dimension]} />
                  {s.evidence.quote && <q>{s.evidence.quote}</q>}
                </li>
              ))}
          </ul>
          {data.grammar_errors.length > 0 && (
            <div>
              <h4 className="font-medium">Corrections</h4>
              <ul className="space-y-1">
                {data.grammar_errors.map((e) => (
                  <li key={e.original}>
                    <del>{e.original}</del> → <ins>{e.correction}</ins>: {e.explanation}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <List title="Tips" items={feedback?.tips} />
          <List title="Professional phrasing" items={feedback?.phrasing} />
          <List title="Better words" items={feedback?.vocabulary?.map((v) => `${v.word} → ${v.suggestion}: ${v.reason}`)} />
          <List title="Practise next" items={feedback?.practice_topics} />
          {feedback?.improved_answer && (
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <h4 className="font-medium">Your answer</h4>
                <p className="whitespace-pre-wrap">{props.answer}</p>
              </div>
              <div>
                <h4 className="font-medium">Improved version</h4>
                <p className="whitespace-pre-wrap">{feedback.improved_answer}</p>
              </div>
            </div>
          )}
          {feedback?.follow_up_question && props.onFollowUp && (
            <button className={button} onClick={props.onFollowUp}>
              Practise a follow-up question
            </button>
          )}
        </section>
      )}
    </div>
  );
}
