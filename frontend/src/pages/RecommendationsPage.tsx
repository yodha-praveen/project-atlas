import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";
import { COUNTRY_FILTER_OPTIONS } from "../data/profileOptions";
import {
  getFreshnessBadge,
  isCoreEngineeringRole,
} from "../utils/opportunitySignals";

const PAGE_SIZE = 20;
const REC_FILTERS_STORAGE_KEY = "vedhapath.recommendations.filters";

interface SavedRecFilters {
  opportunityType: string;
  workMode: string;
  country: string;
  postedWithinDays: string;
  experienceLevel: string;
  hasSearched: boolean;
  offset: number;
}

function loadSavedFilters(): SavedRecFilters {
  try {
    const raw = sessionStorage.getItem(REC_FILTERS_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<SavedRecFilters>;
      return {
        opportunityType: parsed.opportunityType ?? "",
        workMode: parsed.workMode ?? "",
        country: parsed.country ?? "",
        postedWithinDays: parsed.postedWithinDays ?? "",
        experienceLevel: parsed.experienceLevel ?? "",
        hasSearched: Boolean(parsed.hasSearched),
        offset: Number.isFinite(parsed.offset) ? Number(parsed.offset) : 0,
      };
    }
  } catch {
    // Ignore invalid storage
  }
  return {
    opportunityType: "",
    workMode: "",
    country: "",
    postedWithinDays: "",
    experienceLevel: "",
    hasSearched: false,
    offset: 0,
  };
}

