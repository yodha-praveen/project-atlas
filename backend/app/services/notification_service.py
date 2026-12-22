from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import html
import secrets

from sqlalchemy.orm import Session

from app.core.config import settings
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
from app.schemas.notification import (
    NotificationFeedItem,
    NotificationFeedResponse,
    NotificationPreferenceUpdate,
    NotificationTestResponse,
)
from app.services.matching_service import score_opportunity
from app.services.notification_sender import (
    NotificationDeliveryError,
    NotificationSender,
)
from app.utils.location_filter import location_matches_country


class UnsubscribeTokenNotFoundError(Exception):
    pass


@dataclass
class DigestItem:
    title: str
    detail: str
    opportunity_id: int | None = None
    application_id: int | None = None
    score: int | None = None
    url: str | None = None
    apply_url: str | None = None


@dataclass
class UserDigest:
    deadlines: list[DigestItem]
    followups: list[DigestItem]
    top_matches: list[DigestItem]
    cycled_reset: bool = False
    min_match_score: int = 60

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
    pref.frequency = data.frequency
    pref.min_match_score = data.min_match_score
    pref.include_deadlines = data.include_deadlines
    pref.include_followups = data.include_followups
    pref.include_matches = data.include_matches
    pref.preferred_country = data.preferred_country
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
    *,
    exclude_sent: bool = False,
) -> UserDigest:
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    today = now.date()
    deadline_cutoff = today + timedelta(days=pref.deadline_days)
    followup_cutoff = now - timedelta(days=pref.followup_days)

    applications, _ = list_applications(db, user.id, limit=100, offset=0)
    deadlines: list[DigestItem] = []
    followups: list[DigestItem] = []
    include_deadlines = getattr(pref, "include_deadlines", True)
    include_followups = getattr(pref, "include_followups", True)
    include_matches = getattr(pref, "include_matches", True)
    min_match_score = getattr(pref, "min_match_score", 60)

    base_url = settings.app_base_url.rstrip("/")

    for app in applications:
        opp = get_opportunity_by_id(db, app.opportunity_id)
        opp_label = f"{opp.title} @ {opp.company_name}" if opp else f"Opportunity #{app.opportunity_id}"
        opp_url = f"{base_url}/opportunities/{opp.id}" if opp else f"{base_url}/applications"
        opp_apply_url = opp.application_url if opp else None

        if (
            include_deadlines
            and app.status == "planned"
            and app.deadline is not None
            and app.deadline <= deadline_cutoff
        ):
            deadlines.append(
                DigestItem(
                    opp_label,
                    f"due {app.deadline.isoformat()}",
                    opportunity_id=app.opportunity_id,
                    application_id=app.id,
                    url=opp_url,
                    apply_url=opp_apply_url,
                )
            )

        if (
            include_followups
            and app.status in ("applied", "interviewing")
            and app.updated_at <= followup_cutoff
        ):
            followups.append(
                DigestItem(
                    opp_label,
                    f"last updated {app.updated_at.date().isoformat()} ({app.status})",
                    opportunity_id=app.opportunity_id,
                    application_id=app.id,
                    url=opp_url,
                    apply_url=opp_apply_url,
                )
            )

    top_matches: list[DigestItem] = []
    cycled_reset = False
    preferred_country = getattr(pref, "preferred_country", None)
    profile = get_profile_by_user_id(db, user.id)
    if include_matches and profile is not None:
        scored = []
        for opp in list_all_opportunities(db):
            if preferred_country:
                matches_country = location_matches_country(opp.location, preferred_country)
                if not matches_country and not (
                    preferred_country.strip().lower() == "remote"
                    and (opp.work_mode or "").lower() == "remote"
                ):
                    continue
            result = score_opportunity(profile, opp)
            if result.is_relevant and result.score >= min_match_score:
                scored.append((result.score, opp))
        scored.sort(key=lambda pair: (-pair[0], -pair[1].id))

        # Deduplicate identical (title, company_name) postings so the same role is never repeated
        unique_scored: list[tuple[int, object]] = []
        seen_role_keys: set[tuple[str, str]] = set()
        for s, o in scored:
            role_key = (o.title.strip().lower(), o.company_name.strip().lower())
            if role_key in seen_role_keys:
                continue
            seen_role_keys.add(role_key)
            unique_scored.append((s, o))

        candidates = unique_scored
        if exclude_sent:
            already_sent = set(getattr(pref, "sent_opportunity_ids", None) or [])
            unseen = [(s, o) for s, o in unique_scored if o.id not in already_sent]
            if unseen:
                candidates = unseen
            elif unique_scored and already_sent:
                candidates = unique_scored
                cycled_reset = True

        for score, opp in candidates[:5]:
            top_matches.append(
                DigestItem(
                    f"{opp.title} @ {opp.company_name}",
                    f"score {score}/100",
                    opportunity_id=opp.id,
                    score=score,
                    url=f"{base_url}/opportunities/{opp.id}",
                    apply_url=opp.application_url,
                )
            )

    return UserDigest(
        deadlines=deadlines,
        followups=followups,
        top_matches=top_matches,
        cycled_reset=cycled_reset,
        min_match_score=min_match_score,
    )


