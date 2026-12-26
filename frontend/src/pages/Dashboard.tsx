import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { request } from "../api";
import { useAuth } from "../auth";
import { card } from "../ui";
import { ExerciseCard, type Exercise } from "./Practice";

export type Summary = {
  interviews_completed: number;
  scored_interviews: number;
  average_score: number | null;
  speaking_minutes: number;
  recent: { session_id: string; job_position: string; category: string; status: string; started_at: string; score: number | null }[];
  weeks: { week_start: string; interviews: number; exercises: number; speaking_minutes: number }[];
  practice: { type: string; attempts: number; average: number }[];
};
export type Trends = {
  series: {
    rubric_version: string;
    category: string;
    difficulty: string;
    language: string;
    points: { date: string; overall: number; grammar: number | null; fluency: number | null; vocabulary: number | null }[];
  }[];
  recurring_mistakes: { error_type: string; count: number; original: string; correction: string }[];
  words: { word: string; suggestion: string | null; times_seen: number }[];
};
type Plan = { week_start: string; items: { reason: string; done: boolean; exercise: Exercise }[] };

const LINES = [
  ["overall", "#4f46e5"],
  ["grammar", "#059669"],
  ["fluency", "#d97706"],
  ["vocabulary", "#db2777"],
] as const;

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className={card}>
      <p className="text-sm">{label}</p>
      <p className="text-2xl font-semibold" data-testid={`stat-${label}`}>
        {value}
      </p>
    </div>
  );
}

