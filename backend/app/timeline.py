from sqlalchemy.ext.asyncio import AsyncSession

from .models import TimelineEvent
from .timeutil import utcnow


def add_event(s: AsyncSession, *, tenant_id: str, shipment_id: str, awb: str, event_type: str, actor: str,
              conversation_id: str | None = None, status: str | None = None, operation_id: str | None = None,
              success: bool | None = None, meta: dict | None = None, at=None) -> TimelineEvent:
    """Append an audit event. `meta` must be PII-free (codes, counts, enums, dates/slots only)."""
    ev = TimelineEvent(tenant_id=tenant_id, shipment_id=shipment_id, awb=awb, event_type=event_type, actor=actor,
                       conversation_id=conversation_id, status=status, operation_id=operation_id,
                       success=success, meta=meta or {}, at=at or utcnow())
    s.add(ev)
    return ev
