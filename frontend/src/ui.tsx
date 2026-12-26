import { useState, type FormEvent, type InputHTMLAttributes, type ReactNode } from "react";
import { ApiError } from "./api";

export const card = "space-y-4 rounded-xl border border-slate-200 p-6 dark:border-slate-800";
const control = "mt-1 block w-full rounded-lg border border-slate-300 bg-white p-2 dark:border-slate-700 dark:bg-slate-900";

export function Field({ label, ...props }: { label: string } & InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className="block text-sm font-medium">
      {label}
      <input className={control} required {...props} />
    </label>
  );
}

export function Select({ label, name, value, options }: { label: string; name: string; value: string; options: [string, string][] }) {
  return (
    <label className="block text-sm font-medium">
      {label}
      <select className={control} name={name} defaultValue={value}>
        {options.map(([v, text]) => (
          <option key={v} value={v}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}

/** Handles the busy state, success message and errors for every form. */
export function Form(props: {
  title: string;
  submit: string;
  onSubmit: (values: Record<string, string>) => Promise<string | void>;
  children?: ReactNode;
}) {
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ error: boolean; text: string } | null>(null);

  async function handle(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>;
    setBusy(true);
    setNote(null);
    try {
      const message = await props.onSubmit(values);
      if (message) setNote({ error: false, text: message });
    } catch (error) {
      const text =
        error instanceof ApiError
          ? [error.message, ...Object.entries(error.fields).map(([k, v]) => `${k}: ${v}`)].join(" ")
          : "Network error. Check your connection and try again.";
      setNote({ error: true, text });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={handle} className={card} aria-label={props.title}>
      <h2 className="text-lg font-semibold">{props.title}</h2>
      {props.children}
      <button disabled={busy} className="rounded-lg bg-indigo-600 px-4 py-2 font-medium text-white disabled:opacity-50">
        {busy ? "Please wait…" : props.submit}
      </button>
      {note && (
        <p role={note.error ? "alert" : "status"} className={note.error ? "text-red-600" : "text-green-600"}>
          {note.text}
        </p>
      )}
    </form>
  );
}
