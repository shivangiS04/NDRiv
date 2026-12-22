"""Persistent data model. UUID string PKs, UTC timestamps, explicit status enums."""
import enum
import uuid
from datetime import datetime

from sqlalchemy import (JSON, text, Boolean, DateTime, Enum, Float, ForeignKey, Index, Integer, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from .db import Base
from .timeutil import utcnow


class UTCDateTime(TypeDecorator):
    """Always returns timezone-aware UTC datetimes (SQLite drops tzinfo)."""
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            from datetime import timezone
            value = value.replace(tzinfo=timezone.utc)
        return value


def _id() -> str:
    return str(uuid.uuid4())


class ConvStatus(str, enum.Enum):
    AWAITING_CUSTOMER = "AWAITING_CUSTOMER"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"          # customer-confirmed action written to and verified in the TMS
    CLOSED = "CLOSED"              # ended without a write (abuse, refusal of all options)
    OPTED_OUT = "OPTED_OUT"
    HUMAN_HANDOFF = "HUMAN_HANDOFF"
    ESCALATED = "ESCALATED"        # needs the ops desk (no reply, write failed, policy)


ACTIVE_STATUSES = (ConvStatus.AWAITING_CUSTOMER, ConvStatus.IN_PROGRESS, ConvStatus.HUMAN_HANDOFF)


class OpStatus(str, enum.Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    UNKNOWN = "UNKNOWN"
    RECONCILING = "RECONCILING"
    CONFIRMED = "CONFIRMED"
    RETRYABLE = "RETRYABLE"
    FAILED = "FAILED"


class Tenant(Base):
    __tablename__ = "tenants"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True)
    enc_api_key: Mapped[str] = mapped_column(Text)  # Fernet-encrypted; never returned by any API
    name: Mapped[str] = mapped_column(String(100), default="tenant")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    last_sync_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    sync_state: Mapped[dict] = mapped_column(JSON, default=dict)


class Brand(Base):
    __tablename__ = "brands"
    __table_args__ = (UniqueConstraint("tenant_id", "name"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    config: Mapped[dict] = mapped_column(JSON, default=dict)


class Shipment(Base):
    __tablename__ = "shipments"
    __table_args__ = (UniqueConstraint("tenant_id", "awb"), Index("ix_ship_reason", "tenant_id", "reason_code"))
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    awb: Mapped[str] = mapped_column(String(40))
    ndr_id: Mapped[str] = mapped_column(String(40))
    brand: Mapped[str] = mapped_column(String(100))
    reason_code: Mapped[str] = mapped_column(String(50))
    courier_remark: Mapped[str] = mapped_column(String(200), default="")
    attempt_no: Mapped[int] = mapped_column(Integer, default=1)
    attempted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    payment_mode: Mapped[str] = mapped_column(String(30), default="COD")
    cod_amount: Mapped[float] = mapped_column(Float, default=0)
    preferred_language: Mapped[str | None] = mapped_column(String(10), nullable=True)
    city: Mapped[str] = mapped_column(String(60), default="")
    pincode: Mapped[str] = mapped_column(String(10), default="")
    # PII: encrypted blob {name, phone, address{line1,landmark,city,pincode}, items}
    pii_enc: Mapped[str] = mapped_column(Text)
    name_masked: Mapped[str] = mapped_column(String(100), default="")
    phone_masked: Mapped[str] = mapped_column(String(30), default="")
    phone_hash: Mapped[str] = mapped_column(String(64), index=True, default="")
    identity_hash: Mapped[str] = mapped_column(String(64), index=True, default="")  # phone + name
    tms_status: Mapped[str] = mapped_column(String(40), default="NDR")
    source: Mapped[str] = mapped_column(String(30), default="sandbox_live")  # sandbox_live | simulated | sample_import
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class NDREvent(Base):
    """One row per NDR event received (poll or webhook). Unique on (tenant, ndr_id) => duplicate detection."""
    __tablename__ = "ndr_events"
    __table_args__ = (UniqueConstraint("tenant_id", "ndr_id"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    ndr_id: Mapped[str] = mapped_column(String(40))
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"), index=True)
    via: Mapped[str] = mapped_column(String(20), default="poll")
    received_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (
        # at most one *active* conversation per shipment (duplicate-NDR / double-start protection)
        Index("uq_active_conv", "shipment_id", unique=True,
              sqlite_where=text("is_active = 1"), postgresql_where=text("is_active")),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"), index=True)
    status: Mapped[ConvStatus] = mapped_column(Enum(ConvStatus), default=ConvStatus.AWAITING_CUSTOMER, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    step: Mapped[str] = mapped_column(String(40), default="OPENED")
    language: Mapped[str] = mapped_column(String(10), default="en")
    state: Mapped[dict] = mapped_column(JSON, default=dict)
    outcome: Mapped[str | None] = mapped_column(String(40), nullable=True)
    assigned_operator: Mapped[str | None] = mapped_column(String(80), nullable=True)
    origin: Mapped[str] = mapped_column(String(20), default="eval_api")  # eval_api | ops_console | auto_outreach
    resume_step: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    last_activity_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)
    last_customer_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    shipment: Mapped[Shipment] = relationship(lazy="joined")


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (UniqueConstraint("conversation_id", "seq"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    direction: Mapped[str] = mapped_column(String(10))  # INBOUND | OUTBOUND
    sender: Mapped[str] = mapped_column(String(12))     # CUSTOMER | AGENT | HUMAN | SYSTEM
    text: Mapped[str] = mapped_column(Text)
    language: Mapped[str | None] = mapped_column(String(10), nullable=True)
    kind: Mapped[str] = mapped_column(String(20), default="message")  # message | reminder | opening
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class StructuredOutcome(Base):
    __tablename__ = "outcomes"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), index=True)
    awb: Mapped[str] = mapped_column(String(40))
    outcome: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict] = mapped_column(JSON)
    customer_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    tms_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    requires_human_review: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class TMSOperation(Base):
    __tablename__ = "tms_operations"
    __table_args__ = (UniqueConstraint("tenant_id", "idempotency_key"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"), index=True)
    conversation_id: Mapped[str | None] = mapped_column(ForeignKey("conversations.id"), nullable=True)
    op_type: Mapped[str] = mapped_column(String(20))
    idempotency_key: Mapped[str] = mapped_column(String(120))
    payload: Mapped[dict] = mapped_column(JSON)
    status: Mapped[OpStatus] = mapped_column(Enum(OpStatus), default=OpStatus.PENDING, index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class TimelineEvent(Base):
    __tablename__ = "timeline"
    __table_args__ = (Index("ix_tl_ship_at", "shipment_id", "at"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(String(36), index=True)
    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"))
    conversation_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    awb: Mapped[str] = mapped_column(String(40))
    at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    event_type: Mapped[str] = mapped_column(String(50))
    actor: Mapped[str] = mapped_column(String(40))  # SYSTEM | AI | CUSTOMER | OPERATOR:<name> | TMS
    status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    operation_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    success: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    meta: Mapped[dict] = mapped_column(JSON, default=dict)  # SAFE metadata only: no names/phones/addresses


class Reminder(Base):
    __tablename__ = "reminders"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), unique=True)  # exactly one
    due_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    status: Mapped[str] = mapped_column(String(12), default="SCHEDULED")  # SCHEDULED|SENT|CANCELLED
    sent_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    escalate_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    escalated_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class CustomerOptOut(Base):
    __tablename__ = "opt_outs"
    __table_args__ = (UniqueConstraint("tenant_id", "awb"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"))
    phone_hash: Mapped[str] = mapped_column(String(64))
    identity_hash: Mapped[str] = mapped_column(String(64), default="")
    awb: Mapped[str] = mapped_column(String(40))
    at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class OperatorAction(Base):
    __tablename__ = "operator_actions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), index=True)
    operator: Mapped[str] = mapped_column(String(80))
    action: Mapped[str] = mapped_column(String(30))  # TAKEOVER | MESSAGE | RESUME | CLOSE
    at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_id)
    kind: Mapped[str] = mapped_column(String(30))
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