def _fewer_than_5_note(digest: UserDigest) -> str | None:
    count = len(digest.top_matches)
    if 0 < count < 5:
        verb_noun = "is only 1 job role" if count == 1 else f"are only {count} job roles"
        return (
            f"Note: Today there {verb_noun} available for your matchings "
            f"(score {digest.min_match_score}+)."
        )
    return None


def _format_text_item(item: DigestItem) -> str:
    line = f"- {item.title} ({item.detail})"
    if item.url:
        line += f" -> {item.url}"
    if item.apply_url:
        line += f" | Apply: {item.apply_url}"
    return line


def format_digest_text(
    user: User,
    digest: UserDigest,
    unsubscribe_token: str,
) -> str:
    lines = [f"KinetRole Digest for {user.full_name}", ""]

    if digest.deadlines:
        lines.append("Upcoming Deadlines:")
        for item in digest.deadlines:
            lines.append(_format_text_item(item))
        lines.append("")

    if digest.followups:
        lines.append("Follow-up Reminders:")
        for item in digest.followups:
            lines.append(_format_text_item(item))
        lines.append("")

    if digest.top_matches:
        lines.append("Top Matching Opportunities:")
        fewer_note = _fewer_than_5_note(digest)
        if fewer_note:
            lines.append(fewer_note)
        for item in digest.top_matches:
            lines.append(_format_text_item(item))
        lines.append("")

    lines.append(f"Unsubscribe: /api/v1/notifications/unsubscribe?token={unsubscribe_token}")
    return "\n".join(lines).strip()


def format_digest_html(
    user: User,
    digest: UserDigest,
    unsubscribe_token: str,
) -> str:
    base_url = settings.app_base_url.rstrip("/")

    def _format_html_item(item: DigestItem) -> str:
        escaped_title = html.escape(item.title)
        title_html = (
            f"<a href='{html.escape(item.url)}' style='color:#f8fafc;text-decoration:underline;'><strong>{escaped_title}</strong></a>"
            if item.url
            else f"<strong>{escaped_title}</strong>"
        )
        links: list[str] = []
        if item.url:
            links.append(
                f"<a href='{html.escape(item.url)}' style='color:#a78bfa;text-decoration:none;margin-left:8px;'>View Role</a>"
            )
        if item.apply_url:
            links.append(
                f"<a href='{html.escape(item.apply_url)}' style='color:#34d399;text-decoration:none;margin-left:8px;'>Apply Direct</a>"
            )
        return (
            f"<li style='margin:8px 0;'>{title_html} "
            f"<span style='color:#94a3b8;'>({html.escape(item.detail)})</span>"
            f"{''.join(links)}</li>"
        )

    fewer_note = _fewer_than_5_note(digest)
    matches_note_html = (
        f"<p style='margin:0 0 8px;color:#fbbf24;font-size:13px;'>{html.escape(fewer_note)}</p>"
        if fewer_note and digest.top_matches
        else ""
    )

    def _section(heading: str, color: str, items: list[DigestItem], note_html: str = "") -> str:
        if not items:
            return ""
        rows = "".join(_format_html_item(item) for item in items)
        return (
            f"<h3 style='color:{color};margin:18px 0 8px;font-size:15px;'>{html.escape(heading)}</h3>"
            f"{note_html}"
            f"<ul style='margin:0;padding-left:18px;color:#e2e8f0;'>{rows}</ul>"
        )

    sections = "".join(
        [
            _section("Upcoming Deadlines", "#fbbf24", digest.deadlines),
            _section("Follow-up Reminders", "#38bdf8", digest.followups),
            _section("Top Matching Opportunities", "#34d399", digest.top_matches, matches_note_html),
        ]
    )
    unsub_url = f"{base_url}/api/v1/notifications/unsubscribe?token={unsubscribe_token}"
    return (
        "<div style='font-family:Inter,Arial,sans-serif;background:#0f172a;color:#f8fafc;padding:24px;border-radius:12px;'>"
        f"<h2 style='margin:0 0 8px;color:#fde047;'>KinetRole Career Digest</h2>"
        f"<p style='margin:0 0 16px;color:#cbd5e1;'>Hi {html.escape(user.full_name)}, here is your latest career update:</p>"
        f"{sections}"
        "<hr style='border:none;border-top:1px solid #334155;margin:20px 0;'/>"
        f"<p style='font-size:12px;color:#94a3b8;'><a href='{html.escape(unsub_url)}' style='color:#94a3b8;'>Unsubscribe from KinetRole digests</a></p>"
        "</div>"
    )


