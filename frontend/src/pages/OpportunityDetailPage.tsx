import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";
import type { AnalysisResponse } from "../api/types";

export function OpportunityDetailPage() {
  const { id } = useParams();
  const opportunityId = Number(id);
  const queryClient = useQueryClient();
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);
  const [trackNotice, setTrackNotice] = useState<string | null>(null);

  const { data: opp, isLoading, error } = useQuery({
    queryKey: ["opportunity", opportunityId],
    queryFn: () => atlasApi.getOpportunity(opportunityId),
    enabled: Number.isFinite(opportunityId) && opportunityId > 0,
  });

  const analyzeMutation = useMutation({
    mutationFn: () => atlasApi.analyzeOpportunity(opportunityId),
    onSuccess: (result) => setAnalysis(result),
  });

  const saveMutation = useMutation({
    mutationFn: () => atlasApi.saveOpportunity(opportunityId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["saved"] });
      setTrackNotice("Saved to your bookmarks.");
    },
  });

  const trackMutation = useMutation({
    mutationFn: () =>
      atlasApi.createApplication({
        opportunity_id: opportunityId,
        status: "planned",
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["applications"] });
      setTrackNotice("Added to Applications as 'planned'.");
    },
  });

  if (isLoading) return <div className="page-loading">Loading opportunity...</div>;
  if (error || !opp) {
    return (
      <div className="alert-error">
        {error instanceof ApiError ? error.detail : "Opportunity not found"}
      </div>
    );
  }

  return (
    <div className="stack">
      <div>
        <Link to="/opportunities">&larr; Back to Opportunities</Link>
      </div>

      <div className="card stack">
        <div className="item-header">
          <div>
            <h1>{opp.title}</h1>
            <div className="muted">
              {opp.company_name}
              {opp.location ? ` · ${opp.location}` : ""}
              {opp.posted_date ? ` · Posted ${opp.posted_date}` : ""}
            </div>
          </div>
          <div className="badges">
            <span className="badge">{opp.opportunity_type}</span>
            {opp.work_mode && <span className="badge">{opp.work_mode}</span>}
            {opp.closed_at && <span className="badge badge-danger">Closed</span>}
          </div>
        </div>

        <div className="item-actions">
          <a
            href={opp.application_url}
            target="_blank"
            rel="noreferrer"
            className="btn btn-primary"
          >
            Apply Externally
          </a>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={saveMutation.isPending}
            onClick={() => saveMutation.mutate()}
          >
            Save
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={trackMutation.isPending}
            onClick={() => trackMutation.mutate()}
          >
            Plan to Apply
          </button>
          <button
            type="button"
            className="btn btn-primary"
            disabled={analyzeMutation.isPending}
            onClick={() => analyzeMutation.mutate()}
          >
            {analyzeMutation.isPending ? "Analyzing..." : "Explain My Fit"}
          </button>
        </div>

        {trackNotice && <div className="alert-success">{trackNotice}</div>}
        {trackMutation.error && (
          <div className="alert-error">
            {trackMutation.error instanceof ApiError
              ? trackMutation.error.detail
              : "Could not track application"}
          </div>
        )}

        <div>
          <h3>Description</h3>
          <p className="pre-wrap">{opp.description || "No description provided."}</p>
        </div>
      </div>

      {analyzeMutation.error && (
        <div className="alert-error">
          {analyzeMutation.error instanceof ApiError ? (
            <>
              {analyzeMutation.error.detail}
              {analyzeMutation.error.status === 404 && (
                <>
                  {" "}
                  <Link to="/profile">Set up your profile first</Link>.
                </>
              )}
            </>
          ) : (
            "AI analysis failed"
          )}
        </div>
      )}

      {analysis && (
        <div className="card stack">
          <div className="item-header">
            <h2>AI Fit Analysis</h2>
            <span className="badge">
              {analysis.cached ? "Cached" : "Fresh"}
            </span>
          </div>
          <p>{analysis.analysis.summary}</p>
          <div className="row-3">
            <div>
              <h4>Strengths</h4>
              <ul>
                {analysis.analysis.strengths.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
            <div>
              <h4>Gaps</h4>
              <ul>
                {analysis.analysis.gaps.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
            <div>
              <h4>Tailoring Tips</h4>
              <ul>
                {analysis.analysis.tailoring_tips.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
