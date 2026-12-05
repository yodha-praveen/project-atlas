import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    if (!token) {
      setError("Missing password reset token in URL.");
      return;
    }
    if (password !== confirm) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await atlasApi.resetPassword(token, password);
      setMessage(res.detail);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "Could not reset password",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-page">
      <div className="card auth-card">
        <h1>Reset password</h1>
        <p className="muted">Choose a new password (minimum 8 characters).</p>
        {error && <div className="alert-error">{error}</div>}
        {message && (
          <div className="alert-success">
            {message} <Link to="/login">Sign in</Link>
          </div>
        )}
        <form onSubmit={handleSubmit} className="stack">
          <label className="field">
            <span>New password</span>
            <input
              type="password"
              required
              minLength={8}
              maxLength={128}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
            />
          </label>
          <label className="field">
            <span>Confirm new password</span>
            <input
              type="password"
              required
              minLength={8}
              maxLength={128}
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              placeholder="••••••••"
            />
          </label>
          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? "Updating..." : "Reset password"}
          </button>
        </form>
        <p className="auth-footer">
          <Link to="/login">Back to sign in</Link>
        </p>
      </div>
    </div>
  );
}
