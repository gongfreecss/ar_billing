"""Repository functions for the AR Billing application.

These functions encapsulate all database CRUD operations. Keeping
SQL separate from the business logic allows the application to be
ported to different persistence layers more easily.
"""

import sqlite3
from datetime import datetime, date
from typing import Iterable, List, Optional

from ..domain.models import Customer, Invoice, InvoiceItem, Payment


def add_customer(conn: sqlite3.Connection, customer: Customer) -> int:
    """Insert a new customer and return its ID."""
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO customers (code, name, person, email, tel, zip, addr1, addr2,
                               payment_terms_days, closing_type, is_active, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            customer.code,
            customer.name,
            customer.person,
            customer.email,
            customer.tel,
            customer.zip,
            customer.addr1,
            customer.addr2,
            customer.payment_terms_days,
            getattr(customer, "closing_type", "EOM"),
            int(customer.is_active),
            customer.created_at.isoformat(),
            customer.updated_at.isoformat(),
        ),
    )
    conn.commit()
    return cursor.lastrowid


def update_customer(conn: sqlite3.Connection, customer: Customer) -> None:
    """Update an existing customer."""
    cursor = conn.cursor()
    cursor.execute(
        """
        UPDATE customers
        SET code = ?, name = ?, person = ?, email = ?, tel = ?, zip = ?,
            addr1 = ?, addr2 = ?, payment_terms_days = ?, closing_type = ?, is_active = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            customer.code,
            customer.name,
            customer.person,
            customer.email,
            customer.tel,
            customer.zip,
            customer.addr1,
            customer.addr2,
            customer.payment_terms_days,
            getattr(customer, "closing_type", "EOM"),
            int(customer.is_active),
            datetime.utcnow().isoformat(),
            customer.id,
        ),
    )
    conn.commit()


def get_customers(conn: sqlite3.Connection, active_only: bool = True) -> List[Customer]:
    """Retrieve all customers (optionally only active ones)."""
    cursor = conn.cursor()
    if active_only:
        cursor.execute("SELECT * FROM customers WHERE is_active = 1 ORDER BY name")
    else:
        cursor.execute("SELECT * FROM customers ORDER BY name")
    rows = cursor.fetchall()
    return [
        Customer(
            id=row["id"],
            code=row["code"],
            name=row["name"],
            person=row["person"],
            email=row["email"],
            tel=row["tel"],
            zip=row["zip"],
            addr1=row["addr1"],
            addr2=row["addr2"],
            payment_terms_days=row["payment_terms_days"],
            closing_type=row["closing_type"] if "closing_type" in row.keys() else "EOM",
            is_active=bool(row["is_active"]),
            created_at=datetime.fromisoformat(row["created_at"])
            if row["created_at"]
            else datetime.utcnow(),
            updated_at=datetime.fromisoformat(row["updated_at"])
            if row["updated_at"]
            else datetime.utcnow(),
        )
        for row in rows
    ]


def get_customer_by_id(conn: sqlite3.Connection, customer_id: int) -> Optional[Customer]:
    """Retrieve a single customer by ID."""
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM customers WHERE id = ?", (customer_id,))
    row = cursor.fetchone()
    if row:
        return Customer(
            id=row["id"],
            code=row["code"],
            name=row["name"],
            person=row["person"],
            email=row["email"],
            tel=row["tel"],
            zip=row["zip"],
            addr1=row["addr1"],
            addr2=row["addr2"],
            payment_terms_days=row["payment_terms_days"],
            closing_type=row["closing_type"] if "closing_type" in row.keys() else "EOM",
            is_active=bool(row["is_active"]),
            created_at=datetime.fromisoformat(row["created_at"])
            if row["created_at"]
            else datetime.utcnow(),
            updated_at=datetime.fromisoformat(row["updated_at"])
            if row["updated_at"]
            else datetime.utcnow(),
        )
    return None


def add_invoice(conn: sqlite3.Connection, invoice: Invoice, items: Iterable[InvoiceItem]) -> int:
    """Insert a new invoice along with its items.

    Returns the invoice ID.
    """
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO invoices (invoice_no, customer_id, issue_date, due_date,
                              title, note, subtotal, tax, total, status,
                              created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            invoice.invoice_no,
            invoice.customer_id,
            invoice.issue_date.isoformat(),
            invoice.due_date.isoformat(),
            invoice.title,
            invoice.note,
            invoice.subtotal,
            invoice.tax,
            invoice.total,
            invoice.status,
            invoice.created_at.isoformat(),
            invoice.updated_at.isoformat(),
        ),
    )
    invoice_id = cursor.lastrowid
    for idx, item in enumerate(items, start=1):
        cursor.execute(
            """
            INSERT INTO invoice_items (invoice_id, line_no, description, qty, unit_price, amount)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                invoice_id,
                idx,
                item.description,
                item.qty,
                item.unit_price,
                item.amount,
            ),
        )
    conn.commit()
    return invoice_id


