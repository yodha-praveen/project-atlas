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

const KANBAN_COLUMNS: {
  key: string;
  label: string;
  targetStatus: ApplicationStatus;
  statuses: ApplicationStatus[];
}[] = [
  { key: "planned", label: "Planned", targetStatus: "planned", statuses: ["planned"] },
  { key: "applied", label: "Applied", targetStatus: "applied", statuses: ["applied"] },
  {
    key: "interviewing",
    label: "Interviewing",
    targetStatus: "interviewing",
    statuses: ["interviewing"],
  },
  { key: "offer", label: "Offer", targetStatus: "offer", statuses: ["offer"] },
  {
    key: "closed",
    label: "Rejected / Withdrawn",
    targetStatus: "rejected",
    statuses: ["rejected", "withdrawn"],
  },
];

function formatDeadlineCountdown(deadline: string | null): {
  label: string;
  tone: "danger" | "warn" | "neutral";
} | null {
  if (!deadline) return null;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const target = new Date(`${deadline}T00:00:00`);
  const diffDays = Math.round((target.getTime() - today.getTime()) / 86_400_000);

  if (diffDays < 0) {
    return { label: `Overdue ${Math.abs(diffDays)}d`, tone: "danger" };
  }
  if (diffDays === 0) {
    return { label: "Due today", tone: "danger" };
  }
  if (diffDays <= 3) {
    return { label: `Closes in ${diffDays}d`, tone: "warn" };
  }
  return { label: `Due ${deadline}`, tone: "neutral" };
}

