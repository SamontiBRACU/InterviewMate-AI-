import { Link, Navigate, useLocation } from "react-router-dom";
import { request } from "../api";
import { useAuth } from "../auth";
import { Field, Form } from "../ui";

type Reply = { message: string };
const email = <Field label="Email" name="email" type="email" autoComplete="email" />;
const newPassword = (
  <Field label="Password (at least 10 characters)" name="password" type="password" minLength={10} autoComplete="new-password" />
);

function useLinkToken(): string {
  return new URLSearchParams(useLocation().hash.slice(1)).get("token") ?? "";
}

export function Register() {
  return (
    <>
      <Form title="Create account" submit="Register" onSubmit={async (v) => (await request<Reply>("/auth/register", "POST", v)).message}>
        <Field label="Full name" name="full_name" autoComplete="name" />
        {email}
        {newPassword}
      </Form>
      <p>
        <Link className="underline" to="/login">
          Already registered? Log in
        </Link>
      </p>
    </>
  );
}

export function Login() {
  const { user, signIn } = useAuth();
  if (user) return <Navigate to="/dashboard" replace />;
  return (
    <>
      <Form title="Log in" submit="Log in" onSubmit={(v) => signIn(v.email, v.password)}>
        {email}
        <Field label="Password" name="password" type="password" autoComplete="current-password" />
      </Form>
      <p className="flex flex-wrap gap-4">
        <Link className="underline" to="/register">
          Create account
        </Link>
        <Link className="underline" to="/forgot-password">
          Forgot password
        </Link>
        <Link className="underline" to="/resend-verification">
          Resend verification
        </Link>
      </p>
    </>
  );
}

/** Needs a click, so that email scanners opening the link do not use it up. */
export function VerifyEmail() {
  const token = useLinkToken();
  return (
    <>
      <Form title="Verify your email" submit="Verify" onSubmit={async () => (await request<Reply>("/auth/verify-email", "POST", { token })).message} />
      <Link className="underline" to="/login">
        Go to log in
      </Link>
    </>
  );
}

export function EmailRequest({ title, path }: { title: string; path: string }) {
  return (
    <Form title={title} submit="Send email" onSubmit={async (v) => (await request<Reply>(path, "POST", v)).message}>
      {email}
    </Form>
  );
}

export function ResetPassword() {
  const token = useLinkToken();
  const { forget } = useAuth();
  return (
    <>
      <Form
        title="Choose a new password"
        submit="Change password"
        onSubmit={async (v) => {
          const reply = await request<Reply>("/auth/reset-password", "POST", { token, password: v.password });
          forget();
          return reply.message;
        }}
      >
        {newPassword}
      </Form>
      <Link className="underline" to="/login">
        Go to log in
      </Link>
    </>
  );
}
