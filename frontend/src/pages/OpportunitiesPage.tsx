import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";
import type { OpportunityType, WorkMode } from "../api/types";
import { COUNTRY_FILTER_OPTIONS } from "../data/profileOptions";
import {
  getFreshnessBadge,
  isCoreEngineeringRole,
} from "../utils/opportunitySignals";

const PAGE_SIZE = 20;

export function OpportunitiesPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [searchParams, setSearchParams] = useSearchParams();
  const startupIdParam = searchParams.get("startup_id");
  const startupId = startupIdParam ? Number(startupIdParam) : undefined;
  const [search, setSearch] = useState("");
  const [opportunityType, setOpportunityType] = useState("");
  const [workMode, setWorkMode] = useState("");
  const [country, setCountry] = useState("");
  const [postedWithinDays, setPostedWithinDays] = useState("");
  const [experienceLevel, setExperienceLevel] = useState("");
  const [hideStale, setHideStale] = useState(false);
  const [includeClosed, setIncludeClosed] = useState(false);
  const [targetRolesOnly, setTargetRolesOnly] = useState(!Number.isFinite(startupId));
  const [offset, setOffset] = useState(0);
  const [showImport, setShowImport] = useState(false);
  const [showManualJd, setShowManualJd] = useState(false);
  const [importUrl, setImportUrl] = useState("");
  const [importTitle, setImportTitle] = useState("");
  const [importCompany, setImportCompany] = useState("");
  const [importLocation, setImportLocation] = useState("");
  const [importType, setImportType] = useState<OpportunityType | "">("");
  const [importWorkMode, setImportWorkMode] = useState<WorkMode | "">("");
  const [importDescription, setImportDescription] = useState("");
  const [importError, setImportError] = useState<string | null>(null);

  const { data, isLoading, error } = useQuery({
    queryKey: [
      "opportunities",
      { search, opportunityType, workMode, country, postedWithinDays, experienceLevel, hideStale, includeClosed, targetRolesOnly, startupId, offset },
    ],
    queryFn: () =>
      atlasApi.listOpportunities({
        limit: PAGE_SIZE,
        offset,
        search: search.trim() || undefined,
        opportunity_type: opportunityType || undefined,
        work_mode: workMode || undefined,
        country: country || undefined,
        posted_within_days: postedWithinDays ? Number(postedWithinDays) : undefined,
        experience_level: experienceLevel || undefined,
        hide_stale: hideStale,
        target_roles_only: targetRolesOnly,
        startup_id: Number.isFinite(startupId) ? startupId : undefined,
        include_closed: includeClosed,
      }),
  });

  const savedQuery = useQuery({
    queryKey: ["saved", "all-ids"],
    queryFn: () => atlasApi.listSaved({ limit: 100, offset: 0 }),
  });

  const savedIds = new Set(
    (savedQuery.data?.items ?? []).map((item) => item.opportunity.id),
  );

  const saveMutation = useMutation({
    mutationFn: async ({ id, isSaved }: { id: number; isSaved: boolean }) => {
      if (isSaved) {
        await atlasApi.unsaveOpportunity(id);
      } else {
        await atlasApi.saveOpportunity(id);
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["saved"] });
    },
  });

  const importMutation = useMutation({
    mutationFn: () =>
      atlasApi.importExternalJob({
        url: importUrl.trim(),
        title: importTitle.trim() || undefined,
        company_name: importCompany.trim() || undefined,
        location: importLocation.trim() || undefined,
        opportunity_type: importType || undefined,
        work_mode: importWorkMode || undefined,
        description: importDescription.trim() || undefined,
      }),
    onSuccess: (res) => {
      setImportError(null);
      queryClient.invalidateQueries({ queryKey: ["opportunities"] });
      navigate(`/opportunities/${res.opportunity.id}`);
    },
    onError: (err) => {
      setImportError(
        err instanceof ApiError
          ? err.detail
          : "Could not import job from that URL.",
      );
      setShowManualJd(true);
    },
  });

  function handleImportSubmit(event: FormEvent) {
    event.preventDefault();
    if (!importUrl.trim()) return;
    setImportError(null);
    importMutation.mutate();
  }

  return (
    <div className="stack">
      <div className="card stack">
        <div className="item-header">
          <h1 style={{ margin: 0 }}>Opportunities</h1>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => setShowImport((prev) => !prev)}
          >
            {showImport ? "Close Import" : "+ Import External Job"}
          </button>
        </div>

        {showImport && (
          <form onSubmit={handleImportSubmit} className="card sub-card stack">
            <div>
              <strong>Import &amp; Evaluate Any External Job URL</strong>
              <p className="muted" style={{ margin: "0.25rem 0 0" }}>
                Paste any LinkedIn, Wellfound, Internshala, Greenhouse, Lever, or
                company career link to run AI Fit, Resume Tailor, Mock Interview,
                and Backchannel on it.
              </p>
            </div>
            {importError && <div className="alert-error">{importError}</div>}
            <label className="field">
              <span>Job URL *</span>
              <input
                type="url"
                required
                placeholder="https://boards.greenhouse.io/company/jobs/12345"
                value={importUrl}
                onChange={(e) => setImportUrl(e.target.value)}
              />
            </label>
            <div className="item-actions">
              <button
                type="submit"
                className="btn btn-primary"
                disabled={importMutation.isPending}
              >
                {importMutation.isPending ? "Importing..." : "Import & Evaluate"}
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setShowManualJd((prev) => !prev)}
              >
                {showManualJd ? "Hide Manual JD Fields" : "Paste JD Text / Details"}
              </button>
            </div>
            {showManualJd && (
              <div className="stack">
                <div className="row-2">
                  <label className="field">
                    <span>Job Title</span>
                    <input
                      type="text"
                      placeholder="e.g. Embedded Systems Intern"
                      value={importTitle}
                      onChange={(e) => setImportTitle(e.target.value)}
                    />
                  </label>
                  <label className="field">
                    <span>Company Name</span>
                    <input
                      type="text"
                      placeholder="e.g. Ather Energy"
                      value={importCompany}
                      onChange={(e) => setImportCompany(e.target.value)}
                    />
                  </label>
                </div>
                <div className="row-3">
                  <label className="field">
                    <span>Location</span>
                    <input
                      type="text"
                      placeholder="e.g. Bengaluru, India"
                      value={importLocation}
                      onChange={(e) => setImportLocation(e.target.value)}
                    />
                  </label>
                  <label className="field">
                    <span>Type</span>
                    <select
                      value={importType}
                      onChange={(e) =>
                        setImportType(e.target.value as OpportunityType | "")
                      }
                    >
                      <option value="">Auto-detect</option>
                      <option value="internship">Internship</option>
                      <option value="job">Job</option>
                    </select>
                  </label>
                  <label className="field">
                    <span>Work Mode</span>
                    <select
                      value={importWorkMode}
                      onChange={(e) =>
                        setImportWorkMode(e.target.value as WorkMode | "")
                      }
                    >
                      <option value="">Auto-detect</option>
                      <option value="remote">Remote</option>
                      <option value="hybrid">Hybrid</option>
                      <option value="onsite">Onsite</option>
                    </select>
                  </label>
                </div>
                <label className="field">
                  <span>Job Description (paste if site blocks auto-fetch)</span>
                  <textarea
                    rows={4}
                    placeholder="Paste full job description here..."
                    value={importDescription}
                    onChange={(e) => setImportDescription(e.target.value)}
                  />
                </label>
              </div>
            )}
          </form>
        )}
        <div className="filters-row">
          <input
            type="search"
            placeholder="Search title or company..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setOffset(0);
            }}
          />
          <select
            value={opportunityType}
            onChange={(e) => {
              setOpportunityType(e.target.value);
              setOffset(0);
            }}
          >
            <option value="">All types</option>
            <option value="internship">Internship</option>
            <option value="job">Job</option>
          </select>
          <select
            value={workMode}
            onChange={(e) => {
              setWorkMode(e.target.value);
              setOffset(0);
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
            value={postedWithinDays}
            onChange={(e) => {
              setPostedWithinDays(e.target.value);
              setOffset(0);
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
            My Target Roles Only
          </label>
          <label className="checkbox-inline">
            <input
              type="checkbox"
              checked={hideStale}
              onChange={(e) => {
                setHideStale(e.target.checked);
                setOffset(0);
              }}
            />
            Hide stale (45d+)
          </label>
          <label className="checkbox-inline">
            <input
              type="checkbox"
              checked={includeClosed}
              onChange={(e) => {
                setIncludeClosed(e.target.checked);
                setOffset(0);
              }}
            />
            Include closed
          </label>
          {startupId && (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => {
                setSearchParams({});
                setOffset(0);
              }}
            >
              Startup #{startupId} &times;
            </button>
          )}
        </div>
      </div>

      {isLoading && <div className="page-loading">Loading opportunities...</div>}
      {error && (
        <div className="alert-error">
          {error instanceof ApiError ? error.detail : "Failed to load opportunities"}
        </div>
      )}

      {data && (
        <>
          <div className="muted">
            Showing {data.items.length} of {data.total} opportunities
          </div>
          {data.items.length === 0 ? (
            <div className="card muted">No matching opportunities found.</div>
          ) : (
            <div className="stack">
              {data.items.map((opp) => {
                const isSaved = savedIds.has(opp.id);
                const freshness = getFreshnessBadge(opp.posted_date);
                const isCore = isCoreEngineeringRole(opp.title);
                return (
                  <div key={opp.id} className="card item-card">
                    <div className="item-header">
                      <div>
                        <Link to={`/opportunities/${opp.id}`} className="item-title">
                          {opp.title}
                        </Link>
                        <div className="muted">
                          {opp.company_name}
                          {opp.location ? ` · ${opp.location}` : ""}
                        </div>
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
                        <span className="badge">{opp.opportunity_type}</span>
                        {opp.work_mode && <span className="badge">{opp.work_mode}</span>}
                        {opp.closed_at && <span className="badge badge-danger">Closed</span>}
                      </div>
                    </div>
                    <div className="item-actions">
                      <Link to={`/opportunities/${opp.id}`} className="btn btn-secondary">
                        Details &amp; AI Fit
                      </Link>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        disabled={saveMutation.isPending}
                        onClick={() => saveMutation.mutate({ id: opp.id, isSaved })}
                      >
                        {isSaved ? "Unsave" : "Save"}
                      </button>
                      <a
                        href={opp.application_url}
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