def get_invoices(conn: sqlite3.Connection, start_date: Optional[str] = None, end_date: Optional[str] = None, status: Optional[str] = None) -> List[Invoice]:
    """Retrieve invoices filtered by date range and status.

    Date parameters should be ISO format strings (YYYY-MM-DD). If omitted,
    all invoices are returned. Status may be None to return all statuses.
    """
    sql = "SELECT * FROM invoices WHERE 1=1"
    params: List[object] = []
    if start_date:
        sql += " AND issue_date >= ?"
        params.append(start_date)
    if end_date:
        sql += " AND issue_date <= ?"
        params.append(end_date)
    if status:
        sql += " AND status = ?"
        params.append(status)
    sql += " ORDER BY issue_date DESC, invoice_no DESC"
    cursor = conn.cursor()
    cursor.execute(sql, params)
    rows = cursor.fetchall()
    return [
        Invoice(
            id=row["id"],
            invoice_no=row["invoice_no"],
            customer_id=row["customer_id"],
            issue_date=date.fromisoformat(row["issue_date"]),
            due_date=date.fromisoformat(row["due_date"]),
            title=row["title"],
            note=row["note"],
            subtotal=row["subtotal"],
            tax=row["tax"],
            total=row["total"],
            status=row["status"],
            created_at=datetime.fromisoformat(row["created_at"])
            if row["created_at"]
            else datetime.utcnow(),
            updated_at=datetime.fromisoformat(row["updated_at"])
            if row["updated_at"]
            else datetime.utcnow(),
        )
        for row in rows
    ]


def get_invoice_with_items(conn: sqlite3.Connection, invoice_id: int) -> Optional[tuple]:
    """Retrieve an invoice and its items by ID.

    Returns a tuple (invoice, items) or None if not found.
    """
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,))
    row = cursor.fetchone()
    if not row:
        return None
    invoice = Invoice(
        id=row["id"],
        invoice_no=row["invoice_no"],
        customer_id=row["customer_id"],
        issue_date=date.fromisoformat(row["issue_date"]),
        due_date=date.fromisoformat(row["due_date"]),
        title=row["title"],
        note=row["note"],
        subtotal=row["subtotal"],
        tax=row["tax"],
        total=row["total"],
        status=row["status"],
        created_at=datetime.fromisoformat(row["created_at"])
        if row["created_at"]
        else datetime.utcnow(),
        updated_at=datetime.fromisoformat(row["updated_at"])
        if row["updated_at"]
        else datetime.utcnow(),
    )
    cursor.execute(
        "SELECT * FROM invoice_items WHERE invoice_id = ? ORDER BY line_no", (invoice_id,)
    )
    items_rows = cursor.fetchall()
    items = [
        InvoiceItem(
            id=item_row["id"],
            invoice_id=item_row["invoice_id"],
            line_no=item_row["line_no"],
            description=item_row["description"],
            qty=item_row["qty"],
            unit_price=item_row["unit_price"],
            amount=item_row["amount"],
        )
        for item_row in items_rows
    ]
    return invoice, items


def add_payment(conn: sqlite3.Connection, payment: Payment) -> int:
    """Insert a payment record and return its ID."""
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO payments (invoice_id, pay_date, amount, memo, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            payment.invoice_id,
            payment.pay_date.isoformat(),
            payment.amount,
            payment.memo,
            payment.created_at.isoformat(),
        ),
    )
    conn.commit()
    return cursor.lastrowid


def update_invoice_status(conn: sqlite3.Connection, invoice_id: int, status: str) -> None:
    """Update the status of an invoice."""
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE invoices SET status = ?, updated_at = ? WHERE id = ?",
        (status, datetime.utcnow().isoformat(), invoice_id),
    )
    conn.commit()


# --- 売掛（受注）: AR Entries ---

