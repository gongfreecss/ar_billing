"""Invoice creation UI for the AR Billing application.

Allows the user to select a customer, enter invoice header
information and add line items. When saved, the invoice is stored in
the database and a PDF is generated to the invoices folder.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date
import json
from pathlib import Path

from ..domain.models import Invoice, InvoiceItem
from ..domain import services
from ..infra import repositories
from ..infra import db
from ..reports import invoice_pdf


class InvoiceCreateFrame(ttk.Frame):
    """Frame for creating new invoices."""

    def __init__(self, parent, conn, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.conn = conn
        # Load configuration
        config_path = Path(__file__).resolve().parent.parent / "config.json"
        with config_path.open(encoding="utf-8") as f:
            self.config = json.load(f)

        # Customer selection
        ttk.Label(self, text="顧客").grid(row=0, column=0, sticky="e", pady=2)
        self.customer_var = tk.StringVar()
        self.customer_combo = ttk.Combobox(self, textvariable=self.customer_var, state="readonly")
        self.customer_combo.grid(row=0, column=1, sticky="ew", pady=2)
        self._load_customers()

        # Issue date and due date (read-only due to auto calculation)
        ttk.Label(self, text="請求日").grid(row=1, column=0, sticky="e", pady=2)
        self.issue_var = tk.StringVar(value=date.today().isoformat())
        self.issue_entry = ttk.Entry(self, textvariable=self.issue_var, state="readonly")
        self.issue_entry.grid(row=1, column=1, sticky="ew", pady=2)
        ttk.Label(self, text="支払期限").grid(row=2, column=0, sticky="e", pady=2)
        # Due date will be recalculated based on issue date and customer's payment terms
        self.due_var = tk.StringVar(value=date.today().isoformat())
        self.due_entry = ttk.Entry(self, textvariable=self.due_var, state="readonly")
        self.due_entry.grid(row=2, column=1, sticky="ew", pady=2)

        # Title and note
        ttk.Label(self, text="件名").grid(row=3, column=0, sticky="e", pady=2)
        self.title_entry = ttk.Entry(self)
        self.title_entry.grid(row=3, column=1, sticky="ew", pady=2)
        ttk.Label(self, text="備考").grid(row=4, column=0, sticky="ne", pady=2)
        self.note_text = tk.Text(self, height=4)
        self.note_text.grid(row=4, column=1, sticky="ew", pady=2)

        # Items section
        ttk.Label(self, text="明細").grid(row=5, column=0, sticky="ne", pady=2)
        items_frame = ttk.Frame(self)
        items_frame.grid(row=5, column=1, sticky="nsew", pady=2)
        self.items_tree = ttk.Treeview(items_frame, columns=("desc", "qty", "unit_price", "amount"), show="headings", selectmode="browse")
        for col, text in zip(self.items_tree["columns"], ["品目", "数量", "単価", "金額"]):
            self.items_tree.heading(col, text=text)
            self.items_tree.column(col, width=80)
        self.items_tree.pack(side="top", fill="x")

        # Item entry controls
        entry_frame = ttk.Frame(items_frame)
        entry_frame.pack(side="top", fill="x", pady=5)
        self.desc_entry = ttk.Entry(entry_frame)
        self.desc_entry.grid(row=0, column=0, sticky="ew", padx=2)
        self.qty_entry = ttk.Entry(entry_frame, width=6)
        self.qty_entry.grid(row=0, column=1, sticky="ew", padx=2)
        self.unit_entry = ttk.Entry(entry_frame, width=8)
        self.unit_entry.grid(row=0, column=2, sticky="ew", padx=2)
        ttk.Button(entry_frame, text="追加", command=self._add_item).grid(row=0, column=3, padx=2)
        entry_frame.columnconfigure(0, weight=1)

        # Totals display
        totals_frame = ttk.Frame(self)
        totals_frame.grid(row=6, column=1, sticky="e", pady=5)
        self.subtotal_var = tk.StringVar(value="0")
        self.tax_var = tk.StringVar(value="0")
        self.total_var = tk.StringVar(value="0")
        ttk.Label(totals_frame, text="小計:").grid(row=0, column=0, sticky="e")
        ttk.Label(totals_frame, textvariable=self.subtotal_var).grid(row=0, column=1, sticky="w")
        ttk.Label(totals_frame, text="消費税:").grid(row=1, column=0, sticky="e")
        ttk.Label(totals_frame, textvariable=self.tax_var).grid(row=1, column=1, sticky="w")
        ttk.Label(totals_frame, text="合計:").grid(row=2, column=0, sticky="e")
        ttk.Label(totals_frame, textvariable=self.total_var, font=("TkDefaultFont", 11, "bold")).grid(row=2, column=1, sticky="w")

        # Buttons
        btn_frame = ttk.Frame(self)
        btn_frame.grid(row=7, column=0, columnspan=2, pady=10)
        ttk.Button(btn_frame, text="保存", command=self._save_invoice).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="クリア", command=self._clear_form).pack(side="left", padx=5)

        self.rowconfigure(5, weight=1)
        self.columnconfigure(1, weight=1)

        self._items: list[InvoiceItem] = []
        self._update_due_date()

    def _load_customers(self):
        """Populate the customer combo box."""
        customers = repositories.get_customers(self.conn)
        self.customer_combo["values"] = [f"{c.id}: {c.name}" for c in customers]
        if customers:
            self.customer_combo.current(0)

    def _update_due_date(self):
        """Recalculate due date based on issue date and selected customer."""
        try:
            issue = date.fromisoformat(self.issue_var.get())
        except ValueError:
            issue = date.today()
        # Determine payment terms from selected customer
        payment_days = self.config.get("invoice", {}).get("payment_terms_days", 30)
        sel = self.customer_var.get()
        if sel:
            cid = int(sel.split(":")[0])
            cust = repositories.get_customer_by_id(self.conn, cid)
            if cust:
                payment_days = cust.payment_terms_days
        due = services.calculate_due_date(issue, payment_days)
        self.due_var.set(due.isoformat())

    def _add_item(self):
        """Add a line item to the invoice."""
        desc = self.desc_entry.get().strip()
        try:
            qty = float(self.qty_entry.get().strip()) if self.qty_entry.get().strip() else 1.0
            unit_price = float(self.unit_entry.get().strip()) if self.unit_entry.get().strip() else 0.0
        except ValueError:
            messagebox.showwarning("入力エラー", "数量と単価は数字で入力してください")
            return
        if not desc:
            messagebox.showwarning("入力エラー", "品目を入力してください")
            return
        amount = qty * unit_price
        item = InvoiceItem(description=desc, qty=qty, unit_price=unit_price, amount=amount)
        self._items.append(item)
        self.items_tree.insert("", "end", values=(desc, f"{qty:g}", f"{unit_price:g}", f"{amount:g}"))
        self.desc_entry.delete(0, tk.END)
        self.qty_entry.delete(0, tk.END)
        self.unit_entry.delete(0, tk.END)
        self._recalculate_totals()

    def _recalculate_totals(self):
        """Recalculate subtotal, tax and total and update the UI."""
        tax_rate = self.config.get("invoice", {}).get("tax_rate", 0.1)
        subtotal, tax, total = services.calculate_invoice_amounts(self._items, tax_rate)
        self.subtotal_var.set(f"{subtotal:.0f}")
        self.tax_var.set(f"{tax:.0f}")
        self.total_var.set(f"{total:.0f}")

    def _clear_form(self):
        """Clear the form for a new invoice."""
        self.customer_combo.current(0) if self.customer_combo["values"] else None
        self.issue_var.set(date.today().isoformat())
        self._update_due_date()
        self.title_entry.delete(0, tk.END)
        self.note_text.delete("1.0", tk.END)
        for row in self.items_tree.get_children():
            self.items_tree.delete(row)
        self._items.clear()
        self._recalculate_totals()

    def _save_invoice(self):
        """Save the invoice to the database and generate the PDF."""
        if not self.customer_var.get():
            messagebox.showwarning("必須項目", "顧客を選択してください")
            return
        if not self._items:
            messagebox.showwarning("必須項目", "明細を1つ以上追加してください")
            return
        cid = int(self.customer_var.get().split(":")[0])
        customer = repositories.get_customer_by_id(self.conn, cid)
        if not customer:
            messagebox.showerror("エラー", "選択した顧客が見つかりません")
            return
        try:
            issue = date.fromisoformat(self.issue_var.get())
        except ValueError:
            issue = date.today()
        # Generate invoice number
        invoice_no = services.generate_invoice_number(self.conn, issue)
        subtotal, tax, total = services.calculate_invoice_amounts(self._items, self.config.get("invoice", {}).get("tax_rate", 0.1))
        inv = Invoice(
            invoice_no=invoice_no,
            customer_id=customer.id,
            issue_date=issue,
            due_date=date.fromisoformat(self.due_var.get()),
            title=self.title_entry.get().strip() or None,
            note=self.note_text.get("1.0", tk.END).strip() or None,
            subtotal=subtotal,
            tax=tax,
            total=total,
            status="sent",
        )
        invoice_id = repositories.add_invoice(self.conn, inv, self._items)
        # Generate PDF
        pdf_dir = Path(__file__).resolve().parent.parent / "data" / "invoices" / issue.strftime("%Y") / issue.strftime("%m")
        pdf_filename = f"{invoice_no}.pdf"
        pdf_path = pdf_dir / pdf_filename
        invoice_pdf.generate_invoice_pdf(inv, customer, self._items, self.config, str(pdf_path))
        messagebox.showinfo("保存完了", f"請求書を登録しPDFを生成しました:\n{pdf_path}")
        # Reset form
        self._clear_form()