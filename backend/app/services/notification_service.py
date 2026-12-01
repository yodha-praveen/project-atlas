from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import secrets

from sqlalchemy.orm import Session

from app.models.notification_preference import NotificationPreference
from app.models.user import User
from app.repositories.application_repository import list_applications
from app.repositories.notification_repository import (
    create_preference,
    get_preference_by_unsubscribe_token,
    get_preference_by_user_id,
    list_opted_in_preferences,
    save_preference,
)
from app.repositories.opportunity_repository import (
    get_opportunity_by_id,
    list_all_opportunities,
)
from app.repositories.profile_repository import get_profile_by_user_id
from app.schemas.notification import NotificationPreferenceUpdate
from app.services.matching_service import score_opportunity
from app.services.notification_sender import (
    NotificationDeliveryError,
    NotificationSender,
)


class UnsubscribeTokenNotFoundError(Exception):
    pass


@dataclass
class DigestItem:
    title: str
    detail: str


@dataclass
class UserDigest:
    deadlines: list[DigestItem]
    followups: list[DigestItem]
    top_matches: list[DigestItem]

    @property
    def is_empty(self) -> bool:
        return not (self.deadlines or self.followups or self.top_matches)


@dataclass
class NotificationRunSummary:
    users_checked: int = 0
    emails_sent: int = 0
    discord_sent: int = 0
    skipped_empty: int = 0
    errors: int = 0


def get_or_create_preferences(
    db: Session,
    user_id: int,
) -> NotificationPreference:
    pref = get_preference_by_user_id(db, user_id)
    if pref is None:
        pref = create_preference(
            db,
            user_id=user_id,
            unsubscribe_token=secrets.token_urlsafe(32),
        )
    return pref


def update_preferences(
    db: Session,
    user_id: int,
    data: NotificationPreferenceUpdate,
) -> NotificationPreference:
    pref = get_or_create_preferences(db, user_id)
    pref.email_enabled = data.email_enabled
    pref.discord_webhook_url = data.discord_webhook_url
    pref.digest_enabled = data.digest_enabled
    pref.deadline_days = data.deadline_days
    pref.followup_days = data.followup_days
    return save_preference(db, pref)


def unsubscribe_by_token(db: Session, token: str) -> None:
    pref = get_preference_by_unsubscribe_token(db, token)
    if pref is None:
        raise UnsubscribeTokenNotFoundError
    pref.email_enabled = False
    pref.digest_enabled = False
    save_preference(db, pref)


def build_user_digest(
    db: Session,
    user: User,
    pref: NotificationPreference,
    now: datetime | None = None,
) -> UserDigest:
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    today = now.date()
    deadline_cutoff = today + timedelta(days=pref.deadline_days)
    followup_cutoff = now - timedelta(days=pref.followup_days)

    applications, _ = list_applications(db, user.id, limit=100, offset=0)
    deadlines: list[DigestItem] = []
    followups: list[DigestItem] = []

    for app in applications:
        opp = get_opportunity_by_id(db, app.opportunity_id)
        opp_label = f"{opp.title} @ {opp.company_name}" if opp else f"Opportunity #{app.opportunity_id}"

        if app.status == "planned" and app.deadline is not None and app.deadline <= deadline_cutoff:
            deadlines.append(DigestItem(opp_label, f"due {app.deadline.isoformat()}"))

        if app.status in ("applied", "interviewing") and app.updated_at <= followup_cutoff:
            followups.append(
                DigestItem(opp_label, f"last updated {app.updated_at.date().isoformat()} ({app.status})")
            )

    top_matches: list[DigestItem] = []
    profile = get_profile_by_user_id(db, user.id)
    if profile is not None:
        scored = []
        for opp in list_all_opportunities(db):
            result = score_opportunity(profile, opp)
            if result.is_relevant:
                scored.append((result.score, opp))
        scored.sort(key=lambda pair: (-pair[0], -pair[1].id))
        for score, opp in scored[:5]:
            top_matches.append(
                DigestItem(f"{opp.title} @ {opp.company_name}", f"score {score}/100")
            )

    return UserDigest(
        deadlines=deadlines,
        followups=followups,
        top_matches=top_matches,
    )


def format_digest_text(
    user: User,
    digest: UserDigest,
    unsubscribe_token: str,
) -> str:
    lines = [f"Project Atlas Digest for {user.full_name}", ""]

    if digest.deadlines:
        lines.append("Upcoming Deadlines:")
        for item in digest.deadlines:
            lines.append(f"- {item.title} ({item.detail})")
        lines.append("")

    if digest.followups:
        lines.append("Follow-up Reminders:")
        for item in digest.followups:
            lines.append(f"- {item.title} ({item.detail})")
        lines.append("")

    if digest.top_matches:
        lines.append("Top Matching Opportunities:")
        for item in digest.top_matches:
            lines.append(f"- {item.title} ({item.detail})")
        lines.append("")

    lines.append(f"Unsubscribe: /api/v1/notifications/unsubscribe?token={unsubscribe_token}")
    return "\n".join(lines).strip()


def send_due_notifications(
    db: Session,
    sender: NotificationSender,
    *,
    dry_run: bool = False,
    now: datetime | None = None,
) -> NotificationRunSummary:
    summary = NotificationRunSummary()
    for pref, user in list_opted_in_preferences(db):
        summary.users_checked += 1
        digest = build_user_digest(db, user, pref, now=now)
        if digest.is_empty:
            summary.skipped_empty += 1
            continue

        body = format_digest_text(user, digest, pref.unsubscribe_token)
        if dry_run:
            if pref.email_enabled:
                summary.emails_sent += 1
            if pref.discord_webhook_url:
                summary.discord_sent += 1
            continue

        if pref.email_enabled:
            try:
                sender.send_email(user.email, "Project Atlas Career Digest", body)
                summary.emails_sent += 1
            except NotificationDeliveryError:
                summary.errors += 1

        if pref.discord_webhook_url:
            try:
                sender.send_discord(pref.discord_webhook_url, body)
                summary.discord_sent += 1
            except NotificationDeliveryError:
                summary.errors += 1

    return summary
