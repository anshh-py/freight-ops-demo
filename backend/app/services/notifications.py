"""Notification creation helper (Milestone 3)."""

from sqlalchemy.orm import Session

from app.models.notification import Notification


def create_notification(
    db: Session,
    *,
    title: str,
    message: str | None = None,
    category: str = "system",
    related_entity_type: str | None = None,
    related_entity_id: int | None = None,
    dedupe_key: str | None = None,
    commit: bool = False,
) -> Notification:
    """Create a notification idempotently.

    When ``dedupe_key`` is provided and a notification with the same key
    already exists, the existing one is returned and nothing is inserted.
    This makes notification handlers safe to re-run.
    """
    if dedupe_key:
        existing = db.query(Notification).filter(Notification.dedupe_key == dedupe_key).first()
        if existing is not None:
            return existing

    notification = Notification(
        title=title[:160],
        message=(message or "")[:500],
        category=category,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
        is_read=False,
        dedupe_key=dedupe_key,
    )
    db.add(notification)
    if commit:
        db.commit()
        db.refresh(notification)
    return notification
