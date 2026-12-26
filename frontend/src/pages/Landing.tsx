import { MotionConfig, motion } from "framer-motion";
import { useState } from "react";
import { Link } from "react-router-dom";
import { card } from "../ui";

const FILLERS = /\b(um+|uh+|uhm+|erm+|er|hmm+|you know|i mean|sort of|kind of)\b/gi;
const SAMPLE =
  "Umm, I am a computer science student and, you know, I like to build web apps. Last year my team made a booking system, and I mean, I wrote the backend.";

/** A small version of the measured metrics, run entirely in the browser. */
export function quickCheck(text: string) {
  const words = text.split(/\s+/).filter((w) => /[\p{L}\p{N}]/u.test(w)).length;
  const fillers = text.match(FILLERS)?.length ?? 0;
  return { words, fillers, per100: words ? Math.round((1000 * fillers) / words) / 10 : 0, seconds: Math.round((words / 130) * 60) };
}

const FEATURES = [
  ["Mock interviews", "Choose the job and difficulty, then answer by voice or text in English or Bengali."],
  ["Evidence-based feedback", "Ratings quote your own words, with grammar corrections and an improved answer."],
  ["Practice and progress", "Daily speaking exercises, a weekly plan and trends across comparable interviews."],
];

export default function Landing() {
  const [text, setText] = useState(SAMPLE);
  const result = quickCheck(text);
  return (
    <MotionConfig reducedMotion="user">
      <motion.section
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        className="space-y-4 rounded-2xl bg-gradient-to-br from-indigo-600 to-violet-600 p-8 text-white"
      >
        <h2 className="text-3xl font-bold">Practise interviews. See what to fix.</h2>
        <p>Answer realistic questions, get specific feedback and improve your spoken English.</p>
        <Link className="inline-block rounded-lg bg-white px-4 py-2 font-medium text-indigo-700" to="/register">
          Start practising
        </Link>
      </motion.section>
      <div className="grid gap-3 sm:grid-cols-3">
        {FEATURES.map(([title, body], i) => (
          <motion.section
            key={title}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 * (i + 1) }}
            className={card}
          >
            <h3 className="font-semibold">{title}</h3>
            <p className="text-sm">{body}</p>
          </motion.section>
        ))}
      </div>
      <section className={card} aria-label="Try it">
        <h3 className="font-semibold">Try it: check an answer to “Tell me about yourself”</h3>
        <label className="block text-sm">
          Edit the sample answer
          <textarea className="mt-1 w-full rounded-lg border bg-transparent p-2" rows={4} maxLength={2000} value={text} onChange={(e) => setText(e.target.value)} />
        </label>
        <p role="status">
          {result.words} words · {result.fillers} fillers ({result.per100} per 100 words) · about {result.seconds} seconds spoken
        </p>
        <p className="text-sm">This quick count runs in your browser and sends nothing. Ratings and corrections need an account.</p>
      </section>
    </MotionConfig>
  );
}
