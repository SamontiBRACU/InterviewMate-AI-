import { Moon, Sun } from "lucide-react";
import { lazy, Suspense, useEffect, useState, type ReactNode } from "react";
import { Link, Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import { EmailRequest, Login, Register, ResetPassword, VerifyEmail } from "./pages/AuthPages";
import FeedbackPage from "./pages/Feedback";
import Interviews from "./pages/Interviews";
import Landing from "./pages/Landing";
import Practice from "./pages/Practice";
import Profile from "./pages/Profile";
import Report from "./pages/Report";
import Session from "./pages/Session";
import { card } from "./ui";

// Loaded on demand: the chart library is large.
const Dashboard = lazy(() => import("./pages/Dashboard"));
const Admin = lazy(() => import("./pages/Admin"));

function prefersDark(): boolean {
  try {
    const saved = localStorage.getItem("theme");
    if (saved) return saved === "dark";
  } catch {
    /* storage can be blocked */
  }
  return window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false;
}

function Private({ children, admin = false }: { children: ReactNode; admin?: boolean }) {
  const { user, loading } = useAuth();
  if (loading) return <p>Loading…</p>;
  if (!user) return <Navigate to="/login" replace />;
  // Convenience only: the server checks the role on every admin request.
  return admin && user.role !== "admin" ? <Navigate to="/dashboard" replace /> : children;
}

export default function App() {
  const { user, signOut } = useAuth();
  const [dark, setDark] = useState(prefersDark);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  function toggleTheme() {
    setDark(!dark);
    try {
      localStorage.setItem("theme", dark ? "light" : "dark");
    } catch {
      /* the choice just will not be remembered */
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 p-6 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <div className="mx-auto max-w-xl space-y-6">
        <header className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl font-semibold">
            <Link to="/">InterviewMate AI</Link>
          </h1>
          <nav className="flex items-center gap-4">
            {user ? (
              <>
                <Link to="/dashboard">Dashboard</Link>
                <Link to="/interviews">Interviews</Link>
                <Link to="/practice">Practice</Link>
                <Link to="/feedback">Feedback</Link>
                {user.role === "admin" && <Link to="/admin">Admin</Link>}
                <Link to="/profile">Profile</Link>
                <button onClick={() => signOut().catch(() => alert("Could not log out. Try again."))}>Log out</button>
              </>
            ) : (
              <Link to="/login">Log in</Link>
            )}
            <button onClick={toggleTheme} aria-label="Switch theme" className="rounded-lg border p-2">
              {dark ? <Sun size={18} /> : <Moon size={18} />}
            </button>
          </nav>
        </header>
        <main className="space-y-6">
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/register" element={<Register />} />
            <Route path="/login" element={<Login />} />
            <Route path="/verify-email" element={<VerifyEmail />} />
            <Route path="/resend-verification" element={<EmailRequest key="v" title="Resend verification" path="/auth/resend-verification" />} />
            <Route path="/forgot-password" element={<EmailRequest key="f" title="Forgot password" path="/auth/forgot-password" />} />
            <Route path="/reset-password" element={<ResetPassword />} />
            <Route path="/dashboard" element={<Private><Suspense fallback={<p>Loading…</p>}><Dashboard /></Suspense></Private>} />
            <Route path="/profile" element={<Private><Profile /></Private>} />
            <Route path="/interviews" element={<Private><Interviews /></Private>} />
            <Route path="/sessions/:id" element={<Private><Session /></Private>} />
            <Route path="/sessions/:id/report" element={<Private><Report /></Private>} />
            <Route path="/practice" element={<Private><Practice /></Private>} />
            <Route path="/feedback" element={<Private><FeedbackPage /></Private>} />
            <Route path="/admin" element={<Private admin><Suspense fallback={<p>Loading…</p>}><Admin /></Suspense></Private>} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    </div>
  );
}
