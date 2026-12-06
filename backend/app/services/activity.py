"""Activity logging helper."""

from sqlalchemy.orm import Session

from app.models.activity import Activity


def log_activity(db: Session, entity_type: str, action: str, description: str) -> None:
    db.add(Activity(entity_type=entity_type, action=action, description=description[:300]))
