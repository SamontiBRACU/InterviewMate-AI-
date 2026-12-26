import { useCallback, useEffect, useState } from "react";
import { Bar, BarChart, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ApiError, request } from "../api";
import { useAuth } from "../auth";
import { card, Form, Field, Select } from "../ui";

type UserRow = {
  id: string;
  email: string;
  full_name: string;
  role: "learner" | "admin";
  is_active: boolean;
  verified: boolean;
  daily_ai_limit: number;
  ai_requests_24h: number;
};
type QuestionRow = { id: string; text: string; category: string; difficulty: string; language: string; is_active: boolean };
type AIRow = { created_at: string; email: string | null; operation: string; provider: string; latency_ms: number; succeeded: boolean; error_code: string | null };
type Usage = {
  users: number;
  verified_users: number;
  active_users_7d: number;
  interviews_completed: number;
  exercise_attempts: number;
  open_feedback: number;
  days: { date: string; succeeded: number; failed: number }[];
  operations: { operation: string; provider: string; requests: number; failures: number; average_latency_ms: number; input_units: number; output_units: number }[];
};
type FeedbackRow = { id: string; email: string; subject: string; message: string; status: string; admin_note: string | null };

const PAGE = 25;
const button = "rounded-lg border px-3 py-1 disabled:opacity-50";
const control = "rounded-lg border bg-transparent p-2";
const categories = ["hr", "technical", "behavioral", "communication", "academic", "admission"];
const message = (e: unknown) => (e instanceof ApiError ? e.message : "Network error. Try again.");

/** A paged list that reloads when the filters or `version` change. */
function useList<T>(path: string, query: Record<string, string>) {
  const [page, setPage] = useState(0);
  const [items, setItems] = useState<T[]>([]);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);
  const filters = new URLSearchParams(Object.entries(query).filter(([, v]) => v)).toString();

  useEffect(() => setPage(0), [filters]);
  useEffect(() => {
    let current = true;
    request<T[]>(`${path}?${filters}&limit=${PAGE}&offset=${page * PAGE}`).then(
      (data) => current && (setItems(data), setError("")),
      (e) => current && setError(message(e)),
    );
    return () => {
      current = false;
    };
  }, [path, filters, page, version]);

  const change = useCallback(async (url: string, body: unknown, method = "PATCH") => {
    try {
      await request(url, method, body);
      setVersion((v) => v + 1);
    } catch (e) {
      setError(message(e));
    }
  }, []);

  const pager = (
    <div className="flex items-center gap-3">
      <button className={button} disabled={page === 0} onClick={() => setPage(page - 1)}>
        Previous
      </button>
      <span>Page {page + 1}</span>
      <button className={button} disabled={items.length < PAGE} onClick={() => setPage(page + 1)}>
        Next
      </button>
    </div>
  );
  return { items, error, change, pager, reload: () => setVersion((v) => v + 1) };
}

function Users() {
  const { user } = useAuth();
  const [search, setSearch] = useState("");
  const list = useList<UserRow>("/admin/users", { search });
  return (
    <section className={card} aria-label="Users">
      <input className={control} placeholder="Search email or name" aria-label="Search users" value={search} onChange={(e) => setSearch(e.target.value)} />
      {list.error && <p role="alert">{list.error}</p>}
      <ul className="space-y-3">
        {list.items.map((u) => (
          <li key={u.id} aria-label={u.email} className="border-b pb-3">
            <p className="font-medium">
              {u.full_name} · {u.email}
            </p>
            <p className="text-sm">
              {u.role} · {u.is_active ? "active" : "deactivated"} · {u.verified ? "verified" : "unverified"} · {u.ai_requests_24h} AI requests in 24 h
            </p>
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <label>
                Daily limit{" "}
                <input
                  key={u.daily_ai_limit}
                  type="number"
                  min={0}
                  max={1000}
                  defaultValue={u.daily_ai_limit}
                  className="w-24 rounded-lg border bg-transparent p-1"
                  onBlur={(e) => {
                    const value = Number(e.target.value);
                    if (e.target.value && value !== u.daily_ai_limit) list.change(`/admin/users/${u.id}`, { daily_ai_limit: value });
                  }}
                />
              </label>
              {u.id !== user?.id && (
                <>
                  <button className={button} onClick={() => confirm(`${u.is_active ? "Deactivate" : "Activate"} ${u.email}?`) && list.change(`/admin/users/${u.id}`, { is_active: !u.is_active })}>
                    {u.is_active ? "Deactivate" : "Activate"}
                  </button>
                  <button className={button} onClick={() => confirm(`Change the role of ${u.email}?`) && list.change(`/admin/users/${u.id}`, { role: u.role === "admin" ? "learner" : "admin" })}>
                    {u.role === "admin" ? "Remove admin" : "Make admin"}
                  </button>
                </>
              )}
            </div>
          </li>
        ))}
      </ul>
      {list.pager}
    </section>
  );
}

