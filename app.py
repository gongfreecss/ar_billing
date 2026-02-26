"""Main entry point for the AR Billing application.

This script initializes the database, launches the Tkinter GUI and
provides the overall navigation between the various functional
areas: dashboard, customers, invoice creation, invoice list and
payment registration.
"""

import tkinter as tk
from tkinter import ttk

# Optional: modern theme
try:
    import ttkbootstrap as tb  # type: ignore

    _TB_AVAILABLE = True
except Exception:
    tb = None
    _TB_AVAILABLE = False

from .infra import db
from .infra import repositories
from .ui.dashboard import DashboardFrame
from .ui.customers import CustomersFrame
from .ui.invoice_create import InvoiceCreateFrame
from .ui.invoice_list import InvoiceListFrame
from .ui.payment import PaymentFrame
from .ui.ar_entry import ArEntryFrame
from .ui.ar_list import ArListFrame
from .ui.closing import ClosingFrame


def main():
    # Initialize database
    conn = db.get_connection()
    db.create_tables(conn)

    # Create main window
    if _TB_AVAILABLE:
        root = tb.Window(themename="flatly")
    else:
        root = tk.Tk()
    root.title("売掛管理・請求書発行システム")
    root.geometry("900x600")
    # Notebook for tabs
    notebook = ttk.Notebook(root)
    notebook.pack(fill="both", expand=True)

    # Create frames
    dashboard = DashboardFrame(notebook, conn)
    customers = CustomersFrame(notebook, conn)
    invoice_create = InvoiceCreateFrame(notebook, conn)
    invoice_list = InvoiceListFrame(notebook, conn)
    payment = PaymentFrame(notebook, conn)
    ar_entry = ArEntryFrame(notebook, conn)
    ar_list = ArListFrame(notebook, conn)
    closing = ClosingFrame(notebook, conn)

    # Add tabs
    notebook.add(dashboard, text="ダッシュボード")
    notebook.add(customers, text="顧客管理")
    notebook.add(invoice_create, text="請求書作成")
    notebook.add(invoice_list, text="請求書一覧")
    notebook.add(payment, text="入金登録")
    notebook.add(ar_entry, text="売掛登録")
    notebook.add(ar_list, text="売掛一覧")
    notebook.add(closing, text="締め処理")

    # Refresh dashboard when activated
    def on_tab_change(event):
        selected_tab = event.widget.select()
        widget = event.widget.nametowidget(selected_tab)
        if isinstance(widget, DashboardFrame):
            widget.refresh()
        if isinstance(widget, InvoiceCreateFrame):
            # 顧客コンボを最新化
            try:
                widget._load_customers()
            except Exception:
                pass
        if isinstance(widget, ArEntryFrame):
            try:
                widget._load_customers()
            except Exception:
                pass
        if isinstance(widget, ArListFrame):
            try:
                widget.refresh()
            except Exception:
                pass

    notebook.bind("<<NotebookTabChanged>>", on_tab_change)
    root.mainloop()


if __name__ == "__main__":
    main()