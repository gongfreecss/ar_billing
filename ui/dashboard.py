"""Dashboard view for the AR Billing application.

Displays simple summary statistics such as total invoice amount,
total outstanding receivables and number of overdue invoices. This
view is intended to provide a quick overview of the current state
of accounts.
"""

import tkinter as tk
from tkinter import ttk
from datetime import date

from ..infra import repositories
from ..domain import services


class DashboardFrame(ttk.Frame):
    """Dashboard frame displaying high-level metrics."""

    def __init__(self, parent, conn, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.conn = conn
        self.total_label = ttk.Label(self, text="今月の請求合計: 0 円", font=("TkDefaultFont", 12))
        self.total_label.pack(anchor="w", pady=5)
        self.outstanding_label = ttk.Label(self, text="未入金合計: 0 円", font=("TkDefaultFont", 12))
        self.outstanding_label.pack(anchor="w", pady=5)
        self.overdue_label = ttk.Label(self, text="期限超過件数: 0", font=("TkDefaultFont", 12))
        self.overdue_label.pack(anchor="w", pady=5)
        self.refresh()

    def refresh(self):
        """Refresh the dashboard statistics from the database."""
        today = date.today()
        start_of_month = today.replace(day=1).isoformat()
        end_of_month = today.isoformat()
        invoices = repositories.get_invoices(self.conn, start_date=start_of_month, end_date=end_of_month)
        total_amount = sum(inv.total for inv in invoices)
        outstanding_total = 0
        overdue_count = 0
        for inv in invoices:
            remaining = services.compute_remaining_balance(self.conn, inv.id)
            if remaining > 0:
                outstanding_total += remaining
                if inv.due_date < today:
                    overdue_count += 1
        self.total_label.config(text=f"今月の請求合計: {total_amount:.0f} 円")
        self.outstanding_label.config(text=f"未入金合計: {outstanding_total:.0f} 円")
        self.overdue_label.config(text=f"期限超過件数: {overdue_count}")