import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";
import type { ApplicationResponse, ApplicationStatus } from "../api/types";

const STATUSES: ApplicationStatus[] = [
  "planned",
  "applied",
  "interviewing",
  "offer",
  "rejected",
  "withdrawn",
];

function ApplicationRow({ app }: { app: ApplicationResponse }) {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<ApplicationStatus>(app.status);
  const [deadline, setDeadline] = useState(app.deadline ?? "");
  const [appliedDate, setAppliedDate] = useState(app.applied_date ?? "");
  const [notes, setNotes] = useState(app.notes ?? "");

  const updateMutation = useMutation({
    mutationFn: () =>
      atlasApi.updateApplication(app.id, {
        status,
        deadline: deadline || null,
        applied_date: appliedDate || null,
        notes: notes.trim() || null,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["applications"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => atlasApi.deleteApplication(app.id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["applications"] });
    },
  });

  return (
    <div className="card stack">
      <div className="item-header">
        <div>
          <Link to={`/opportunities/${app.opportunity_id}`} className="item-title">
            {app.opportunity
              ? `${app.opportunity.title} · ${app.opportunity.company_name}`
              : `Opportunity #${app.opportunity_id}`}
          </Link>
          <div className="muted">
            Updated {new Date(app.updated_at).toLocaleString()}
          </div>
        </div>
        <div className="badges">
          <span className="badge">{app.status}</span>
          {app.opportunity?.closed_at && (
            <span className="badge badge-danger">Closed</span>
          )}
        </div>
      </div>

      <div className="row-3">
        <label className="field">
          <span>Status</span>
          <select
            value={status}
            onChange={(e) => setStatus(e.target.value as ApplicationStatus)}
          >
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Deadline</span>
          <input
            type="date"
            value={deadline}
            onChange={(e) => setDeadline(e.target.value)}
          />
        </label>
        <label className="field">
          <span>Applied date</span>
          <input
            type="date"
            value={appliedDate}
            onChange={(e) => setAppliedDate(e.target.value)}
          />
        </label>
      </div>

      <label className="field">
        <span>Notes</span>
        <textarea
          rows={2}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder="Referral, prep notes, follow-up date..."
        />
      </label>

      {updateMutation.error && (
        <div className="alert-error">
          {updateMutation.error instanceof ApiError
            ? updateMutation.error.detail
            : "Update failed"}
        </div>
      )}

      <div className="item-actions">
        <button
          type="button"
          className="btn btn-primary"
          disabled={updateMutation.isPending}
          onClick={() => updateMutation.mutate()}
        >
          {updateMutation.isPending ? "Saving..." : "Save Changes"}
        </button>
        <button
          type="button"
          className="btn btn-secondary"
          disabled={deleteMutation.isPending}
          onClick={() => deleteMutation.mutate()}
        >
          Delete
        </button>
      </div>
    </div>
  );
}

export function ApplicationsPage() {
  const [statusFilter, setStatusFilter] = useState<ApplicationStatus | "">("");

  const { data, isLoading, error } = useQuery({
    queryKey: ["applications", { statusFilter }],
    queryFn: () =>
      atlasApi.listApplications({
        limit: 50,
        offset: 0,
        status: statusFilter,
      }),
  });

  return (
    <div className="stack">
      <div className="card">
        <h1>Applications</h1>
        <div className="filters-row">
          <select
            value={statusFilter}
            onChange={(e) =>
              setStatusFilter(e.target.value as ApplicationStatus | "")
            }
          >
            <option value="">All stages</option>
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>
      </div>

      {isLoading && <div className="page-loading">Loading applications...</div>}
      {error && (
        <div className="alert-error">
          {error instanceof ApiError ? error.detail : "Failed to load applications"}
        </div>
      )}

      {data && data.items.length === 0 ? (
        <div className="card muted">
          No applications tracked yet. Open an opportunity and click{" "}
          <strong>Plan to Apply</strong>.
        </div>
      ) : (
        <div className="stack">
          {data?.items.map((app) => (
            <ApplicationRow key={app.id} app={app} />
          ))}
        </div>
      )}
    </div>
  );
}
