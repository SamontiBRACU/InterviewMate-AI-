import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { request } from "../api";
import { card, Field, Form, Select } from "../ui";

type Interview = {
  id: string;
  job_position: string;
  category: string;
  latest_session_id: string | null;
  latest_status: string | null;
};

const categories: [string, string][] = [
  ["hr", "HR"], ["technical", "Technical"], ["behavioral", "Behavioural"],
  ["communication", "Communication"], ["academic", "Academic"], ["admission", "University admission"],
];

export default function Interviews() {
  const navigate = useNavigate();
  const [items, setItems] = useState<Interview[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    request<Interview[]>("/interviews").then(setItems, () => setFailed(true));
  }, []);

  async function start(id: string) {
    const session = await request<{ id: string }>(`/interviews/${id}/sessions`, "POST");
    navigate(`/sessions/${session.id}`);
  }

  return (
    <>
      <Form
        title="New interview"
        submit="Start interview"
        onSubmit={async (v) => {
          const created = await request<Interview>("/interviews", "POST", { ...v, duration_minutes: Number(v.duration_minutes) });
          setItems((old) => [created, ...(old ?? [])]); // still listed if starting fails
          await start(created.id);
        }}
      >
        <Field label="Job position" name="job_position" minLength={2} maxLength={120} />
        <Field label="Industry" name="industry" minLength={2} maxLength={120} />
        <Select label="Experience" name="experience_level" value="entry" options={[["student", "Student"], ["entry", "Entry level"], ["mid", "Mid level"], ["senior", "Senior"]]} />
        <Select label="Difficulty" name="difficulty" value="beginner" options={[["beginner", "Beginner"], ["intermediate", "Intermediate"], ["advanced", "Advanced"]]} />
        <Select label="Length" name="duration_minutes" value="15" options={[["9", "Short (3 questions)"], ["15", "Medium (5 questions)"], ["30", "Long (10 questions)"]]} />
        <Select label="Interview language" name="language" value="en" options={[["en", "English"], ["bn", "বাংলা"]]} />
        <Select label="Category" name="category" value="hr" options={categories} />
      </Form>
      <section className={card}>
        <h2 className="text-lg font-semibold">Your interviews</h2>
        {failed && <p role="alert">Could not load your interviews. Reload to try again.</p>}
        {items?.length === 0 && <p>None yet.</p>}
        <ul className="space-y-2">
          {items?.map((item) => (
            <li key={item.id} className="flex flex-wrap justify-between gap-2">
              <span>
                {item.job_position} · {categories.find(([v]) => v === item.category)?.[1]}
              </span>
              {item.latest_session_id ? (
                <Link className="underline" to={`/sessions/${item.latest_session_id}`}>
                  {["in_progress", "paused"].includes(item.latest_status ?? "") ? "Continue" : "Review"}
                </Link>
              ) : (
                <button className="underline" onClick={() => start(item.id).catch(() => setFailed(true))}>
                  Start
                </button>
              )}
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
