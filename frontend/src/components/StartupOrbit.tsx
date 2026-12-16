import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import type { OrbitRing, OrbitStartupNode } from "../api/types";

const SECTOR_COLORS: Record<string, string> = {
  "SDE & Software": "#60A5FA",
  "AI & LLMs": "#FDE047",
  "EV & Robotics": "#34D399",
  "Space & DeepTech": "#38BDF8",
  Fintech: "#FB7185",
  "SaaS & DevTools": "#A78BFA",
  "Consumer & Logistics": "#FBBF24",
};

const RING_RADIUS: Record<OrbitRing, number> = {
  inner: 92,
  middle: 156,
  outer: 218,
};

const RING_LABEL: Record<OrbitRing, string> = {
  inner: "Inner Ring · Best Fit",
  middle: "Middle Ring · Close Match",
  outer: "Outer Ring · Explore Frontier",
};

function initialsFor(name: string): string {
  const words = name.trim().split(/\s+/);
  if (words.length >= 2) {
    return `${words[0][0] ?? ""}${words[1][0] ?? ""}`.toUpperCase();
  }
  return name.slice(0, 2).toUpperCase();
}

export function StartupOrbit() {
  const [sectorFilter, setSectorFilter] = useState<string>("All");
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["startup-orbit"],
    queryFn: () => atlasApi.getStartupOrbit(),
  });

  const filteredNodes = useMemo(() => {
    const nodes = data?.nodes ?? [];
    if (sectorFilter === "All") return nodes;
    if (sectorFilter === "SDE & Software") {
      const sdeTerms = [
        "sde",
        "swe",
        "software",
        "backend",
        "full stack",
        "fullstack",
        "frontend",
        "developer",
        "platform",
        "api",
        "cloud",
      ];
      return nodes.filter((n) => {
        if (n.sector === "SDE & Software" || n.sector === "SaaS & DevTools") {
          return true;
        }
        const text = `${n.focus_area ?? ""} ${n.matched_role_title ?? ""}`.toLowerCase();
        return sdeTerms.some((term) => text.includes(term));
      });
    }
    return nodes.filter((n) => n.sector === sectorFilter);
  }, [data, sectorFilter]);

  const positionedNodes = useMemo(() => {
    const byRing: Record<OrbitRing, OrbitStartupNode[]> = {
      inner: [],
      middle: [],
      outer: [],
    };
    for (const n of filteredNodes) {
      byRing[n.ring].push(n);
    }
    const result: Array<{ node: OrbitStartupNode; x: number; y: number }> = [];
    (["inner", "middle", "outer"] as const).forEach((ring, ringIdx) => {
      const list = byRing[ring];
      const radius = RING_RADIUS[ring];
      const phaseOffset = ringIdx * 0.45;
      list.forEach((node, idx) => {
        const angle = (idx / Math.max(1, list.length)) * Math.PI * 2 + phaseOffset;
        result.push({
          node,
          x: 260 + Math.cos(angle) * radius,
          y: 260 + Math.sin(angle) * radius,
        });
      });
    });
    return result;
  }, [filteredNodes]);

  const activeNode =
    positionedNodes.find((p) => p.node.id === selectedId)?.node ??
    positionedNodes[0]?.node ??
    null;

  if (isLoading) {
    return (
      <div className="card muted">Building your Startup Match Orbit...</div>
    );
  }

  if (!data || data.nodes.length === 0) {
    return null;
  }

  const sectors = ["All", ...Object.keys(SECTOR_COLORS)];

  return (
    <div className="card stack">
      <div className="item-header">
        <div>
          <h2 style={{ margin: 0 }}>Startup Match Orbit</h2>
          <p className="muted" style={{ margin: "0.25rem 0 0" }}>
            Your skills &amp; target roles sit at the center — startups orbit closer
            the stronger they match ({data.inner_count} Best Fit ·{" "}
            {data.middle_count} Close · {data.outer_count} Explore across{" "}
            {data.total_startups} startups).
          </p>
        </div>
        <span className="score-pill">
          {data.target_roles_count} roles · {data.skills_count} skills
        </span>
      </div>

      <div className="badges">
        {sectors.map((sec) => {
          const active = sectorFilter === sec;
          const color = SECTOR_COLORS[sec];
          return (
            <button
              key={sec}
              type="button"
              className={`btn ${active ? "btn-primary" : "btn-secondary"}`}
              style={{ padding: "0.32rem 0.78rem", fontSize: "0.82rem" }}
              onClick={() => {
                setSectorFilter(sec);
                setSelectedId(null);
              }}
            >
              {color && (
                <span
                  style={{
                    width: "8px",
                    height: "8px",
                    borderRadius: "999px",
                    background: active ? "#18181B" : color,
                    display: "inline-block",
                  }}
                />
              )}
              {sec}
            </button>
          );
        })}
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
          gap: "1.25rem",
          alignItems: "center",
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "center",
            alignItems: "center",
            padding: "0.25rem",
          }}
        >
          <svg
            viewBox="0 0 520 520"
            style={{ width: "100%", maxWidth: "430px", height: "auto" }}
            role="img"
            aria-label="Startup Match Orbit Radar"
          >
            <defs>
              <radialGradient id="orbitGlow" cx="50%" cy="50%" r="50%">
                <stop offset="0%" stopColor="rgba(167,139,250,0.28)" />
                <stop offset="65%" stopColor="rgba(253,224,71,0.06)" />
                <stop offset="100%" stopColor="rgba(11,13,20,0)" />
              </radialGradient>
            </defs>

            <circle cx="260" cy="260" r="248" fill="url(#orbitGlow)" />

            <circle
              cx="260"
              cy="260"
              r={RING_RADIUS.outer}
              fill="none"
              stroke="rgba(255,255,255,0.12)"
              strokeDasharray="5 6"
            />
            <circle
              cx="260"
              cy="260"
              r={RING_RADIUS.middle}
              fill="none"
              stroke="rgba(167,139,250,0.3)"
              strokeDasharray="4 4"
            />
            <circle
              cx="260"
              cy="260"
              r={RING_RADIUS.inner}
              fill="none"
              stroke="rgba(253,224,71,0.45)"
              strokeWidth="1.5"
            />

            <text
              x="260"
              y={260 - RING_RADIUS.inner - 6}
              textAnchor="middle"
              fill="#FDE047"
              fontSize="10"
              fontWeight="600"
            >
              BEST FIT
            </text>
            <text
              x="260"
              y={260 - RING_RADIUS.middle - 6}
              textAnchor="middle"
              fill="#C4B5FD"
              fontSize="10"
            >
              CLOSE MATCH
            </text>
            <text
              x="260"
              y={260 - RING_RADIUS.outer - 6}
              textAnchor="middle"
              fill="#94A3B8"
              fontSize="10"
            >
              EXPLORE
            </text>

            <circle
              cx="260"
              cy="260"
              r="30"
              fill="#18181B"
              stroke="#A78BFA"
              strokeWidth="2.5"
            />
            <text
              x="260"
              y="264"
              textAnchor="middle"
              fill="#FDE047"
              fontSize="12"
              fontWeight="700"
            >
              YOU
            </text>

            {positionedNodes.map(({ node, x, y }) => {
              const color = SECTOR_COLORS[node.sector] ?? "#A78BFA";
              const isActive = activeNode?.id === node.id;
              const radius = node.ring === "inner" ? 16 : node.ring === "middle" ? 13.5 : 11.5;
              return (
                <g
                  key={node.id}
                  style={{ cursor: "pointer" }}
                  onMouseEnter={() => setSelectedId(node.id)}
                  onClick={() => setSelectedId(node.id)}
                >
                  {isActive && (
                    <circle
                      cx={x}
                      cy={y}
                      r={radius + 6}
                      fill="none"
                      stroke="#FDE047"
                      strokeWidth="2"
                    />
                  )}
                  <circle
                    cx={x}
                    cy={y}
                    r={radius}
                    fill="#141622"
                    stroke={color}
                    strokeWidth={isActive ? 2.5 : 1.8}
                  />
                  <text
                    x={x}
                    y={y + 3.5}
                    textAnchor="middle"
                    fill="#F8FAFC"
                    fontSize={node.ring === "inner" ? "9.5" : "8.5"}
                    fontWeight="700"
                  >
                    {initialsFor(node.name)}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>

        {activeNode ? (
          <div className="card sub-card stack">
            <div className="item-header">
              <div>
                <h3 style={{ margin: 0 }}>{activeNode.name}</h3>
                <div className="muted">
                  {activeNode.focus_area || activeNode.sector}
                  {activeNode.location ? ` · ${activeNode.location}` : ""}
                </div>
              </div>
              {activeNode.best_match_score > 0 && (
                <span className="score-pill">
                  {activeNode.best_match_score}% Match
                </span>
              )}
            </div>

            <div className="badges">
              <span
                className={`badge ${
                  activeNode.ring === "inner"
                    ? "badge-success"
                    : activeNode.ring === "middle"
                      ? "badge-warn"
                      : ""
                }`}
              >
                {RING_LABEL[activeNode.ring]}
              </span>
              <span className="badge">{activeNode.sector}</span>
              {activeNode.funding_stage && (
                <span className="badge">{activeNode.funding_stage}</span>
              )}
              {activeNode.open_roles_count > 0 && (
                <span className="badge badge-success">
                  {activeNode.open_roles_count} open role
                  {activeNode.open_roles_count === 1 ? "" : "s"}
                </span>
              )}
            </div>

            {activeNode.matched_role_title && (
              <div>
                <strong>Top Matching Role:</strong> {activeNode.matched_role_title}
              </div>
            )}

            {activeNode.matched_skills.length > 0 && (
              <div className="badges">
                {activeNode.matched_skills.map((sk) => (
                  <span key={sk} className="badge badge-success">
                    ✓ {sk}
                  </span>
                ))}
              </div>
            )}

            <div className="item-actions">
              <Link
                to={`/opportunities?startup_id=${activeNode.id}`}
                className="btn btn-primary"
              >
                View Open Roles
              </Link>
              <a
                href={activeNode.careers_url || activeNode.website}
                target="_blank"
                rel="noreferrer"
                className="btn btn-secondary"
              >
                Visit Careers
              </a>
            </div>
          </div>
        ) : (
          <div className="card sub-card muted">
            No startups in this sector yet. Select &ldquo;All&rdquo; to view all
            orbiting startups.
          </div>
        )}
      </div>
    </div>
  );
}
