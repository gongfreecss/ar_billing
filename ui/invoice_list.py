"""Invoice list UI for the AR Billing application.

Displays invoices within a date range and allows filtering by status.
Provides actions to view the outstanding balance and regenerate the
invoice PDF.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date
from pathlib import Path
import json
from datetime import date

from ..infra import repositories
from ..domain import services
from ..reports import invoice_pdf


class InvoiceListFrame(ttk.Frame):
    """Frame for listing invoices and performing actions."""

    def __init__(self, parent, conn, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.conn = conn
        # Load config
        config_path = Path(__file__).resolve().parent.parent / "config.json"
        with config_path.open(encoding="utf-8") as f:
            self.config = json.load(f)

        # Filters
        filters_frame = ttk.Frame(self)
        filters_frame.pack(fill="x", pady=5)
        ttk.Label(filters_frame, text="開始日").pack(side="left")
        self.start_var = tk.StringVar(value=date.today().replace(day=1).isoformat())
        ttk.Entry(filters_frame, textvariable=self.start_var, width=12).pack(side="left", padx=2)
        ttk.Label(filters_frame, text="終了日").pack(side="left")
        self.end_var = tk.StringVar(value=date.today().isoformat())
        ttk.Entry(filters_frame, textvariable=self.end_var, width=12).pack(side="left", padx=2)
        ttk.Label(filters_frame, text="状態").pack(side="left")
        self.status_var = tk.StringVar(value="")
        self.status_combo = ttk.Combobox(filters_frame, textvariable=self.status_var, width=10, state="readonly")
        self.status_combo["values"] = ["", "draft", "sent", "partial", "paid", "void"]
        self.status_combo.pack(side="left", padx=2)
        ttk.Button(filters_frame, text="検索", command=self._load_invoices).pack(side="left", padx=5)

        # Treeview
        self.tree = ttk.Treeview(self, columns=("invoice_no", "customer", "issue_date", "due_date", "total", "status", "remaining"), show="headings")
        headers = ["請求番号", "顧客", "請求日", "支払期限", "合計", "状態", "残高"]
        for col, text in zip(self.tree["columns"], headers):
            self.tree.heading(col, text=text)
            if col == "customer":
                self.tree.column(col, width=150)
            else:
                self.tree.column(col, width=80)
        self.tree.pack(fill="both", expand=True)

        # Buttons
        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill="x", pady=5)
        ttk.Button(btn_frame, text="PDF再生成", command=self._regen_pdf).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="入金登録", command=self._go_to_payments).pack(side="left", padx=5)

        self._load_invoices()

    def _load_invoices(self):
        """Load invoices from the database based on filters."""
        for row in self.tree.get_children():
            self.tree.delete(row)
        start = self.start_var.get().strip() or None
        end = self.end_var.get().strip() or None
        status = self.status_var.get().strip() or None
        invoices = repositories.get_invoices(self.conn, start_date=start, end_date=end, status=status)
        for inv in invoices:
            # Lookup customer name
            cust = repositories.get_customer_by_id(self.conn, inv.customer_id)
            customer_name = cust.name if cust else "" 
            remaining = services.compute_remaining_balance(self.conn, inv.id)
            self.tree.insert(
                "",
                "end",
                iid=str(inv.id),
                values=(
                    inv.invoice_no,
                    customer_name,
                    inv.issue_date.isoformat(),
                    inv.due_date.isoformat(),
                    f"{inv.total:.0f}",
                    inv.status,
                    f"{remaining:.0f}",
                ),
            )

    def _selected_invoice(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("選択", "操作する請求書を選択してください")
            return None
        iid = int(sel[0])
        return repositories.get_invoice_with_items(self.conn, iid)

    def _regen_pdf(self):
        """Regenerate the PDF for the selected invoice."""
        selection = self._selected_invoice()
        if not selection:
            return
        invoice, items = selection
        cust = repositories.get_customer_by_id(self.conn, invoice.customer_id)
        issue = invoice.issue_date
        pdf_dir = Path(__file__).resolve().parent.parent / "data" / "invoices" / issue.strftime("%Y") / issue.strftime("%m")
        pdf_filename = f"{invoice.invoice_no}.pdf"
        pdf_path = pdf_dir / pdf_filename
        invoice_pdf.generate_invoice_pdf(invoice, cust, items, self.config, str(pdf_path))
        messagebox.showinfo("PDF生成", f"PDFを再生成しました:\n{pdf_path}")

    def _go_to_payments(self):
        """Show payment registration form for the selected invoice.
        Note: This method can be extended to open the payments tab and pre-select the invoice.
        """
        selection = self._selected_invoice()
        if not selection:
            return
        invoice, _ = selection
        messagebox.showinfo("入金登録", f"請求書 {invoice.invoice_no} の入金登録を行ってください。\n支払画面タブで処理を続けます。")