export function RecommendationsPage() {
  const [initial] = useState<SavedRecFilters>(() => loadSavedFilters());
  const [opportunityType, setOpportunityType] = useState(initial.opportunityType);
  const [workMode, setWorkMode] = useState(initial.workMode);
  const [country, setCountry] = useState(initial.country);
  const [postedWithinDays, setPostedWithinDays] = useState(initial.postedWithinDays);
  const [experienceLevel, setExperienceLevel] = useState(initial.experienceLevel);
  const [hasSearched, setHasSearched] = useState(initial.hasSearched);
  const [offset, setOffset] = useState(initial.offset);

  function persistFilters(next: SavedRecFilters) {
    try {
      sessionStorage.setItem(REC_FILTERS_STORAGE_KEY, JSON.stringify(next));
    } catch {
      // Ignore storage quota errors
    }
  }

  const { data, isLoading, isFetching, error } = useQuery({
    queryKey: [
      "recommendations",
      { opportunityType, workMode, country, postedWithinDays, experienceLevel, offset },
    ],
    queryFn: () =>
      atlasApi.listRecommendations({
        limit: PAGE_SIZE,
        offset,
        opportunity_type: opportunityType || undefined,
        work_mode: workMode || undefined,
        country: country || undefined,
        posted_within_days: postedWithinDays ? Number(postedWithinDays) : undefined,
        experience_level: experienceLevel || undefined,
      }),
    enabled: hasSearched,
    retry: false,
  });

  if (isLoading) return <div className="page-loading">Ranking matching opportunities...</div>;

  if (error instanceof ApiError && error.status === 404) {
    return (
      <div className="card">
        <h1>Recommendations</h1>
        <p>
          You need a career profile before VedhaPath can rank opportunities for you.
        </p>
        <Link to="/profile" className="btn btn-primary">
          Create Career Profile
        </Link>
      </div>
    );
  }

  if (error) {
    return (
      <div className="alert-error">
        {error instanceof ApiError ? error.detail : "Failed to load recommendations"}
      </div>
    );
  }

  return (
    <div className="stack">
      <div className="card">
        <h1>Recommended for You</h1>
        <p className="muted">
          {hasSearched
            ? `Ranked against your target roles, skills, work mode, and location (${data?.total ?? 0} matches).`
            : "Select your filters below before ranking opportunities for a faster, focused search."}
        </p>
        <div className="filters-row">
          <select
            value={opportunityType}
            onChange={(e) => {
              const val = e.target.value;
              setOpportunityType(val);
              setOffset(0);
              persistFilters({
                opportunityType: val,
                workMode,
                country,
                postedWithinDays,
                experienceLevel,
                hasSearched,
                offset: 0,
              });
            }}
          >
            <option value="">All types</option>
            <option value="internship">Internship</option>
            <option value="job">Job</option>
          </select>
          <select
            value={workMode}
            onChange={(e) => {
              const val = e.target.value;
              setWorkMode(val);
              setOffset(0);
              persistFilters({
                opportunityType,
                workMode: val,
                country,
                postedWithinDays,
                experienceLevel,
                hasSearched,
                offset: 0,
              });
            }}
          >
            <option value="">All work modes</option>
            <option value="remote">Remote</option>
            <option value="hybrid">Hybrid</option>
            <option value="onsite">Onsite</option>
          </select>
          <select
            value={country}
            onChange={(e) => {
              const val = e.target.value;
              setCountry(val);
              setOffset(0);
              persistFilters({
                opportunityType,
                workMode,
                country: val,
                postedWithinDays,
                experienceLevel,
                hasSearched,
                offset: 0,
              });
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
            value={postedWithinDays}
            onChange={(e) => {
              const val = e.target.value;
              setPostedWithinDays(val);
              setOffset(0);
              persistFilters({
                opportunityType,
                workMode,
                country,
                postedWithinDays: val,
                experienceLevel,
                hasSearched,
                offset: 0,
              });
            }}
          >
            <option value="">Any time</option>
            <option value="2">New (&lt;48h)</option>
            <option value="7">Last 7 days</option>
            <option value="30">Last 30 days</option>
          </select>
          <select
            value={experienceLevel}
            onChange={(e) => {
              const val = e.target.value;
              setExperienceLevel(val);
              setOffset(0);
              persistFilters({
                opportunityType,
                workMode,
                country,
                postedWithinDays,
                experienceLevel: val,
                hasSearched,
                offset: 0,
              });
            }}
          >
            <option value="">All experience levels</option>
            <option value="fresher">Fresher / Entry-level</option>
            <option value="experienced">Experienced / Senior</option>
          </select>
          <button
            type="button"
            className="btn btn-primary"
            disabled={isFetching}
            onClick={() => {
              setOffset(0);
              setHasSearched(true);
              persistFilters({
                opportunityType,
                workMode,
                country,
                postedWithinDays,
                experienceLevel,
                hasSearched: true,
                offset: 0,
              });
            }}
          >
            {isFetching ? "Ranking..." : "Find Recommendations"}
          </button>
          {hasSearched && (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => {
                setOpportunityType("");
                setWorkMode("");
                setCountry("");
                setPostedWithinDays("");
                setExperienceLevel("");
                setOffset(0);
                setHasSearched(false);
                persistFilters({
                  opportunityType: "",
                  workMode: "",
                  country: "",
                  postedWithinDays: "",
                  experienceLevel: "",
                  hasSearched: false,
                  offset: 0,
                });
              }}
            >
              Reset
            </button>
          )}
        </div>
      </div>

      {!hasSearched ? (
        <div className="card muted">
          Pick a <strong>Country</strong>, <strong>Type</strong>, <strong>Work mode</strong>, or <strong>Freshness</strong> above and click <strong>Find Recommendations</strong>.
        </div>
      ) : data && data.items.length === 0 ? (
        <div className="card muted">
          No matches yet. Try adding more skills or roles in{" "}
          <Link to="/profile">your profile</Link>.
        </div>
      ) : (
        <div className="stack">
          {data?.items.map(({ score, reasons, opportunity }) => {
            const freshness = getFreshnessBadge(opportunity.posted_date);
            const isCore = isCoreEngineeringRole(opportunity.title);
            return (
            <div key={opportunity.id} className="card item-card">
              <div className="item-header">
                <div>
                  <Link
                    to={`/opportunities/${opportunity.id}`}
                    className="item-title"
                  >
                    {opportunity.title}
                  </Link>
                  <div className="muted">
                    {opportunity.company_name}
                    {opportunity.location ? ` · ${opportunity.location}` : ""}
                  </div>
                </div>
                <span className="score-pill">{score} / 100</span>
              </div>

              <div className="badges">
                {freshness && (
                  <span
                    className={`badge ${
                      freshness.tone === "success"
                        ? "badge-success"
                        : freshness.tone === "warn"
                          ? "badge-warn"
                          : freshness.tone === "danger"
                            ? "badge-danger"
                            : ""
                    }`}
                  >
                    {freshness.label}
                  </span>
                )}
                {isCore && <span className="badge">Core Engineering</span>}
                {reasons.matched_roles.map((role) => (
                  <span key={role} className="badge badge-success">
                    Role: {role}
                  </span>
                ))}
                {reasons.matched_skills.map((skill) => (
                  <span key={skill} className="badge">
                    {skill}
                  </span>
                ))}
                <span className="badge">Work mode: {reasons.work_mode}</span>
                {reasons.location_match && (
                  <span className="badge badge-success">Location match</span>
                )}
                {reasons.experience_mismatch && (
                  <span className="badge badge-danger">Seniority mismatch</span>
                )}
              </div>

              <div className="item-actions">
                <Link
                  to={`/opportunities/${opportunity.id}`}
                  className="btn btn-secondary"
                >
                  Details &amp; AI Fit
                </Link>
                <a
                  href={opportunity.application_url}
                  target="_blank"
                  rel="noreferrer"
                  className="btn btn-primary"
                >
                  Apply
                </a>
              </div>
            </div>
            );
          })}
        </div>
      )}

      {data && (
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
      )}
    </div>
  );
}
