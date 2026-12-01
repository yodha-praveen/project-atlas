import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";
import type { NotificationPreferenceResponse } from "../api/types";

function NotificationsForm({
  initial,
}: {
  initial: NotificationPreferenceResponse;
}) {
  const queryClient = useQueryClient();
  const [digestEnabled, setDigestEnabled] = useState(initial.digest_enabled);
  const [emailEnabled, setEmailEnabled] = useState(initial.email_enabled);
  const [discordWebhookUrl, setDiscordWebhookUrl] = useState(
    initial.discord_webhook_url ?? "",
  );
  const [deadlineDays, setDeadlineDays] = useState(String(initial.deadline_days));
  const [followupDays, setFollowupDays] = useState(String(initial.followup_days));
  const [savedNotice, setSavedNotice] = useState(false);

  const mutation = useMutation({
    mutationFn: () =>
      atlasApi.updateNotificationPreferences({
        digest_enabled: digestEnabled,
        email_enabled: emailEnabled,
        discord_webhook_url: discordWebhookUrl.trim() || null,
        deadline_days: Number(deadlineDays) || 3,
        followup_days: Number(followupDays) || 7,
      }),
    onSuccess: (updated) => {
      queryClient.setQueryData(["notification-preferences"], updated);
      setSavedNotice(true);
    },
  });

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSavedNotice(false);
    mutation.mutate();
  }

  return (
    <div className="card">
      <h1>Notification Preferences</h1>
      <p className="muted">
        Opt in to receive digests for upcoming deadlines, follow-up reminders,
        and top matching opportunities.
      </p>
      {mutation.error && (
        <div className="alert-error">
          {mutation.error instanceof ApiError
            ? mutation.error.detail
            : "Could not save preferences"}
        </div>
      )}
      {savedNotice && (
        <div className="alert-success">Notification preferences saved!</div>
      )}
      <form onSubmit={handleSubmit} className="stack">
        <label className="checkbox-inline">
          <input
            type="checkbox"
            checked={digestEnabled}
            onChange={(e) => setDigestEnabled(e.target.checked)}
          />
          Enable career digest
        </label>
        <label className="checkbox-inline">
          <input
            type="checkbox"
            checked={emailEnabled}
            onChange={(e) => setEmailEnabled(e.target.checked)}
          />
          Send digests to my email
        </label>
        <label className="field">
          <span>Discord webhook URL (optional, must start with https://)</span>
          <input
            type="url"
            value={discordWebhookUrl}
            onChange={(e) => setDiscordWebhookUrl(e.target.value)}
            placeholder="https://discord.com/api/webhooks/..."
          />
        </label>
        <div className="row-2">
          <label className="field">
            <span>Deadline reminder window (days)</span>
            <input
              type="number"
              min={1}
              max={30}
              value={deadlineDays}
              onChange={(e) => setDeadlineDays(e.target.value)}
            />
          </label>
          <label className="field">
            <span>Follow-up reminder after (days)</span>
            <input
              type="number"
              min={1}
              max={90}
              value={followupDays}
              onChange={(e) => setFollowupDays(e.target.value)}
            />
          </label>
        </div>
        <div>
          <button
            type="submit"
            className="btn btn-primary"
            disabled={mutation.isPending}
          >
            {mutation.isPending ? "Saving..." : "Save Preferences"}
          </button>
        </div>
      </form>
    </div>
  );
}

export function NotificationsPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["notification-preferences"],
    queryFn: atlasApi.getNotificationPreferences,
  });

  if (isLoading) return <div className="page-loading">Loading preferences...</div>;
  if (error || !data) {
    return (
      <div className="alert-error">
        {error instanceof ApiError ? error.detail : "Failed to load preferences"}
      </div>
    );
  }

  return <NotificationsForm key={JSON.stringify(data)} initial={data} />;
}