def format_discord_embeds(user: User, digest: UserDigest) -> list[dict]:
    def _format_discord_item(item: DigestItem) -> str:
        title_part = f"[**{item.title}**]({item.url})" if item.url else f"**{item.title}**"
        apply_part = f" · [Apply]({item.apply_url})" if item.apply_url else ""
        return f"• {title_part} ({item.detail}){apply_part}"

    fields: list[dict] = []
    if digest.deadlines:
        fields.append(
            {
                "name": "Upcoming Deadlines",
                "value": "\n".join(_format_discord_item(i) for i in digest.deadlines)[:1024],
                "inline": False,
            }
        )
    if digest.followups:
        fields.append(
            {
                "name": "Follow-up Reminders",
                "value": "\n".join(_format_discord_item(i) for i in digest.followups)[:1024],
                "inline": False,
            }
        )
    if digest.top_matches:
        fewer_note = _fewer_than_5_note(digest)
        lines = [_format_discord_item(i) for i in digest.top_matches]
        if fewer_note:
            lines.insert(0, f"*{fewer_note}*")
        fields.append(
            {
                "name": "Top Matching Opportunities",
                "value": "\n".join(lines)[:1024],
                "inline": False,
            }
        )
    if not fields:
        return []
    return [
        {
            "title": f"KinetRole Digest · {user.full_name}",
            "color": 16638023,
            "fields": fields,
        }
    ]


def get_notification_feed(
    db: Session,
    user: User,
    now: datetime | None = None,
) -> NotificationFeedResponse:
    pref = get_or_create_preferences(db, user.id)
    digest = build_user_digest(db, user, pref, now=now)
    deadlines = [
        NotificationFeedItem(
            category="deadline",
            title=item.title,
            detail=item.detail,
            opportunity_id=item.opportunity_id,
            application_id=item.application_id,
        )
        for item in digest.deadlines
    ]
    followups = [
        NotificationFeedItem(
            category="followup",
            title=item.title,
            detail=item.detail,
            opportunity_id=item.opportunity_id,
            application_id=item.application_id,
        )
        for item in digest.followups
    ]
    top_matches = [
        NotificationFeedItem(
            category="match",
            title=item.title,
            detail=item.detail,
            opportunity_id=item.opportunity_id,
            score=item.score,
        )
        for item in digest.top_matches
    ]
    return NotificationFeedResponse(
        total_count=len(deadlines) + len(followups) + len(top_matches),
        deadlines=deadlines,
        followups=followups,
        top_matches=top_matches,
    )


