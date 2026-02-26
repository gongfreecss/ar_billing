"""Domain models for the AR Billing application.

The data structures defined here are plain data classes used to
represent the core entities in the system. These classes are
separate from persistence concerns and can be reused for other
backends if needed.
"""

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import List, Optional


@dataclass
class Customer:
    """Represents a customer (client) entity."""

    id: Optional[int] = None
    code: Optional[str] = None
    name: str = ""
    person: Optional[str] = None
    email: Optional[str] = None
    tel: Optional[str] = None
    zip: Optional[str] = None
    addr1: Optional[str] = None
    addr2: Optional[str] = None
    payment_terms_days: int = 30
    # 締日区分: "20" = 20日締め, "EOM" = 月末締め
    closing_type: str = "EOM"
    is_active: bool = True
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)


class InvoiceStatus:
    """Enumeration of invoice statuses."""

    DRAFT = "draft"
    SENT = "sent"
    PARTIAL = "partial"
    PAID = "paid"
    VOID = "void"


@dataclass
class Invoice:
    """Represents an invoice header."""

    id: Optional[int] = None
    invoice_no: Optional[str] = None
    customer_id: int = 0
    issue_date: date = field(default_factory=date.today)
    due_date: date = field(default_factory=date.today)
    title: Optional[str] = None
    note: Optional[str] = None
    subtotal: float = 0.0
    tax: float = 0.0
    total: float = 0.0
    status: str = InvoiceStatus.DRAFT
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class InvoiceItem:
    """Represents a line item within an invoice."""

    id: Optional[int] = None
    invoice_id: int = 0
    line_no: int = 0
    description: str = ""
    qty: float = 1.0
    unit_price: float = 0.0
    amount: float = 0.0  # should equal qty * unit_price


@dataclass
class Payment:
    """Represents a payment against an invoice."""

    id: Optional[int] = None
    invoice_id: int = 0
    pay_date: date = field(default_factory=date.today)
    amount: float = 0.0
    memo: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)