import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import type { EngineeringFrontierTrack } from "../api/types";

const SECTOR_ACCENTS: Record<string, string> = {
  "SDE & Software": "#60a5fa",
  "AI & LLMs": "#a855f7",
  "EV & Robotics": "#10b981",
  "Space & DeepTech": "#38bdf8",
  Fintech: "#fb7185",
  "SaaS & DevTools": "#f59e0b",
  "Consumer & Logistics": "#f472b6",
};

export function EngineeringFrontierExplorer() {
  const [selectedSector, setSelectedSector] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["engineering-frontiers"],
    queryFn: () => atlasApi.getEngineeringFrontiers(),
  });

  if (isLoading) {
    return (
      <div className="card">
        <div className="muted">Mapping engineering frontiers...</div>
      </div>
    );
  }

  if (!data || data.tracks.length === 0) {
    return null;
  }

  const activeTrack: EngineeringFrontierTrack =
    data.tracks.find((t) => t.sector === selectedSector) ?? data.tracks[0];

  return (
    <div className="card stack">
      <div className="item-header">
        <div>
          <h2 style={{ margin: 0 }}>Engineering Frontier Explorer</h2>
          <p className="muted" style={{ margin: "0.25rem 0 0" }}>
            Explore {data.total_startups} startups and {data.total_open_roles} live roles
            grouped by high-growth engineering frontiers.
          </p>
        </div>
        <span className="badge badge-accent">
          {data.tracks.length} Frontiers
        </span>
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
          gap: "0.75rem",
        }}
      >
        {data.tracks.map((track) => {
          const isSelected = track.sector === activeTrack.sector;
          const accent = SECTOR_ACCENTS[track.sector] ?? "#38bdf8";
          return (
            <button
              key={track.sector}
              type="button"
              onClick={() => setSelectedSector(track.sector)}
              style={{
                textAlign: "left",
                padding: "0.9rem 1rem",
                borderRadius: "12px",
                cursor: "pointer",
                background: isSelected
                  ? "rgba(56, 189, 248, 0.12)"
                  : "rgba(15, 23, 42, 0.55)",
                border: isSelected
                  ? `1px solid ${accent}`
                  : "1px solid rgba(148, 163, 184, 0.18)",
                color: "inherit",
                transition: "transform 0.15s ease, border-color 0.15s ease",
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  gap: "0.5rem",
                  marginBottom: "0.35rem",
                }}
              >
                <strong style={{ color: accent }}>{track.sector}</strong>
                {track.your_fit_percent > 0 && (
                  <span className="badge badge-success">
                    {track.your_fit_percent}% fit
                  </span>
                )}
              </div>
              <div
                className="muted"
                style={{ fontSize: "0.82rem", lineHeight: 1.35, marginBottom: "0.6rem" }}
              >
                {track.tagline}
              </div>
              <div
                style={{
                  display: "flex",
                  flexWrap: "wrap",
                  gap: "0.4rem",
                  fontSize: "0.78rem",
                }}
              >
                <span className="badge">{track.startup_count} startups</span>
                <span className="badge">{track.open_roles_count} roles</span>
                {track.fresher_roles_count > 0 && (
                  <span className="badge badge-accent">
                    {track.fresher_roles_count} fresher
                  </span>
                )}
              </div>
            </button>
          );
        })}
      </div>

      <div
        className="stack"
        style={{
          padding: "1rem",
          borderRadius: "12px",
          background: "rgba(15, 23, 42, 0.45)",
          border: "1px solid rgba(148, 163, 184, 0.16)",
        }}
      >
        <div className="item-header">
          <div>
            <h3 style={{ margin: 0 }}>{activeTrack.sector} Deep Dive</h3>
            <div className="muted" style={{ fontSize: "0.85rem", marginTop: "0.2rem" }}>
              {activeTrack.hiring_startups_count} of {activeTrack.startup_count} startups
              actively hiring · {activeTrack.open_roles_count} open roles
            </div>
          </div>
          <Link
            to={`/opportunities?search=${encodeURIComponent(activeTrack.sector.split(" ")[0])}`}
            className="btn btn-secondary"
          >
            Browse Roles
          </Link>
        </div>

        {activeTrack.top_skills.length > 0 && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: "0.45rem", alignItems: "center" }}>
            <span className="muted" style={{ fontSize: "0.82rem" }}>
              Most requested skills:
            </span>
            {activeTrack.top_skills.map((skill) => (
              <span key={skill} className="badge badge-accent">
                {skill}
              </span>
            ))}
          </div>
        )}

        {activeTrack.sample_roles.length > 0 && (
          <div className="stack" style={{ gap: "0.45rem" }}>
            <strong style={{ fontSize: "0.88rem" }}>Featured Live Roles</strong>
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))",
                gap: "0.55rem",
              }}
            >
              {activeTrack.sample_roles.map((role) => (
                <Link
                  key={role.opportunity_id}
                  to={`/opportunities/${role.opportunity_id}`}
                  style={{
                    padding: "0.65rem 0.8rem",
                    borderRadius: "10px",
                    background: "rgba(30, 41, 59, 0.6)",
                    border: "1px solid rgba(148, 163, 184, 0.15)",
                    textDecoration: "none",
                    color: "inherit",
                  }}
                >
                  <div style={{ fontWeight: 600, fontSize: "0.88rem" }}>
                    {role.title}
                  </div>
                  <div className="muted" style={{ fontSize: "0.78rem", marginTop: "0.15rem" }}>
                    {role.startup_name} · {role.opportunity_type}
                    {role.experience_level ? ` · ${role.experience_level}` : ""}
                  </div>
                </Link>
              ))}
            </div>
          </div>
        )}

        {activeTrack.featured_startups.length > 0 && (
          <div className="stack" style={{ gap: "0.45rem" }}>
            <strong style={{ fontSize: "0.88rem" }}>Top Startups in {activeTrack.sector}</strong>
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))",
                gap: "0.55rem",
              }}
            >
              {activeTrack.featured_startups.map((startup) => (
                <div
                  key={startup.id}
                  style={{
                    padding: "0.7rem 0.85rem",
                    borderRadius: "10px",
                    background: "rgba(30, 41, 59, 0.45)",
                    border: "1px solid rgba(148, 163, 184, 0.14)",
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "space-between",
                    gap: "0.45rem",
                  }}
                >
                  <div>
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        gap: "0.4rem",
                      }}
                    >
                      <strong style={{ fontSize: "0.9rem" }}>{startup.name}</strong>
                      {startup.best_match_score > 0 && (
                        <span className="badge badge-success">
                          {startup.best_match_score}% match
                        </span>
                      )}
                    </div>
                    <div className="muted" style={{ fontSize: "0.78rem", marginTop: "0.15rem" }}>
                      {startup.focus_area || activeTrack.sector}
                      {startup.location ? ` · ${startup.location}` : ""}
                    </div>
                  </div>
                  <div className="item-actions" style={{ gap: "0.4rem" }}>
                    <Link
                      to={`/opportunities?search=${encodeURIComponent(startup.name)}`}
                      className="btn btn-secondary"
                      style={{ fontSize: "0.76rem", padding: "0.3rem 0.6rem" }}
                    >
                      {startup.open_roles_count > 0
                        ? `View ${startup.open_roles_count} Roles`
                        : "Check Roles"}
                    </Link>
                    {(startup.careers_url || startup.website) && (
                      <a
                        href={startup.careers_url || startup.website}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="btn btn-secondary"
                        style={{ fontSize: "0.76rem", padding: "0.3rem 0.6rem" }}
                      >
                        Careers
                      </a>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
