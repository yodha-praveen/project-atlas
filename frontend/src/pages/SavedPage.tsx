import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";

const PAGE_SIZE = 20;

export function SavedPage() {
  const queryClient = useQueryClient();
  const [offset, setOffset] = useState(0);

  const { data, isLoading, error } = useQuery({
    queryKey: ["saved", { offset }],
    queryFn: () => atlasApi.listSaved({ limit: PAGE_SIZE, offset }),
  });

  const unsaveMutation = useMutation({
    mutationFn: (opportunityId: number) => atlasApi.unsaveOpportunity(opportunityId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["saved"] });
    },
  });

  if (isLoading) return <div className="page-loading">Loading saved opportunities...</div>;
  if (error) {
    return (
      <div className="alert-error">
        {error instanceof ApiError ? error.detail : "Failed to load saved list"}
      </div>
    );
  }

  return (
    <div className="stack">
      <div className="card">
        <h1>Saved Opportunities</h1>
        <p className="muted">{data?.total ?? 0} saved postings</p>
      </div>

      {data && data.items.length === 0 ? (
        <div className="card muted">
          No saved opportunities yet. Browse{" "}
          <Link to="/opportunities">Opportunities</Link> to save postings.
        </div>
      ) : (
        <div className="stack">
          {data?.items.map(({ saved_at, opportunity }) => (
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
                    {opportunity.company_name} · Saved{" "}
                    {new Date(saved_at).toLocaleDateString()}
                  </div>
                </div>
                <div className="badges">
                  <span className="badge">{opportunity.opportunity_type}</span>
                  {opportunity.closed_at && (
                    <span className="badge badge-danger">Closed</span>
                  )}
                </div>
              </div>
              <div className="item-actions">
                <Link
                  to={`/opportunities/${opportunity.id}`}
                  className="btn btn-secondary"
                >
                  Details &amp; AI Fit
                </Link>
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={unsaveMutation.isPending}
                  onClick={() => unsaveMutation.mutate(opportunity.id)}
                >
                  Unsave
                </button>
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
          ))}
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
