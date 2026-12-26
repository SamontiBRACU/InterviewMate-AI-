import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, request, type Me } from "../api";
import { useAuth } from "../auth";
import { card } from "../ui";

type Answer = {
  position: number;
  question: string;
  answer: string | null;
  answer_id: string;
  overall: number | null;
  state: "scored" | "too_short" | "waiting" | "no_ai" | "failed";
  improved_answer: string | null;
};
export type ReportData = {
  status: "waiting" | "partial" | "ready";
  rubric_version: string;
  overall: number | null;
  technical: number | null;
  communication: number | null;
  grammar: number | null;
  fluency: number | null;
  relevance: number | null;
  total_questions: number;
  answered: number;
  scored: number;
  dimensions: { dimension: string; score: number | null; weight: number; answers: number }[];
  strongest: number[];
  weakest: number[];
  improve: string[];
  grammar_patterns: Record<string, number>;
  practice_topics: string[];
  answers: Answer[];
};

const STATES = {
  scored: "",
  too_short: "Too short to score",
  waiting: "Still being analysed",
  no_ai: "No AI rating",
  failed: "Transcription failed",
};
const button = "rounded-lg border px-3 py-2 disabled:opacity-50";
const show = (v: number | null) => (v === null ? "–" : Math.round(v));

function List({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <section className={card}>
      <h3 className="font-semibold">{title}</h3>
      <ul className="list-disc pl-5">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </section>
  );
}

export default function Report() {
  const { id } = useParams();
  const { user, setUser } = useAuth();
  const [report, setReport] = useState<ReportData | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(
    () =>
      request<ReportData>(`/sessions/${id}/report`).then(
        (data) => {
          setError("");
          setReport(data);
        },
        (e) => setError(e instanceof ApiError ? e.message : "Could not load the report. Reload to try again."),
      ),
    [id],
  );

  useEffect(() => {
    load();
  }, [load]);

  // Poll while analysis is running; give up after about two minutes.
  const [polls, setPolls] = useState(0);
  useEffect(() => {
    if (report?.status !== "waiting" || polls >= 40) return;
    const timer = setTimeout(() => {
      setPolls((n) => n + 1);
      load();
    }, 3000);
    return () => clearTimeout(timer);
  }, [report, polls, load]);

  const unfinished = report?.answers.filter((a) => a.state === "waiting" || a.state === "no_ai") ?? [];

  async function analyseRest() {
    setBusy(true);
    setError("");
    try {
      if (!user?.ai_consent) setUser(await request<Me>("/me/ai-consent", "POST"));
      for (const a of unfinished) await request(`/answers/${a.answer_id}/analyze`, "POST");
      setPolls(0);
      setReport((old) => old && { ...old, status: "waiting" });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Network error. Try again.");
    } finally {
      setBusy(false);
    }
  }

  if (!report) return <p role={error ? "alert" : "status"}>{error || "Building your report…"}</p>;
  const question = (position: number) => report.answers.find((a) => a.position === position)!;
  const line = (p: number) => `Q${p} (${show(question(p).overall)}/100): ${question(p).question}`;

  return (
    <>
      <section className={card} aria-label="Summary">
        <h2 className="text-lg font-semibold">Interview report</h2>
        <p className="text-4xl font-bold">{report.overall === null ? "No overall score" : `${show(report.overall)}/100`}</p>
        <p>
          Based on {report.scored} scored answers out of {report.total_questions} questions.
        </p>
        {report.status === "waiting" && <p role="status">Some answers are still being analysed.</p>}
        {report.status === "partial" && <p role="status">Some answers have no AI rating, so this report is incomplete.</p>}
        {unfinished.length > 0 && (
          <div>
            <button className={button} disabled={busy} onClick={analyseRest}>
              Analyse the remaining answers
            </button>
            {!user?.ai_consent && <p className="text-sm">This sends your answers to Google Gemini, which may use them on its free tier.</p>}
          </div>
        )}
        <dl className="grid grid-cols-2 gap-2 sm:grid-cols-5">
          {(["technical", "communication", "grammar", "fluency", "relevance"] as const).map((name) => (
            <div key={name}>
              <dt className="text-sm capitalize">{name}</dt>
              <dd className="text-xl font-semibold">{show(report[name])}</dd>
            </div>
          ))}
        </dl>
        <p className="text-sm">A dash means it did not apply or could not be measured.</p>
      </section>
      <List title="Strongest answers" items={report.strongest.map(line)} />
      <List title="Weakest answers" items={report.weakest.map(line)} />
      <List title="Areas to improve" items={report.improve} />
      <List title="Grammar patterns" items={Object.entries(report.grammar_patterns).map(([t, n]) => `${t}: ${n}`)} />
      <List title="Practise next" items={report.practice_topics} />
      <section className={card}>
        <h3 className="font-semibold">Answers and suggestions</h3>
        {report.answers.map((a) => (
          <details key={a.answer_id}>
            <summary>
              Q{a.position}. {a.question} {a.overall !== null ? `(${show(a.overall)}/100)` : `(${STATES[a.state]})`}
            </summary>
            <p className="mt-2 whitespace-pre-wrap">{a.answer}</p>
            {a.improved_answer && (
              <p className="mt-2 whitespace-pre-wrap">
                <strong>Suggested: </strong>
                {a.improved_answer}
              </p>
            )}
          </details>
        ))}
      </section>
      <details className={card}>
        <summary>How the score is calculated (rubric {report.rubric_version})</summary>
        <p>
          Each dimension is the average over the answers that have it. The overall score is their weighted average, with
          weights rescaled when a dimension does not apply.
        </p>
        <ul>
          {report.dimensions.map((d) => (
            <li key={d.dimension}>
              {d.dimension}: {show(d.score)} · weight {d.weight * 100}% · {d.answers} answers
            </li>
          ))}
        </ul>
      </details>
      {error && <p role="alert" className="text-red-600">{error}</p>}
      <Link className="underline" to={`/sessions/${id}`}>
        Back to the interview and detailed feedback
      </Link>
    </>
  );
}
