import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";
import { COUNTRY_FILTER_OPTIONS } from "../data/profileOptions";
import { EngineeringFrontierExplorer } from "../components/EngineeringFrontierExplorer";
import { SkillUnlocker } from "../components/SkillUnlocker";
import { StartupOrbit } from "../components/StartupOrbit";

const PAGE_SIZE = 20;

export function StartupsPage() {
  const [search, setSearch] = useState("");
  const [fundingStage, setFundingStage] = useState("");
  const [isHiring, setIsHiring] = useState("");
  const [country, setCountry] = useState("");
  const [experienceLevel, setExperienceLevel] = useState("");
  const [targetRolesOnly, setTargetRolesOnly] = useState(false);
  const [showOrbit, setShowOrbit] = useState(true);
  const [showUnlocker, setShowUnlocker] = useState(false);
  const [showFrontier, setShowFrontier] = useState(false);
  const [offset, setOffset] = useState(0);

  const { data, isLoading, error } = useQuery({
    queryKey: ["startups", { search, fundingStage, isHiring, country, experienceLevel, targetRolesOnly, offset }],
    queryFn: () =>
      atlasApi.listStartups({
        limit: PAGE_SIZE,
        offset,
        search: search.trim() || undefined,
        funding_stage: fundingStage || undefined,
        is_hiring: isHiring || undefined,
        country: country || undefined,
        experience_level: experienceLevel || undefined,
        target_roles_only: targetRolesOnly,
      }),
  });

  return (
    <div className="stack">
      <div className="card stack">
        <div className="item-header">
          <h1 style={{ margin: 0 }}>Startups &amp; Engineering Companies</h1>
          <div className="item-actions">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setShowOrbit((prev) => !prev)}
            >
              {showOrbit ? "Hide Match Orbit" : "Show Match Orbit"}
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setShowUnlocker((prev) => !prev)}
            >
              {showUnlocker ? "Hide Skill Unlocker" : "Show Skill Unlocker"}
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setShowFrontier((prev) => !prev)}
            >
              {showFrontier ? "Hide Frontier Explorer" : "Show Frontier Explorer"}
            </button>
          </div>
        </div>
        <div className="filters-row">
          <input
            type="search"
            placeholder="Search name or focus area..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setOffset(0);
            }}
          />
          <select
            value={fundingStage}
            onChange={(e) => {
              setFundingStage(e.target.value);
              setOffset(0);
            }}
          >
            <option value="">All stages</option>
            <option value="pre_seed">Pre-seed</option>
            <option value="seed">Seed</option>
            <option value="series_a">Series A</option>
            <option value="series_b">Series B</option>
            <option value="later">Later</option>
          </select>
          <select
            value={isHiring}
            onChange={(e) => {
              setIsHiring(e.target.value);
              setOffset(0);
            }}
          >
            <option value="">Hiring: Any</option>
            <option value="true">Hiring</option>
            <option value="false">Not hiring</option>
          </select>
          <select
            value={country}
            onChange={(e) => {
              setCountry(e.target.value);
              setOffset(0);
            }}
          >
            <option value="">All countries</option>
            {COUNTRY_FILTER_OPTIONS.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <select
            value={experienceLevel}
            onChange={(e) => {
              setExperienceLevel(e.target.value);
              setOffset(0);
            }}
          >
            <option value="">All experience levels</option>
            <option value="fresher">Fresher / Entry-level</option>
            <option value="experienced">Experienced / Senior</option>
          </select>
          <label className="checkbox-inline">
            <input
              type="checkbox"
              checked={targetRolesOnly}
              onChange={(e) => {
                setTargetRolesOnly(e.target.checked);
                setOffset(0);
              }}
            />
            Hiring for My Target Roles
          </label>
        </div>
      </div>

      {showOrbit && <StartupOrbit />}
      {showUnlocker && <SkillUnlocker />}
      {showFrontier && <EngineeringFrontierExplorer />}

      {isLoading && <div className="page-loading">Loading startups...</div>}
      {error && (
        <div className="alert-error">
          {error instanceof ApiError ? error.detail : "Failed to load startups"}
        </div>
      )}

      {data && (
        <>
          <div className="muted">
            Showing {data.items.length} of {data.total} startups
          </div>
          {data.items.length === 0 ? (
            <div className="card muted">No matching startups found.</div>
          ) : (
            <div className="stack">
              {data.items.map((startup) => (
                <div key={startup.id} className="card item-card">
                  <div className="item-header">
                    <div>
                      <strong className="item-title">{startup.name}</strong>
                      <div className="muted">
                        {startup.focus_area || "AI"}
                        {startup.location ? ` · ${startup.location}` : ""}
                      </div>
                    </div>
                    <div className="badges">
                      {startup.funding_stage && (
                        <span className="badge">{startup.funding_stage}</span>
                      )}
                      {startup.is_hiring && (
                        <span className="badge badge-success">Hiring</span>
                      )}
                    </div>
                  </div>
                  {startup.description && <p>{startup.description}</p>}
                  <div className="item-actions">
                    <Link
                      to={`/opportunities?startup_id=${startup.id}`}
                      className="btn btn-primary"
                    >
                      View Open Roles
                    </Link>
                    <a
                      href={startup.website}
                      target="_blank"
                      rel="noreferrer"
                      className="btn btn-secondary"
                    >
                      Visit Website
                    </a>
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="pagination">
            <button
              type="button"
              className="btn btn-secondary"
              disabled={offset === 0}
              onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
            >
              Previous
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={offset + PAGE_SIZE >= data.total}
              onClick={() => setOffset(offset + PAGE_SIZE)}
            >
              Next
            </button>
          </div>
        </>
      )}
    </div>
  );
}
