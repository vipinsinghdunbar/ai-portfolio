"""Append-only audit events.

Every state-changing operation writes one :class:`AuditEvent` in the same database transaction
as the change. The table is append-only twice over: the application role is granted INSERT and
SELECT only, and a trigger rejects UPDATE, DELETE and TRUNCATE for every role.
"""

from portfolio_audit.events import ActorType, AuditEvent, record
from portfolio_audit.schema import (
    AUDIT_TABLE,
    append_only_statements,
    audit_event_table,
    grant_statements,
)

__version__ = "0.0.0"

__all__ = [
    "AUDIT_TABLE",
    "ActorType",
    "AuditEvent",
    "append_only_statements",
    "audit_event_table",
    "grant_statements",
    "record",
]
