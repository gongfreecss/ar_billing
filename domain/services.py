"""Domain services containing business logic for the AR Billing application.

These functions encapsulate operations that combine multiple models
and repository calls. Separating them from the persistence layer
makes it easy to test business rules in isolation.
"""

import json
import math
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable, Tuple

from .models import Invoice, InvoiceItem


def load_config(config_path: str) -> dict:
    """Load the application configuration from a JSON file.

    Parameters
    ----------
    config_path: str
        Path to the configuration file relative to the project root.
    Returns
    -------
    dict
        Parsed configuration dictionary.
    """
    path = Path(__file__).resolve().parent.parent / config_path
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def calculate_invoice_amounts(items: Iterable[InvoiceItem], tax_rate: float) -> Tuple[float, float, float]:
    """Calculate subtotal, tax and total for an invoice.

    Assumes that tax is applied to the subtotal and rounded down.

    Parameters
    ----------
    items: Iterable[InvoiceItem]
        Line items in the invoice.
    tax_rate: float
        Tax rate (e.g. 0.10 for 10%).
    Returns
    -------
    tuple
        (subtotal, tax, total)
    """
    subtotal = sum(item.qty * item.unit_price for item in items)
    tax = math.floor(subtotal * tax_rate)  # round down (切捨て)
    total = subtotal + tax
    return subtotal, tax, total


def calculate_due_date(issue: date, payment_terms_days: int) -> date:
    """Calculate a due date given an issue date and payment terms.

    Parameters
    ----------
    issue: date
        Invoice issue date.
    payment_terms_days: int
        Number of days allowed for payment.
    Returns
    -------
    date
        Computed due date.
    """
    return issue + timedelta(days=payment_terms_days)


def generate_invoice_number(connection, issue: date) -> str:
    """Generate a new invoice number for the given issue date.

    Format: YYYYMM-####, where #### is a zero-padded running number
    within the month. Gaps in numbering are allowed if invoices are
    voided or deleted.

    Parameters
    ----------
    connection: sqlite3.Connection
        Database connection.
    issue: date
        Date for which the invoice number should be generated.
    Returns
    -------
    str
        New invoice number.
    """
    ym = issue.strftime("%Y%m")
    cursor = connection.cursor()
    cursor.execute(
        "SELECT invoice_no FROM invoices WHERE invoice_no LIKE ? ORDER BY invoice_no DESC LIMIT 1",
        (f"{ym}-%",),
    )
    row = cursor.fetchone()
    if row:
        last_no = row[0]
        try:
            seq = int(last_no.split("-")[1]) + 1
        except (IndexError, ValueError):
            seq = 1
    else:
        seq = 1
    return f"{ym}-{seq:04d}"


def compute_remaining_balance(connection, invoice_id: int) -> float:
    """Compute the remaining balance for an invoice.

    Parameters
    ----------
    connection: sqlite3.Connection
        Database connection.
    invoice_id: int
        Identifier of the invoice.
    Returns
    -------
    float
        Remaining balance (total minus payments).
    """
    cursor = connection.cursor()
    cursor.execute(
        "SELECT total FROM invoices WHERE id = ?",
        (invoice_id,),
    )
    row = cursor.fetchone()
    if not row:
        return 0.0
    total = row[0]
    cursor.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM payments WHERE invoice_id = ?",
        (invoice_id,),
    )
    paid = cursor.fetchone()[0]
    return max(total - paid, 0.0)