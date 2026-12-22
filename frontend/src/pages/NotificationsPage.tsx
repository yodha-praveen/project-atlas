import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
import { ApiError } from "../api/client";
import { COUNTRY_FILTER_OPTIONS } from "../data/profileOptions";
import type {
  DigestFrequency,
  NotificationPreferenceResponse,
} from "../api/types";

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
  const [frequency, setFrequency] = useState<DigestFrequency>(
    initial.frequency ?? "daily",
  );
  const [minMatchScore, setMinMatchScore] = useState(
    String(initial.min_match_score ?? 60),
  );
  const [includeDeadlines, setIncludeDeadlines] = useState(
    initial.include_deadlines ?? true,
  );
  const [includeFollowups, setIncludeFollowups] = useState(
    initial.include_followups ?? true,
  );
  const [includeMatches, setIncludeMatches] = useState(
    initial.include_matches ?? true,
  );
  const [preferredCountry, setPreferredCountry] = useState(
    initial.preferred_country ?? "",
  );
  const [savedNotice, setSavedNotice] = useState(false);
  const [testNotice, setTestNotice] = useState<string | null>(null);

  const { data: feed, isLoading: feedLoading } = useQuery({
    queryKey: ["notification-feed"],
    queryFn: () => atlasApi.getNotificationFeed(),
  });

  const mutation = useMutation({
    mutationFn: () =>
      atlasApi.updateNotificationPreferences({
        digest_enabled: digestEnabled,
        email_enabled: emailEnabled,
        discord_webhook_url: discordWebhookUrl.trim() || null,
        deadline_days: Number(deadlineDays) || 3,
        followup_days: Number(followupDays) || 7,
        frequency,
        min_match_score: Math.min(100, Math.max(0, Number(minMatchScore) || 60)),
        include_deadlines: includeDeadlines,
        include_followups: includeFollowups,
        include_matches: includeMatches,
        preferred_country: preferredCountry.trim() || null,
      }),
    onSuccess: (updated) => {
      queryClient.setQueryData(["notification-preferences"], updated);
      queryClient.invalidateQueries({ queryKey: ["notification-feed"] });
      setSavedNotice(true);
    },
  });

  const testMutation = useMutation({
    mutationFn: () => atlasApi.sendTestNotification(),
    onSuccess: (res) => {
      setTestNotice(res.detail);
    },
  });

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSavedNotice(false);
    setTestNotice(null);
    mutation.mutate();
  }

  return (
    <div className="stack">
      <div className="card stack">
        <div className="item-header">
          <div>
            <h1 style={{ margin: 0 }}>Notification Center</h1>
            <p className="muted" style={{ margin: "0.25rem 0 0" }}>
              Live alerts for upcoming deadlines, follow-up reminders, and top
              matching roles.
            </p>
          </div>
          {feed && (
            <span className="badge badge-accent">
              {feed.total_count} Active Alerts
            </span>
          )}
        </div>

        {feedLoading && <div className="muted">Loading live alerts...</div>}

        {feed && feed.total_count === 0 && (
          <div className="muted">
            You are all caught up! No urgent deadlines, follow-ups, or new
            alerts matching your current thresholds.
          </div>
        )}

        {feed && feed.deadlines.length > 0 && (
          <div className="stack" style={{ gap: "0.45rem" }}>
            <strong style={{ color: "#fbbf24" }}>
              Upcoming Deadlines ({feed.deadlines.length})
            </strong>
            {feed.deadlines.map((item, idx) => (
              <div
                key={`dl-${idx}`}
                className="item-header"
                style={{
                  padding: "0.65rem 0.85rem",
                  borderRadius: "10px",
                  background: "rgba(30, 41, 59, 0.55)",
                  border: "1px solid rgba(251, 191, 36, 0.25)",
                }}
              >
                <div>
                  <div style={{ fontWeight: 600 }}>{item.title}</div>
                  <div className="muted" style={{ fontSize: "0.84rem" }}>
                    {item.detail}
                  </div>
                </div>
                <Link to="/applications" className="btn btn-secondary">
                  View Pipeline
                </Link>
              </div>
            ))}
          </div>
        )}

        {feed && feed.followups.length > 0 && (
          <div className="stack" style={{ gap: "0.45rem" }}>
            <strong style={{ color: "#38bdf8" }}>
              Follow-Up Reminders ({feed.followups.length})
            </strong>
            {feed.followups.map((item, idx) => (
              <div
                key={`fu-${idx}`}
                className="item-header"
                style={{
                  padding: "0.65rem 0.85rem",
                  borderRadius: "10px",
                  background: "rgba(30, 41, 59, 0.55)",
                  border: "1px solid rgba(56, 189, 248, 0.25)",
                }}
              >
                <div>
                  <div style={{ fontWeight: 600 }}>{item.title}</div>
                  <div className="muted" style={{ fontSize: "0.84rem" }}>
                    {item.detail}
                  </div>
                </div>
                <Link to="/applications" className="btn btn-secondary">
                  Follow Up
                </Link>
              </div>
            ))}
          </div>
        )}

        {feed && feed.top_matches.length > 0 && (
          <div className="stack" style={{ gap: "0.45rem" }}>
            <strong style={{ color: "#34d399" }}>
              Top Matching Opportunities ({feed.top_matches.length})
            </strong>
            {feed.top_matches.map((item, idx) => (
              <div
                key={`match-${idx}`}
                className="item-header"
                style={{
                  padding: "0.65rem 0.85rem",
                  borderRadius: "10px",
                  background: "rgba(30, 41, 59, 0.55)",
                  border: "1px solid rgba(52, 211, 153, 0.25)",
                }}
              >
                <div>
                  <div style={{ fontWeight: 600 }}>{item.title}</div>
                  <div className="muted" style={{ fontSize: "0.84rem" }}>
                    {item.detail}
                  </div>
                </div>
                {item.opportunity_id ? (
                  <Link
                    to={`/opportunities/${item.opportunity_id}`}
                    className="btn btn-secondary"
                  >
                    Open Role
                  </Link>
                ) : (
                  <Link to="/recommendations" className="btn btn-secondary">
                    Explore
                  </Link>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="card stack">
        <h2 style={{ margin: 0 }}>Digest &amp; Channel Preferences</h2>
        <p className="muted" style={{ margin: 0 }}>
          Control how often KinetRole sends automated Email &amp; Discord
          digests and what alerts to include.
        </p>

        {mutation.error && (
          <div className="alert-error">
            {mutation.error instanceof ApiError
              ? mutation.error.detail
              : "Could not save preferences"}
          </div>
        )}
        {testMutation.error && (
          <div className="alert-error">
            {testMutation.error instanceof ApiError
              ? testMutation.error.detail
              : "Failed to send test digest"}
          </div>
        )}
        {savedNotice && (
          <div className="alert-success">Notification preferences saved!</div>
        )}
        {testNotice && <div className="alert-success">{testNotice}</div>}

        <form onSubmit={handleSubmit} className="stack">
          <div className="badges">
            <label className="checkbox-inline">
              <input
                type="checkbox"
                checked={digestEnabled}
                onChange={(e) => setDigestEnabled(e.target.checked)}
              />
              Enable automated career digest
            </label>
            <label className="checkbox-inline">
              <input
                type="checkbox"
                checked={emailEnabled}
                onChange={(e) => setEmailEnabled(e.target.checked)}
              />
              Send to my email
            </label>
          </div>

          <div className="badges">
            <label className="checkbox-inline">
              <input
                type="checkbox"
                checked={includeDeadlines}
                onChange={(e) => setIncludeDeadlines(e.target.checked)}
              />
              Include deadlines
            </label>
            <label className="checkbox-inline">
              <input
                type="checkbox"
                checked={includeFollowups}
                onChange={(e) => setIncludeFollowups(e.target.checked)}
              />
              Include follow-ups
            </label>
            <label className="checkbox-inline">
              <input
                type="checkbox"
                checked={includeMatches}
                onChange={(e) => setIncludeMatches(e.target.checked)}
              />
              Include top role matches
            </label>
          </div>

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
              <span>Digest frequency</span>
              <select
                value={frequency}
                onChange={(e) =>
                  setFrequency(e.target.value as DigestFrequency)
                }
              >
                <option value="daily">Daily</option>
                <option value="every_3_days">Every 3 days</option>
                <option value="weekly">Weekly</option>
              </select>
            </label>
            <label className="field">
              <span>Minimum match score for role alerts (0–100)</span>
              <input
                type="number"
                min={0}
                max={100}
                value={minMatchScore}
                onChange={(e) => setMinMatchScore(e.target.value)}
              />
            </label>
          </div>

          <label className="field">
            <span>Country filter for role alerts</span>
            <select
              value={preferredCountry}
              onChange={(e) => setPreferredCountry(e.target.value)}
            >
              <option value="">All countries</option>
              {COUNTRY_FILTER_OPTIONS.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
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

          <div className="item-actions">
            <button
              type="submit"
              className="btn btn-primary"
              disabled={mutation.isPending}
            >
              {mutation.isPending ? "Saving..." : "Save Preferences"}
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={testMutation.isPending}
              onClick={() => {
                setTestNotice(null);
                testMutation.mutate();
              }}
            >
              {testMutation.isPending
                ? "Sending test..."
                : "Send Test Digest Now"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function NotificationsPage() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["notification-preferences"],
    queryFn: () => atlasApi.getNotificationPreferences(),
  });

  if (isLoading) {
    return <div className="page-loading">Loading notification preferences...</div>;
  }

  if (error) {
    return (
      <div className="alert-error">
        {error instanceof ApiError
          ? error.detail
          : "Failed to load notification preferences"}
      </div>
    );
  }

  if (!data) {
    return null;
  }

  return <NotificationsForm initial={data} />;
}
