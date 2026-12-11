import { useState } from "react";
import { Navigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";
import type { FeedSyncRunResponse } from "../api/types";
import { useAuth } from "../auth/useAuth";

function statusBadgeClass(status: string): string {
  if (status === "completed") return "badge badge-success";
  if (status === "partial") return "badge badge-warning";
  if (status === "failed") return "badge badge-danger";
  return "badge";
}

export function AdminPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [syncMessage, setSyncMessage] = useState<string | null>(null);
  const [syncError, setSyncError] = useState<string | null>(null);

  const isAdmin = Boolean(user?.is_admin);

  const { data, isLoading, error } = useQuery({
    queryKey: ["admin-overview"],
    queryFn: () => atlasApi.getAdminOverview(),
    enabled: isAdmin,
    refetchInterval: (query) => {
      const runs = query.state.data?.recent_sync_runs ?? [];
      return runs.some((r) => r.status === "running") ? 4000 : false;
    },
  });

  const syncMutation = useMutation({
    mutationFn: () => atlasApi.triggerAdminSync("india-core"),
    onSuccess: (run: FeedSyncRunResponse) => {
      setSyncError(null);
      setSyncMessage(
        `Feed sync #${run.id} started (${run.sources_total} boards). Updating status automatically...`,
      );
      queryClient.invalidateQueries({ queryKey: ["admin-overview"] });
    },
    onError: (err) => {
      setSyncMessage(null);
      setSyncError(
        err instanceof ApiError ? err.detail : "Could not start feed sync.",
      );
    },
  });

  if (!isAdmin) {
    return <Navigate to="/recommendations" replace />;
  }

  if (isLoading) {
    return <div className="page-loading">Loading admin health dashboard...</div>;
  }

  if (error || !data) {
    return (
      <div className="alert-error">
        {error instanceof ApiError
          ? error.detail
          : "Failed to load admin overview."}
      </div>
    );
  }

  const isSyncRunning = data.recent_sync_runs.some((r) => r.status === "running");

  return (
    <div className="stack">
      <div className="card item-header">
        <div>
          <h1 style={{ margin: 0 }}>Admin Health &amp; Feed Sync</h1>
          <p className="muted" style={{ margin: "0.25rem 0 0" }}>
            Auto-sync:{" "}
            <strong>
              {data.auto_sync_enabled
                ? `Enabled (every ${data.auto_sync_interval_hours}h)`
                : "Disabled"}
            </strong>
          </p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          disabled={isSyncRunning || syncMutation.isPending}
          onClick={() => syncMutation.mutate()}
        >
          {isSyncRunning
            ? "Sync Running..."
            : syncMutation.isPending
              ? "Starting Sync..."
              : "Sync Feeds Now"}
        </button>
      </div>

      {syncMessage && <div className="alert-info">{syncMessage}</div>}
      {syncError && <div className="alert-error">{syncError}</div>}

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
          gap: "1rem",
        }}
      >
        <div className="card">
          <div className="muted">Users</div>
          <div style={{ fontSize: "1.6rem", fontWeight: 700 }}>{data.total_users}</div>
          <div className="muted">{data.verified_users} verified</div>
        </div>
        <div className="card">
          <div className="muted">Active Jobs</div>
          <div style={{ fontSize: "1.6rem", fontWeight: 700 }}>
            {data.active_opportunities}
          </div>
          <div className="muted">
            {data.stale_opportunities} stale (45d+) · {data.closed_opportunities} closed
          </div>
        </div>
        <div className="card">
          <div className="muted">Startups</div>
          <div style={{ fontSize: "1.6rem", fontWeight: 700 }}>{data.total_startups}</div>
          <div className="muted">{data.hiring_startups} actively hiring</div>
        </div>
        <div className="card">
          <div className="muted">Applications</div>
          <div style={{ fontSize: "1.6rem", fontWeight: 700 }}>
            {data.total_applications}
          </div>
          <div className="muted">{data.total_opportunities} total roles tracked</div>
        </div>
      </div>

      <div className="card stack">
        <h2 style={{ margin: 0 }}>Recent Feed Sync Runs</h2>
        {data.recent_sync_runs.length === 0 ? (
          <p className="muted">
            No sync runs recorded yet. Click &ldquo;Sync Feeds Now&rdquo; to run your
            first board sync.
          </p>
        ) : (
          <div className="stack">
            {data.recent_sync_runs.map((run) => (
              <div
                key={run.id}
                style={{
                  border: "1px solid var(--border, #e5e7eb)",
                  borderRadius: "8px",
                  padding: "0.75rem 1rem",
                }}
              >
                <div className="item-header">
                  <div>
                    <strong>
                      Run #{run.id} · {run.preset} ({run.trigger})
                    </strong>
                    <div className="muted">
                      Started {new Date(run.started_at).toLocaleString()}
                      {run.finished_at
                        ? ` · Finished ${new Date(run.finished_at).toLocaleString()}`
                        : ""}
                    </div>
                  </div>
                  <span className={statusBadgeClass(run.status)}>{run.status}</span>
                </div>
                <div className="muted" style={{ marginTop: "0.5rem" }}>
                  Boards: {run.sources_succeeded}/{run.sources_total} succeeded (
                  {run.sources_failed} failed) · Fetched: {run.fetched} · Created:{" "}
                  {run.created} · Duplicates: {run.duplicates} · Closed: {run.closed}
                </div>
                {run.failed_sources.length > 0 && (
                  <details style={{ marginTop: "0.5rem" }}>
                    <summary style={{ cursor: "pointer" }}>
                      View {run.failed_sources.length} failed board(s)
                    </summary>
                    <ul style={{ margin: "0.5rem 0 0", paddingLeft: "1.25rem" }}>
                      {run.failed_sources.map((fail, idx) => (
                        <li key={`${fail.provider}-${fail.board}-${idx}`}>
                          <strong>{fail.company_name}</strong> ({fail.provider}/{fail.board}
                          ): {fail.error}
                        </li>
                      ))}
                    </ul>
                  </details>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
