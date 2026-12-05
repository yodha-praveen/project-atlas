import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setMessage(null);
    setSubmitting(true);
    try {
      const res = await atlasApi.forgotPassword(email.trim());
      setMessage(res.detail);
    } catch (err) {
      setError(
        err instanceof ApiError ? err.detail : "Could not send reset link",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-page">
      <div className="card auth-card">
        <h1>Forgot password</h1>
        <p className="muted">
          Enter your account email and we will send a password reset link.
        </p>
        {error && <div className="alert-error">{error}</div>}
        {message && <div className="alert-success">{message}</div>}
        <form onSubmit={handleSubmit} className="stack">
          <label className="field">
            <span>Email</span>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
            />
          </label>
          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? "Sending..." : "Send reset link"}
          </button>
        </form>
        <p className="auth-footer">
          Remembered your password? <Link to="/login">Back to sign in</Link>
        </p>
      </div>
    </div>
  );
}
