import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import type { UnlockedStartupPreview } from "../api/types";

export function SkillUnlocker() {
  const [selectedSkills, setSelectedSkills] = useState<string[]>([]);

  const { data, isLoading } = useQuery({
    queryKey: ["startup-readiness"],
    queryFn: () => atlasApi.getStartupReadiness(),
  });

  const { simulatedTotal, newlyUnlockedCount, simulatedPercent, unlockedPreviews } =
    useMemo(() => {
      if (!data) {
        return {
          simulatedTotal: 0,
          newlyUnlockedCount: 0,
          simulatedPercent: 0,
          unlockedPreviews: [] as UnlockedStartupPreview[],
        };
      }
      const unionIds = new Set<number>();
      const previewMap = new Map<number, UnlockedStartupPreview>();

      for (const opt of data.suggestions) {
        if (!selectedSkills.includes(opt.skill)) continue;
        for (const id of opt.newly_unlocked_startup_ids) {
          unionIds.add(id);
        }
        for (const s of opt.sample_startups) {
          if (!previewMap.has(s.id)) previewMap.set(s.id, s);
        }
      }

      const simTotal = Math.min(
        data.total_startups,
        data.unlocked_now + unionIds.size,
      );
      const simPct =
        data.total_startups > 0
          ? Math.round((simTotal / data.total_startups) * 100)
          : 0;
      return {
        simulatedTotal: simTotal,
        newlyUnlockedCount: unionIds.size,
        simulatedPercent: simPct,
        unlockedPreviews: Array.from(previewMap.values()).slice(0, 6),
      };
    }, [data, selectedSkills]);

  function toggleSkill(skill: string) {
    setSelectedSkills((prev) =>
      prev.includes(skill) ? prev.filter((s) => s !== skill) : [...prev, skill],
    );
  }

  if (isLoading) {
    return (
      <div className="card muted">Calculating your Startup Readiness Meter...</div>
    );
  }

  if (!data || data.total_startups === 0) {
    return null;
  }

  return (
    <div className="card stack">
      <div className="item-header">
        <div>
          <h2 style={{ margin: 0 }}>Startup Readiness &amp; What-If Skill Unlocker</h2>
          <p className="muted" style={{ margin: "0.25rem 0 0" }}>
            {selectedSkills.length === 0 ? (
              <>
                Your current profile unlocks{" "}
                <strong>
                  {data.unlocked_now} / {data.total_startups}
                </strong>{" "}
                startups ({data.readiness_percent}%). Toggle skills below to see how
                many more startups unlock.
              </>
            ) : (
              <>
                With <strong>{selectedSkills.join(" + ")}</strong>, you unlock{" "}
                <strong>
                  {simulatedTotal} / {data.total_startups}
                </strong>{" "}
                startups ({simulatedPercent}%) —{" "}
                <span style={{ color: "var(--primary)", fontWeight: 700 }}>
                  +{newlyUnlockedCount} newly unlocked!
                </span>
              </>
            )}
          </p>
        </div>
        <span className="score-pill">{simulatedPercent}% Ready</span>
      </div>

      <div
        style={{
          height: "10px",
          borderRadius: "999px",
          background: "rgba(255,255,255,0.08)",
          overflow: "hidden",
          border: "1px solid var(--border)",
        }}
      >
        <div
          style={{
            height: "100%",
            width: `${Math.max(4, simulatedPercent)}%`,
            background: "linear-gradient(90deg, #A78BFA, #FDE047)",
            borderRadius: "999px",
            transition: "width 0.3s ease",
          }}
        />
      </div>

      {data.suggestions.length > 0 ? (
        <div className="stack" style={{ gap: "0.65rem" }}>
          <div className="muted" style={{ fontSize: "0.88rem" }}>
            Click high-ROI skills to simulate unlocking more startups:
          </div>
          <div className="badges">
            {data.suggestions.map((opt) => {
              const active = selectedSkills.includes(opt.skill);
              return (
                <button
                  key={opt.skill}
                  type="button"
                  className={`btn ${active ? "btn-primary" : "btn-secondary"}`}
                  style={{ padding: "0.35rem 0.85rem", fontSize: "0.84rem" }}
                  onClick={() => toggleSkill(opt.skill)}
                >
                  {active ? "✓ " : "+ "}
                  {opt.skill} (+{opt.newly_unlocked_count} startup
                  {opt.newly_unlocked_count === 1 ? "" : "s"})
                </button>
              );
            })}
            {selectedSkills.length > 0 && (
              <button
                type="button"
                className="btn btn-secondary"
                style={{ padding: "0.35rem 0.75rem", fontSize: "0.82rem" }}
                onClick={() => setSelectedSkills([])}
              >
                Reset
              </button>
            )}
          </div>
        </div>
      ) : (
        <div className="muted">
          Your profile already covers the top in-demand skills across our startup
          directory.
        </div>
      )}

      {unlockedPreviews.length > 0 && (
        <div className="row-3">
          {unlockedPreviews.map((s) => (
            <div key={s.id} className="card sub-card stack" style={{ gap: "0.45rem" }}>
              <div className="item-header">
                <strong>{s.name}</strong>
                <span className="badge">{s.sector}</span>
              </div>
              {s.focus_area && (
                <div className="muted" style={{ fontSize: "0.84rem" }}>
                  {s.focus_area}
                </div>
              )}
              <Link
                to={`/opportunities?startup_id=${s.id}`}
                className="btn btn-secondary"
                style={{ padding: "0.35rem 0.75rem", fontSize: "0.82rem" }}
              >
                {s.open_roles_count > 0
                  ? `View ${s.open_roles_count} Open Role${s.open_roles_count === 1 ? "" : "s"}`
                  : "View Startup"}
              </Link>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
