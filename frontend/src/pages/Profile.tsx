import { request, type Me } from "../api";
import { useAuth } from "../auth";
import { Field, Form, Select } from "../ui";

export default function Profile() {
  const { user, setUser, forget } = useAuth();
  if (!user) return null;

  return (
    <>
      <Form
        title="Profile"
        submit="Save"
        onSubmit={async (v) => {
          const body = { ...v, target_role: v.target_role || null, audio_retention_days: Number(v.audio_retention_days) };
          setUser(await request<Me>("/me", "PATCH", body));
          return "Profile saved.";
        }}
      >
        <p className="text-sm">{user.email}</p>
        <Field label="Full name" name="full_name" defaultValue={user.full_name} />
        <Field label="Target job (optional)" name="target_role" defaultValue={user.target_role ?? ""} required={false} />
        <Select label="English level" name="level" value={user.level} options={[["beginner", "Beginner"], ["intermediate", "Intermediate"], ["advanced", "Advanced"]]} />
        <Select label="Explanation language" name="explanation_language" value={user.explanation_language} options={[["en", "English"], ["bn", "বাংলা"]]} />
        <Field label="Keep recordings for (days, 1 to 30)" name="audio_retention_days" type="number" min={1} max={30} defaultValue={user.audio_retention_days} />
      </Form>
      {user.recording_consent && (
        <Form
          title="Recording permission"
          submit="Withdraw permission"
          onSubmit={async () => setUser(await request<Me>("/me/recording-consent", "DELETE"))}
        >
          <p className="text-sm">You have allowed recording. Withdrawing stops new uploads.</p>
        </Form>
      )}
      {user.ai_consent && (
        <Form
          title="AI feedback permission"
          submit="Stop sending answers"
          onSubmit={async () => setUser(await request<Me>("/me/ai-consent", "DELETE"))}
        >
          <p className="text-sm">Your answers are sent to Google Gemini for feedback.</p>
        </Form>
      )}
      <Form
        title="Change password"
        submit="Change password"
        onSubmit={async (v) => {
          await request("/me/password", "POST", v);
          forget(); // every session has ended, so log in again
        }}
      >
        <Field label="Current password" name="current_password" type="password" autoComplete="current-password" />
        <Field label="New password" name="new_password" type="password" minLength={10} autoComplete="new-password" />
      </Form>
      <Form
        title="Delete account"
        submit="Delete my account and data"
        onSubmit={async (v) => {
          await request("/me", "DELETE", { password: v.password });
          forget();
        }}
      >
        <p className="text-sm">This is permanent.</p>
        <Field label="Password" name="password" type="password" autoComplete="current-password" />
        <label className="flex gap-2 text-sm">
          <input type="checkbox" required /> I understand my data cannot be recovered.
        </label>
      </Form>
    </>
  );
}
