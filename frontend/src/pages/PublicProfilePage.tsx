import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";

export function PublicProfilePage() {
  const { slug } = useParams();

  const { data, isLoading, error } = useQuery({
    queryKey: ["public-profile", slug],
    queryFn: () => atlasApi.getPublicProfile(slug ?? ""),
    enabled: Boolean(slug),
    retry: false,
  });

  if (isLoading) {
    return <div className="page-loading">Loading engineering card...</div>;
  }

  if (error || !data) {
    return (
      <div className="auth-page">
        <div className="card auth-card stack">
          <h1>Profile Not Found</h1>
          <p className="muted">
            {error instanceof ApiError
              ? error.detail
              : "This public Proof-of-Work card is unavailable or private."}
          </p>
          <Link to="/login" className="btn btn-primary">
            Explore VedhaPath
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="main-content stack" style={{ maxWidth: "820px", margin: "2rem auto" }}>
      <div className="card stack">
        <div className="item-header">
          <div>
            <h1>{data.full_name}</h1>
            {data.headline && <p style={{ margin: "0.25rem 0" }}>{data.headline}</p>}
            <div className="muted">
              {[
                data.education,
                data.graduation_year ? `Class of ${data.graduation_year}` : "",
                data.location,
              ]
                .filter(Boolean)
                .join(" · ")}
            </div>
          </div>
          <span className="badge badge-success">Verified on VedhaPath</span>
        </div>

        {(data.github_username || data.portfolio_url) && (
          <div className="item-actions">
            {data.github_username && (
              <a
                href={`https://github.com/${data.github_username}`}
                target="_blank"
                rel="noreferrer"
                className="btn btn-secondary"
              >
                GitHub (@{data.github_username})
              </a>
            )}
            {data.portfolio_url && (
              <a
                href={data.portfolio_url}
                target="_blank"
                rel="noreferrer"
                className="btn btn-secondary"
              >
                Portfolio / Showcase
              </a>
            )}
          </div>
        )}
      </div>

      {data.verified_skills.length > 0 && (
        <div className="card stack">
          <h3>Verified Skills (GitHub Proof-of-Work)</h3>
          <div className="badges">
            {data.verified_skills.map((skill) => (
              <span key={skill} className="badge badge-success">
                {skill}
              </span>
            ))}
          </div>
        </div>
      )}

      {data.proof_of_work_summary &&
        data.proof_of_work_summary.top_repos.length > 0 && (
          <div className="card stack">
            <h3>
              Featured Engineering Projects ({data.proof_of_work_summary.repo_count}{" "}
              public repos)
            </h3>
            <div className="stack">
              {data.proof_of_work_summary.top_repos.map((repo) => (
                <div key={repo.url} className="card">
                  <div className="item-header">
                    <a
                      href={repo.url}
                      target="_blank"
                      rel="noreferrer"
                      className="item-title"
                    >
                      {repo.name}
                    </a>
                    <div className="badges">
                      {repo.language && <span className="badge">{repo.language}</span>}
                      {repo.stars > 0 && <span className="badge">★ {repo.stars}</span>}
                    </div>
                  </div>
                  {repo.description && (
                    <p className="muted" style={{ marginTop: "0.35rem" }}>
                      {repo.description}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

      {(data.target_roles.length > 0 || data.skills.length > 0) && (
        <div className="card stack">
          {data.target_roles.length > 0 && (
            <div>
              <h4>Target Roles</h4>
              <div className="badges">
                {data.target_roles.map((r) => (
                  <span key={r} className="badge">
                    {r}
                  </span>
                ))}
              </div>
            </div>
          )}
          {data.skills.length > 0 && (
            <div>
              <h4>Skills &amp; Tools</h4>
              <div className="badges">
                {data.skills.map((s) => (
                  <span key={s} className="badge">
                    {s}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      <div className="muted" style={{ textAlign: "center", fontSize: "0.9rem" }}>
        Powered by <Link to="/register">VedhaPath</Link> — AI Career Intelligence for
        Engineering Students
      </div>
    </div>
  );
}