function Questions() {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const list = useList<QuestionRow>("/admin/questions", { search, category });
  return (
    <>
      <Form
        title="Add a question"
        submit="Add question"
        onSubmit={async (v) => {
          await request("/admin/questions", "POST", v);
          list.reload();
          return "Question added.";
        }}
      >
        <Field label="Question" name="text" minLength={10} maxLength={400} />
        <Select label="Category" name="category" value="hr" options={categories.map((c) => [c, c])} />
        <Select label="Difficulty" name="difficulty" value="beginner" options={[["beginner", "beginner"], ["intermediate", "intermediate"], ["advanced", "advanced"]]} />
        <Select label="Language" name="language" value="en" options={[["en", "English"], ["bn", "বাংলা"]]} />
        <Select label="Job type" name="job_role" value="" options={[["", "Any job"], ["software", "Software"], ["teaching", "Teaching"], ["research", "Research"]]} />
      </Form>
      <section className={card} aria-label="Questions">
        <div className="flex flex-wrap gap-2">
          <input className={control} placeholder="Search questions" aria-label="Search questions" value={search} onChange={(e) => setSearch(e.target.value)} />
          <select className={control} aria-label="Filter category" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </div>
        {list.error && <p role="alert">{list.error}</p>}
        <ul className="space-y-2">
          {list.items.map((q) => (
            <li key={q.id} aria-label={q.text} className="border-b pb-2">
              <p lang={q.language}>{q.text}</p>
              <p className="text-sm">
                {q.category} · {q.difficulty} · {q.language} · {q.is_active ? "in use" : "retired"}
              </p>
              <button
                className={button}
                onClick={() => {
                  const text = prompt("Edit the question", q.text);
                  if (text && text !== q.text) list.change(`/admin/questions/${q.id}`, { text });
                }}
              >
                Edit
              </button>{" "}
              <button className={button} onClick={() => list.change(`/admin/questions/${q.id}`, { is_active: !q.is_active })}>
                {q.is_active ? "Retire" : "Restore"}
              </button>
            </li>
          ))}
        </ul>
        {list.pager}
      </section>
    </>
  );
}