function ApplicationRow({ app }: { app: ApplicationResponse }) {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<ApplicationStatus>(app.status);
  const [deadline, setDeadline] = useState(app.deadline ?? "");
  const [appliedDate, setAppliedDate] = useState(app.applied_date ?? "");
  const [referralContact, setReferralContact] = useState(
    app.referral_contact ?? "",
  );
  const [nextStep, setNextStep] = useState(app.next_step ?? "");
  const [notes, setNotes] = useState(app.notes ?? "");

  const updateMutation = useMutation({
    mutationFn: () =>
      atlasApi.updateApplication(app.id, {
        status,
        deadline: deadline || null,
        applied_date: appliedDate || null,
        referral_contact: referralContact.trim() || null,
        next_step: nextStep.trim() || null,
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

  const countdown = formatDeadlineCountdown(app.deadline);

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
          {countdown && (
            <span
              className={`badge ${
                countdown.tone === "danger"
                  ? "badge-danger"
                  : countdown.tone === "warn"
                    ? "badge-warn"
                    : ""
              }`}
            >
              {countdown.label}
            </span>
          )}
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

      <div className="row-2">
        <label className="field">
          <span>Referral / Recruiter Contact</span>
          <input
            value={referralContact}
            onChange={(e) => setReferralContact(e.target.value)}
            placeholder="e.g. Ananya (Alumni) · LinkedIn"
          />
        </label>
        <label className="field">
          <span>Next Step / Round</span>
          <input
            value={nextStep}
            onChange={(e) => setNextStep(e.target.value)}
            placeholder="e.g. OA due Dec 10 / Technical Round 1"
          />
        </label>
      </div>

      <label className="field">
        <span>Notes</span>
        <textarea
          rows={2}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder="Referral link, prep notes, follow-up date..."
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

function KanbanCard({
  app,
  onMoveStatus,
  onEdit,
}: {
  app: ApplicationResponse;
  onMoveStatus: (app: ApplicationResponse, nextStatus: ApplicationStatus) => void;
  onEdit: (app: ApplicationResponse) => void;
}) {
  const countdown = formatDeadlineCountdown(app.deadline);

  return (
    <div
      className="kanban-card"
      draggable
      onDragStart={(e) => {
        e.dataTransfer.setData("text/plain", String(app.id));
      }}
    >
      <div className="item-header">
        <Link to={`/opportunities/${app.opportunity_id}`} className="item-title">
          {app.opportunity ? app.opportunity.title : `Opportunity #${app.opportunity_id}`}
        </Link>
      </div>
      {app.opportunity && (
        <div className="muted" style={{ fontSize: "0.85rem" }}>
          {app.opportunity.company_name}
          {app.opportunity.location ? ` · ${app.opportunity.location}` : ""}
        </div>
      )}
      <div className="badges">
        {countdown && (
          <span
            className={`badge ${
              countdown.tone === "danger"
                ? "badge-danger"
                : countdown.tone === "warn"
                  ? "badge-warn"
                  : ""
            }`}
          >
            {countdown.label}
          </span>
        )}
        {app.opportunity?.closed_at && (
          <span className="badge badge-danger">Closed</span>
        )}
      </div>
      {app.referral_contact && (
        <div style={{ fontSize: "0.85rem" }}>
          <strong>Contact:</strong> {app.referral_contact}
        </div>
      )}
      {app.next_step && (
        <div style={{ fontSize: "0.85rem" }}>
          <strong>Next:</strong> {app.next_step}
        </div>
      )}
      {app.notes && (
        <div className="muted" style={{ fontSize: "0.82rem" }}>
          {app.notes.length > 90 ? `${app.notes.slice(0, 90)}...` : app.notes}
        </div>
      )}
      <div className="item-actions" style={{ marginTop: "0.25rem" }}>
        <select
          aria-label="Move stage"
          value={app.status}
          onChange={(e) => onMoveStatus(app, e.target.value as ApplicationStatus)}
          style={{ fontSize: "0.82rem", padding: "0.25rem 0.4rem" }}
        >
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
        <button
          type="button"
          className="btn btn-secondary"
          style={{ fontSize: "0.82rem", padding: "0.25rem 0.6rem" }}
          onClick={() => onEdit(app)}
        >
          Edit
        </button>
      </div>
    </div>
  );
}

export function ApplicationsPage() {
  const queryClient = useQueryClient();
  const [viewMode, setViewMode] = useState<"kanban" | "list">("kanban");
  const [statusFilter, setStatusFilter] = useState<ApplicationStatus | "">("");
  const [dragOverCol, setDragOverCol] = useState<string | null>(null);
  const [editingApp, setEditingApp] = useState<ApplicationResponse | null>(null);

  const { data, isLoading, error } = useQuery({
    queryKey: ["applications", { statusFilter: viewMode === "kanban" ? "" : statusFilter }],
    queryFn: () =>
      atlasApi.listApplications({
        limit: 100,
        offset: 0,
        status: viewMode === "kanban" ? "" : statusFilter,
      }),
  });

  const moveMutation = useMutation({
    mutationFn: ({
      app,
      nextStatus,
    }: {
      app: ApplicationResponse;
      nextStatus: ApplicationStatus;
    }) => {
      const today = new Date().toISOString().slice(0, 10);
      return atlasApi.updateApplication(app.id, {
        status: nextStatus,
        applied_date:
          nextStatus === "applied" && !app.applied_date
            ? today
            : app.applied_date,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["applications"] });
    },
  });

  const items = data?.items ?? [];

  return (
    <div className="stack">
      <div className="card">
        <div className="item-header">
          <div>
            <h1>Applications Pipeline</h1>
            <p className="muted">
              Drag cards across stages or track referrals, deadlines, and interview rounds.
            </p>
          </div>
          <div className="item-actions">
            <button
              type="button"
              className={`btn ${viewMode === "kanban" ? "btn-primary" : "btn-secondary"}`}
              onClick={() => setViewMode("kanban")}
            >
              Kanban Board
            </button>
            <button
              type="button"
              className={`btn ${viewMode === "list" ? "btn-primary" : "btn-secondary"}`}
              onClick={() => setViewMode("list")}
            >
              List View
            </button>
          </div>
        </div>

        {viewMode === "list" && (
          <div className="filters-row" style={{ marginTop: "0.75rem" }}>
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
        )}
      </div>

      {moveMutation.error && (
        <div className="alert-error">
          {moveMutation.error instanceof ApiError
            ? moveMutation.error.detail
            : "Could not move application stage"}
        </div>
      )}

      {editingApp && (
        <div className="stack">
          <div className="item-header">
            <h3>Edit Application Details</h3>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setEditingApp(null)}
            >
              Close Editor
            </button>
          </div>
          <ApplicationRow key={editingApp.id} app={editingApp} />
        </div>
      )}

      {isLoading && <div className="page-loading">Loading applications...</div>}
      {error && (
        <div className="alert-error">
          {error instanceof ApiError ? error.detail : "Failed to load applications"}
        </div>
      )}

      {data && items.length === 0 ? (
        <div className="card muted">
          No applications tracked yet. Open an opportunity and click{" "}
          <strong>Plan to Apply</strong>.
        </div>
      ) : viewMode === "kanban" ? (
        <div className="kanban-board">
          {KANBAN_COLUMNS.map((col) => {
            const colItems = items.filter((a) => col.statuses.includes(a.status));
            return (
              <div
                key={col.key}
                className={`kanban-column${dragOverCol === col.key ? " drag-over" : ""}`}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragOverCol(col.key);
                }}
                onDragLeave={() => setDragOverCol(null)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragOverCol(null);
                  const id = Number(e.dataTransfer.getData("text/plain"));
                  const dragged = items.find((a) => a.id === id);
                  if (dragged && !col.statuses.includes(dragged.status)) {
                    moveMutation.mutate({
                      app: dragged,
                      nextStatus: col.targetStatus,
                    });
                  }
                }}
              >
                <div className="kanban-column-header">
                  <span>{col.label}</span>
                  <span className="badge">{colItems.length}</span>
                </div>
                {colItems.length === 0 ? (
                  <div className="muted" style={{ fontSize: "0.85rem" }}>
                    Drop cards here
                  </div>
                ) : (
                  colItems.map((app) => (
                    <KanbanCard
                      key={app.id}
                      app={app}
                      onMoveStatus={(targetApp, nextStatus) =>
                        moveMutation.mutate({ app: targetApp, nextStatus })
                      }
                      onEdit={(targetApp) => setEditingApp(targetApp)}
                    />
                  ))
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <div className="stack">
          {items.map((app) => (
            <ApplicationRow key={app.id} app={app} />
          ))}
        </div>
      )}
    </div>
  );
}