def _deliver_digest(
    sender: NotificationSender,
    user: User,
    pref: NotificationPreference,
    digest: UserDigest,
    subject: str,
) -> tuple[int, int, int]:
    body = format_digest_text(user, digest, pref.unsubscribe_token)
    html_body = format_digest_html(user, digest, pref.unsubscribe_token)
    embeds = format_discord_embeds(user, digest)
    emails_sent = 0
    discord_sent = 0
    errors = 0

    if pref.email_enabled:
        try:
            if hasattr(sender, "send_rich_email"):
                sender.send_rich_email(user.email, subject, body, html_body)
            else:
                sender.send_email(user.email, subject, body)
            emails_sent += 1
        except NotificationDeliveryError:
            errors += 1

    if pref.discord_webhook_url:
        try:
            if hasattr(sender, "send_discord_embeds") and embeds:
                sender.send_discord_embeds(pref.discord_webhook_url, body, embeds)
            else:
                sender.send_discord(pref.discord_webhook_url, body)
            discord_sent += 1
        except NotificationDeliveryError:
            errors += 1

    return emails_sent, discord_sent, errors


def send_test_notification(
    db: Session,
    user: User,
    sender: NotificationSender,
) -> NotificationTestResponse:
    pref = get_or_create_preferences(db, user.id)
    if not pref.email_enabled and not pref.discord_webhook_url:
        return NotificationTestResponse(
            emails_sent=0,
            discord_sent=0,
            detail="Enable email or add a Discord webhook URL and save preferences first.",
        )

    digest = UserDigest(
        deadlines=[],
        followups=[],
        top_matches=[
            DigestItem(
                "KinetRole Test Notification",
                f"Channel verified! Frequency: {getattr(pref, 'frequency', 'daily')}, Min match score: {getattr(pref, 'min_match_score', 60)}/100.",
            )
        ],
    )

    emails_sent, discord_sent, errors = _deliver_digest(
        sender, user, pref, digest, "KinetRole Test Digest"
    )
    if errors > 0 and emails_sent == 0 and discord_sent == 0:
        raise NotificationDeliveryError("Test notification delivery failed")

    parts = []
    if emails_sent:
        parts.append(f"email ({user.email})")
    if discord_sent:
        parts.append("Discord webhook")
    return NotificationTestResponse(
        emails_sent=emails_sent,
        discord_sent=discord_sent,
        detail=f"Sent test digest to {' and '.join(parts)}.",
    )


def _is_due_by_frequency(pref: NotificationPreference, now: datetime) -> bool:
    last_sent = getattr(pref, "last_sent_at", None)
    if last_sent is None:
        return True
    freq = getattr(pref, "frequency", "daily")
    min_hours = {"daily": 22, "every_3_days": 70, "weekly": 166}.get(freq, 22)
    return (now - last_sent) >= timedelta(hours=min_hours)


def send_due_notifications(
    db: Session,
    sender: NotificationSender,
    *,
    dry_run: bool = False,
    now: datetime | None = None,
    respect_frequency: bool = False,
) -> NotificationRunSummary:
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    summary = NotificationRunSummary()
    for pref, user in list_opted_in_preferences(db):
        if respect_frequency and not _is_due_by_frequency(pref, now):
            continue
        summary.users_checked += 1
        digest = build_user_digest(db, user, pref, now=now, exclude_sent=True)
        if digest.is_empty:
            summary.skipped_empty += 1
            continue

        if dry_run:
            if pref.email_enabled:
                summary.emails_sent += 1
            if pref.discord_webhook_url:
                summary.discord_sent += 1
            continue

        emails_sent, discord_sent, errors = _deliver_digest(
            sender, user, pref, digest, "KinetRole Career Digest"
        )
        summary.emails_sent += emails_sent
        summary.discord_sent += discord_sent
        summary.errors += errors
        if emails_sent > 0 or discord_sent > 0:
            pref.last_sent_at = now
            new_ids = [
                item.opportunity_id
                for item in digest.top_matches
                if item.opportunity_id is not None
            ]
            if new_ids:
                existing_ids = [] if digest.cycled_reset else list(getattr(pref, "sent_opportunity_ids", None) or [])
                merged = existing_ids + [oid for oid in new_ids if oid not in existing_ids]
                pref.sent_opportunity_ids = merged[-500:]
            save_preference(db, pref)

    return summary