export function TrendSection({ trends }: { trends: Trends }) {
  const [index, setIndex] = useState(0);
  const series = trends.series[index];
  if (!series) return <p>Trends appear after your first fully scored interview.</p>;
  const points = series.points.map((p, i) => ({ ...p, label: `${i + 1}. ${p.date}` }));
  const change = points.length > 1 ? points[points.length - 1].overall - points[points.length - 2].overall : null;
  return (
    <>
      <label className="block text-sm">
        Compare interviews of type{" "}
        <select className="rounded-lg border bg-transparent p-2" value={index} onChange={(e) => setIndex(Number(e.target.value))}>
          {trends.series.map((s, i) => (
            <option key={i} value={i}>
              {s.category} · {s.difficulty} · {s.language} · rubric {s.rubric_version}
            </option>
          ))}
        </select>
      </label>
      <div className="h-64" aria-hidden="true">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points}>
            <CartesianGrid strokeDasharray="3 3" opacity={0.3} />
            <XAxis dataKey="label" tickFormatter={(label: string) => label.split(". ")[0]} />
            <YAxis domain={[0, 100]} width={32} />
            <Tooltip />
            <Legend />
            {LINES.map(([key, color]) => (
              <Line key={key} dataKey={key} stroke={color} strokeWidth={2} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <table className="w-full text-left text-sm">
        <caption className="sr-only">Scores by interview</caption>
        <thead>
          <tr>
            <th>Interview</th>
            {LINES.map(([key]) => (
              <th key={key} className="capitalize">
                {key}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {points.map((p) => (
            <tr key={p.label}>
              <td>{p.label}</td>
              {LINES.map(([key]) => (
                <td key={key}>{p[key] === null ? "–" : Math.round(p[key]!)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {change !== null && (
        <p className="text-sm">
          Latest overall is {Math.abs(Math.round(change))} points {change >= 0 ? "higher" : "lower"} than the one before.
          Questions differ, so one change is not proof of improvement or decline.
        </p>
      )}
    </>
  );
}

export default function Dashboard() {
  const { user } = useAuth();
  const [data, setData] = useState<{ summary: Summary; trends: Trends } | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [error, setError] = useState("");
  const fail = () => setError("Could not load part of the dashboard. Reload to try again.");

  const loadPlan = useCallback(() => request<Plan>("/learning/plan").then(setPlan, fail), []);

  useEffect(() => {
    // The plan uses the results the summary brings up to date, so load it afterwards.
    request<Summary>("/dashboard/summary")
      .then(async (summary) => {
        setData({ summary, trends: await request<Trends>("/dashboard/trends") });
        await loadPlan();
      })
      .catch(fail);
  }, [loadPlan]);

  const summary = data?.summary;
  return (
    <>
      <h2 className="text-lg font-semibold">Welcome, {user?.full_name}</h2>
      <p>
        <Link className="underline" to="/interviews">
          Start an interview
        </Link>{" "}
        or{" "}
        <Link className="underline" to="/practice">
          practise speaking
        </Link>
        .
      </p>
      {error && <p role="alert">{error}</p>}
      {!summary && !error && <p role="status">Loading…</p>}
      {summary && data && (
        <>
          <div className="grid grid-cols-2 gap-3">
            <Stat label="Interviews completed" value={summary.interviews_completed} />
            <Stat label="Average score" value={summary.average_score ?? "–"} />
            <Stat label="Speaking minutes" value={summary.speaking_minutes} />
            <Stat label="Scored interviews" value={summary.scored_interviews} />
          </div>
          <section className={card} aria-label="Weekly activity">
            <h3 className="font-semibold">Last 8 weeks</h3>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={summary.weeks}>
                  <XAxis dataKey="week_start" tickFormatter={(d: string) => d.slice(5)} />
                  <YAxis allowDecimals={false} width={32} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="interviews" fill="#4f46e5" />
                  <Bar dataKey="exercises" fill="#059669" />
                  <Bar dataKey="speaking_minutes" name="speaking minutes" fill="#d97706" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>
          <section className={card} aria-label="Score trends">
            <h3 className="font-semibold">Score trends</h3>
            <TrendSection trends={data.trends} />
          </section>
          {data.trends.recurring_mistakes.length > 0 && (
            <section className={card}>
              <h3 className="font-semibold">Repeated mistakes (30 days)</h3>
              <ul className="list-disc pl-5">
                {data.trends.recurring_mistakes.map((m) => (
                  <li key={m.error_type}>
                    {m.error_type} ×{m.count}: <del>{m.original}</del> → <ins>{m.correction}</ins>
                  </li>
                ))}
              </ul>
            </section>
          )}
          {data.trends.words.length > 0 && (
            <section className={card}>
              <h3 className="font-semibold">Words to upgrade</h3>
              <ul className="list-disc pl-5">
                {data.trends.words.map((w) => (
                  <li key={w.word}>
                    {w.word} → {w.suggestion}
                  </li>
                ))}
              </ul>
            </section>
          )}
          {summary.practice.length > 0 && (
            <section className={card}>
              <h3 className="font-semibold">Practice results (30 days)</h3>
              <ul>
                {summary.practice.map((p) => (
                  <li key={p.type}>
                    {p.type.replace("_", " ")}: {p.average} average over {p.attempts} attempts
                  </li>
                ))}
              </ul>
            </section>
          )}
          <section className={card}>
            <h3 className="font-semibold">Recent interviews</h3>
            {summary.recent.length === 0 && <p>None yet.</p>}
            <ul>
              {summary.recent.map((r) => (
                <li key={r.session_id}>
                  <Link className="underline" to={`/sessions/${r.session_id}${r.status === "completed" ? "/report" : ""}`}>
                    {r.job_position} · {r.category}
                  </Link>{" "}
                  · {new Date(r.started_at).toLocaleDateString()} · {r.score ?? r.status.replace("_", " ")}
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
      {plan && (
        <section className="space-y-3" aria-label="This week's plan">
          <h3 className="font-semibold">
            This week's plan: {plan.items.filter((i) => i.done).length} of {plan.items.length} done
          </h3>
          <button
            className="rounded-lg border px-3 py-2"
            onClick={() => request<Plan>("/learning/plan/refresh", "POST").then(setPlan, fail)}
          >
            Rebuild plan
          </button>
          {plan.items.map((item) => (
            <div key={item.exercise.id}>
              <p className="text-sm">{item.reason}</p>
              <ExerciseCard exercise={{ ...item.exercise, done_today: item.done }} onDone={loadPlan} />
            </div>
          ))}
        </section>
      )}
    </>
  );
}
