import { useEffect, useState } from "react";
import { request } from "../api";
import { card, Field, Form } from "../ui";

type Item = { id: string; subject: string; message: string; status: string; created_at: string };

export default function FeedbackPage() {
  const [items, setItems] = useState<Item[]>([]);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    request<Item[]>("/feedback").then(setItems, () => setFailed(true));
  }, []);

  return (
    <>
      <Form
        title="Report a problem or send feedback"
        submit="Send"
        onSubmit={async (v) => {
          const item = await request<Item>("/feedback", "POST", v);
          setItems((old) => [item, ...old]);
          return "Sent. Thank you.";
        }}
      >
        <Field label="Subject" name="subject" minLength={3} maxLength={150} />
        <label className="block text-sm font-medium">
          Message
          <textarea
            name="message"
            required
            minLength={10}
            maxLength={3000}
            rows={5}
            className="mt-1 block w-full rounded-lg border border-slate-300 bg-white p-2 dark:border-slate-700 dark:bg-slate-900"
          />
        </label>
      </Form>
      <section className={card} aria-label="Your messages">
        <h2 className="font-semibold">Your messages</h2>
        {failed && <p role="alert">Could not load your messages.</p>}
        <ul>
          {items.map((i) => (
            <li key={i.id}>
              {i.subject} · {i.status.replace("_", " ")}
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
