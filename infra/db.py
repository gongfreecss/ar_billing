"""Database utilities for the AR Billing application.

This module provides helper functions to obtain a SQLite connection
and to perform initial schema setup. If you wish to migrate to a
different database backend in the future, isolate those changes
here.
"""

import json
import sqlite3
from pathlib import Path
from typing import Optional


def _load_db_path(config_path: str = "config.json") -> str:
    """Load the database path from the configuration file.

    Parameters
    ----------
    config_path: str, optional
        Path to the configuration file relative to the project root.
    Returns
    -------
    str
        Absolute path to the SQLite database file.
    """
    config_file = Path(__file__).resolve().parent.parent / config_path
    with config_file.open(encoding="utf-8") as f:
        config = json.load(f)
    db_rel = config.get("database", {}).get("path", "data/app.db")
    db_path = Path(__file__).resolve().parent.parent / db_rel
    # Ensure directory exists
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return str(db_path)


def get_connection(path: Optional[str] = None) -> sqlite3.Connection:
    """Return a SQLite connection to the configured database.

    Parameters
    ----------
    path: Optional[str], optional
        Override the database path. If not provided, the path from
        the configuration file will be used.
    Returns
    -------
    sqlite3.Connection
        A connection object with row factory set to sqlite3.Row.
    """
    db_path = path or _load_db_path()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def create_tables(connection: sqlite3.Connection) -> None:
    """Create the database tables if they do not already exist.

    Parameters
    ----------
    connection: sqlite3.Connection
        An open SQLite connection.
    """
    cursor = connection.cursor()

    # ---- 既存DB向けの簡易マイグレーション ----
    # customers.closing_type が無い場合は追加
    try:
        cursor.execute("PRAGMA table_info(customers)")
        cols = [r["name"] for r in cursor.fetchall()]
        if "closing_type" not in cols:
            cursor.execute("ALTER TABLE customers ADD COLUMN closing_type TEXT DEFAULT 'EOM'")
            connection.commit()
    except Exception:
        # 初回作成時など、まだテーブルが無いケースは無視
        pass
    # Customers
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT,
            name TEXT NOT NULL,
            person TEXT,
            email TEXT,
            tel TEXT,
            zip TEXT,
            addr1 TEXT,
            addr2 TEXT,
            payment_terms_days INTEGER DEFAULT 30,
            closing_type TEXT DEFAULT 'EOM',
            is_active INTEGER DEFAULT 1,
            created_at TEXT,
            updated_at TEXT
        )
        """
    )
    # Invoices
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_no TEXT,
            customer_id INTEGER NOT NULL,
            issue_date TEXT NOT NULL,
            due_date TEXT NOT NULL,
            title TEXT,
            note TEXT,
            subtotal REAL,
            tax REAL,
            total REAL,
            status TEXT,
            created_at TEXT,
            updated_at TEXT,
            FOREIGN KEY (customer_id) REFERENCES customers(id)
        )
        """
    )
    # Invoice items
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS invoice_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_id INTEGER NOT NULL,
            line_no INTEGER,
            description TEXT,
            qty REAL,
            unit_price REAL,
            amount REAL,
            FOREIGN KEY (invoice_id) REFERENCES invoices(id)
        )
        """
    )
    # Payments
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_id INTEGER NOT NULL,
            pay_date TEXT NOT NULL,
            amount REAL,
            memo TEXT,
            created_at TEXT,
            FOREIGN KEY (invoice_id) REFERENCES invoices(id)
        )
        """
    )

    # Accounts receivable entries (受注/売掛)
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS ar_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            entry_date TEXT NOT NULL,
            entry_type TEXT DEFAULT 'SALE',
            original_entry_id INTEGER,
            description TEXT,
            qty REAL,
            unit_price REAL,
            amount REAL,
            note TEXT,
            canceled_reason TEXT,
            invoice_id INTEGER,
            created_at TEXT,
            FOREIGN KEY (customer_id) REFERENCES customers(id),
            FOREIGN KEY (invoice_id) REFERENCES invoices(id)
        )
        """
    )
    connection.commit()

    # ---- ar_entries のマイグレーション（既存DB向け） ----
    try:
        cursor.execute("PRAGMA table_info(ar_entries)")
        cols = [r["name"] for r in cursor.fetchall()]
        if "entry_type" not in cols:
            cursor.execute("ALTER TABLE ar_entries ADD COLUMN entry_type TEXT DEFAULT 'SALE'")
        if "original_entry_id" not in cols:
            cursor.execute("ALTER TABLE ar_entries ADD COLUMN original_entry_id INTEGER")
        if "canceled_reason" not in cols:
            cursor.execute("ALTER TABLE ar_entries ADD COLUMN canceled_reason TEXT")
        connection.commit()
    except Exception:
        pass