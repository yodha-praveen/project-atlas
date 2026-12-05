import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";

export function VerifyEmailPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const [status, setStatus] = useState<"loading" | "success" | "error">(
    token ? "loading" : "error",
  );
  const [message, setMessage] = useState<string>(
    token ? "Verifying your email..." : "Missing verification token in URL.",
  );

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    atlasApi
      .verifyEmail(token)
      .then((res) => {
        if (!cancelled) {
          setStatus("success");
          setMessage(res.detail);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setStatus("error");
          setMessage(
            err instanceof ApiError ? err.detail : "Email verification failed",
          );
        }
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  return (
    <div className="auth-page">
      <div className="card auth-card stack">
        <h1>Email Verification</h1>
        {status === "loading" && <div className="alert-info">{message}</div>}
        {status === "success" && <div className="alert-success">{message}</div>}
        {status === "error" && <div className="alert-error">{message}</div>}
        <p className="auth-footer">
          <Link to="/recommendations" className="btn btn-primary">
            Continue to App
          </Link>
        </p>
      </div>
    </div>
  );
}