def add_ar_entry(
    conn: sqlite3.Connection,
    customer_id: int,
    entry_date: str,
    description: str,
    qty: float,
    unit_price: float,
    amount: float,
    note: Optional[str] = None,
    entry_type: str = "SALE",
    original_entry_id: Optional[int] = None,
    canceled_reason: Optional[str] = None,
) -> int:
    """受注（売掛）を1件追加してIDを返す"""
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO ar_entries (
            customer_id, entry_date, entry_type, original_entry_id,
            description, qty, unit_price, amount, note, canceled_reason,
            invoice_id, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
        """,
        (
            customer_id,
            entry_date,
            entry_type,
            original_entry_id,
            description,
            qty,
            unit_price,
            amount,
            note,
            canceled_reason,
            datetime.utcnow().isoformat(),
        ),
    )
    conn.commit()
    return cur.lastrowid


def get_uninvoiced_ar_entries(
    conn: sqlite3.Connection,
    customer_id: int,
    start_date: str,
    end_date: str,
) -> List[sqlite3.Row]:
    """未請求の売掛を期間指定で取得"""
    cur = conn.cursor()
    cur.execute(
        """
        SELECT * FROM ar_entries
        WHERE customer_id = ?
          AND invoice_id IS NULL
          AND entry_date >= ?
          AND entry_date <= ?
        ORDER BY entry_date ASC, id ASC
        """,
        (customer_id, start_date, end_date),
    )
    return cur.fetchall()


def mark_ar_entries_invoiced(conn: sqlite3.Connection, entry_ids: List[int], invoice_id: int) -> None:
    """売掛に請求書IDを付与して『請求済み』にする"""
    if not entry_ids:
        return
    cur = conn.cursor()
    placeholders = ",".join(["?"] * len(entry_ids))
    cur.execute(
        f"UPDATE ar_entries SET invoice_id = ? WHERE id IN ({placeholders})",
        [invoice_id] + entry_ids,
    )
    conn.commit()


def get_ar_entries(
    conn: sqlite3.Connection,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    customer_id: Optional[int] = None,
    uninvoiced_only: bool = False,
) -> List[sqlite3.Row]:
    """売掛一覧（フィルタ対応）"""
    sql = "SELECT * FROM ar_entries WHERE 1=1"
    params: List[object] = []
    if start_date:
        sql += " AND entry_date >= ?"
        params.append(start_date)
    if end_date:
        sql += " AND entry_date <= ?"
        params.append(end_date)
    if customer_id:
        sql += " AND customer_id = ?"
        params.append(customer_id)
    if uninvoiced_only:
        sql += " AND invoice_id IS NULL"
    sql += " ORDER BY entry_date DESC, id DESC"
    cur = conn.cursor()
    cur.execute(sql, params)
    return cur.fetchall()


def get_ar_entry_by_id(conn: sqlite3.Connection, entry_id: int) -> Optional[sqlite3.Row]:
    cur = conn.cursor()
    cur.execute("SELECT * FROM ar_entries WHERE id = ?", (entry_id,))
    return cur.fetchone()


def update_ar_entry(
    conn: sqlite3.Connection,
    entry_id: int,
    entry_date: str,
    description: str,
    qty: float,
    unit_price: float,
    amount: float,
    note: Optional[str] = None,
) -> None:
    """Update an uninvoiced SALE entry. If already invoiced, no-op."""
    cur = conn.cursor()
    # Only allow update when not invoiced and entry_type is SALE
    cur.execute(
        """
        UPDATE ar_entries
        SET entry_date = ?, description = ?, qty = ?, unit_price = ?, amount = ?, note = ?
        WHERE id = ? AND invoice_id IS NULL AND (entry_type IS NULL OR entry_type = 'SALE')
        """,
        (entry_date, description, qty, unit_price, amount, note, entry_id),
    )
    conn.commit()


def delete_ar_entry(conn: sqlite3.Connection, entry_id: int) -> None:
    """Delete an uninvoiced SALE entry. If already invoiced, no-op."""
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM ar_entries WHERE id = ? AND invoice_id IS NULL AND (entry_type IS NULL OR entry_type = 'SALE')",
        (entry_id,),
    )
    conn.commit()


def add_cancel_entry(
    conn: sqlite3.Connection,
    original_entry_id: int,
    cancel_date: str,
    reason: Optional[str] = None,
) -> int:
    """Create a cancel (negative) AR entry that offsets an existing entry.

    Note: This does NOT modify the original entry. The cancel entry will be
    invoiced in the next closing.
    """
    orig = get_ar_entry_by_id(conn, original_entry_id)
    if not orig:
        raise ValueError("元の売掛が見つかりません")
    if (orig["entry_type"] or "SALE") == "CANCEL":
        raise ValueError("取消売掛は取消できません")

    qty = orig["qty"] or 1
    unit = orig["unit_price"] or 0
    amount = orig["amount"] or (qty * unit)

    # Negative entry
    cancel_qty = -abs(qty) if qty else -1
    cancel_unit = unit
    cancel_amount = -abs(amount)

    desc = orig["description"] or ""
    desc = f"取消({original_entry_id}) {desc}".strip()

    return add_ar_entry(
        conn,
        customer_id=int(orig["customer_id"]),
        entry_date=cancel_date,
        description=desc,
        qty=cancel_qty,
        unit_price=cancel_unit,
        amount=cancel_amount,
        note=orig["note"],
        entry_type="CANCEL",
        original_entry_id=original_entry_id,
        canceled_reason=reason,
    )