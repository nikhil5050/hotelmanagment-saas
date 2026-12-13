import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.security import utcnow
from app.models import AuditLog


def log_action(
    db: Session,
    action: str,
    *,
    actor_id: uuid.UUID | None = None,
    restaurant_id: uuid.UUID | None = None,
    entity_type: str | None = None,
    entity_id: Any = None,
    details: dict | None = None,
    ip: str | None = None,
) -> None:
    """Adds an audit row to the CURRENT transaction (caller commits) so the audit entry
    and the change it describes succeed or fail together."""
    db.add(
        AuditLog(
            actor_user_id=actor_id,
            restaurant_id=restaurant_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            details=details,
            ip_address=ip,
            created_at=utcnow(),
        )
    )