function Overview() {
  const [usage, setUsage] = useState<Usage | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    request<Usage>("/admin/usage").then(setUsage, (e) => setError(message(e)));
  }, []);
  if (!usage) return <p role={error ? "alert" : "status"}>{error || "Loading…"}</p>;
  const totals = [
    ["Users", usage.users],
    ["Verified", usage.verified_users],
    ["Active in 7 days", usage.active_users_7d],
    ["Interviews completed", usage.interviews_completed],
    ["Exercise attempts", usage.exercise_attempts],
    ["Open feedback", usage.open_feedback],
  ];
  return (
    <section className={card} aria-label="Overview">
      <dl className="grid grid-cols-3 gap-3">
        {totals.map(([label, value]) => (
          <div key={label}>
            <dt className="text-sm">{label}</dt>
            <dd className="text-2xl font-semibold">{value}</dd>
          </div>
        ))}
      </dl>
      <h3 className="font-semibold">AI requests, last 14 days (UTC)</h3>
      <div className="h-56">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={usage.days}>
            <XAxis dataKey="date" tickFormatter={(d: string) => d.slice(5)} />
            <YAxis allowDecimals={false} width={32} />
            <Tooltip />
            <Legend />
            <Bar dataKey="succeeded" stackId="a" fill="#059669" />
            <Bar dataKey="failed" stackId="a" fill="#dc2626" />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <h3 className="font-semibold">By operation, last 30 days</h3>
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr>
              <th>Operation</th>
              <th>Requests</th>
              <th>Failed</th>
              <th>Avg ms</th>
              <th>Units in / out</th>
            </tr>
          </thead>
          <tbody>
            {usage.operations.map((o) => (
              <tr key={o.operation + o.provider}>
                <td>
                  {o.operation} ({o.provider})
                </td>
                <td>{o.requests}</td>
                <td>{o.failures}</td>
                <td>{o.average_latency_ms}</td>
                <td>
                  {o.input_units} / {o.output_units}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-sm">Units are tokens for text and seconds of audio for transcription.</p>
    </section>
  );
}

function Requests() {
  const [failed, setFailed] = useState(false);
  const list = useList<AIRow>("/admin/ai-requests", { failed_only: failed ? "true" : "" });
  return (
    <section className={card} aria-label="AI requests">
      <label>
        <input type="checkbox" checked={failed} onChange={(e) => setFailed(e.target.checked)} /> Failures only
      </label>
      {list.error && <p role="alert">{list.error}</p>}
      <ul className="space-y-1 text-sm">
        {list.items.map((r, i) => (
          <li key={i}>
            {new Date(r.created_at).toLocaleString()} · {r.operation} · {r.provider} · {r.latency_ms} ms ·{" "}
            {r.succeeded ? "ok" : r.error_code} · {r.email ?? "deleted user"}
          </li>
        ))}
      </ul>
      {list.pager}
    </section>
  );
}

function Issues() {
  const [status, setStatus] = useState("");
  const list = useList<FeedbackRow>("/admin/feedback", { status });
  return (
    <section className={card} aria-label="Feedback">
      <select className={control} aria-label="Filter status" value={status} onChange={(e) => setStatus(e.target.value)}>
        <option value="">All</option>
        <option value="open">Open</option>
        <option value="in_progress">In progress</option>
        <option value="done">Done</option>
      </select>
      {list.error && <p role="alert">{list.error}</p>}
      {list.items.map((f) => (
        <article key={f.id} aria-label={f.subject} className="space-y-1 border-b pb-3">
          <h3 className="font-semibold">{f.subject}</h3>
          <p className="text-sm">{f.email}</p>
          <p className="whitespace-pre-wrap">{f.message}</p>
          <label className="block text-sm">
            Status{" "}
            <select className={control} value={f.status} onChange={(e) => list.change(`/admin/feedback/${f.id}`, { status: e.target.value })}>
              <option value="open">Open</option>
              <option value="in_progress">In progress</option>
              <option value="done">Done</option>
            </select>
          </label>
          <textarea
            className={`${control} w-full`}
            aria-label={`Internal note for ${f.subject}`}
            defaultValue={f.admin_note ?? ""}
            maxLength={2000}
            onBlur={(e) => e.target.value !== (f.admin_note ?? "") && list.change(`/admin/feedback/${f.id}`, { admin_note: e.target.value || null })}
          />
        </article>
      ))}
      {list.pager}
    </section>
  );
}

const TABS = { Overview, Users, Questions, "AI requests": Requests, Feedback: Issues };

export default function Admin() {
  const [tab, setTab] = useState<keyof typeof TABS>("Overview");
  const Panel = TABS[tab];
  return (
    <>
      <h2 className="text-lg font-semibold">Administration</h2>
      <div className="flex flex-wrap gap-2" role="group" aria-label="Sections">
        {(Object.keys(TABS) as (keyof typeof TABS)[]).map((name) => (
          <button key={name} aria-pressed={tab === name} className={`${button} ${tab === name ? "bg-indigo-600 text-white" : ""}`} onClick={() => setTab(name)}>
            {name}
          </button>
        ))}
      </div>
      <Panel />
    </>
  );
}
