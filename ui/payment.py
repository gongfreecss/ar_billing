"""Payment registration UI for the AR Billing application.

Allows the user to select an invoice with an outstanding balance
and register a payment. It automatically updates the invoice
status to 'partial' or 'paid' depending on whether the full
amount has been settled.
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date

from ..domain.models import Payment
from ..infra import repositories
from ..domain import services
from .widgets import make_date_entry


class PaymentFrame(ttk.Frame):
    """Frame for registering payments against invoices."""

    def __init__(self, parent, conn, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.conn = conn
        # Invoice selection
        ttk.Label(self, text="請求書").grid(row=0, column=0, sticky="e", pady=2)
        self.invoice_var = tk.StringVar()
        self.invoice_combo = ttk.Combobox(self, textvariable=self.invoice_var, state="readonly", width=40)
        self.invoice_combo.grid(row=0, column=1, sticky="ew", pady=2)
        self.invoice_combo.bind("<<ComboboxSelected>>", lambda e: self._update_amounts())

        # Payment date
        ttk.Label(self, text="入金日").grid(row=1, column=0, sticky="e", pady=2)
        self.pay_date_var = tk.StringVar(value=date.today().isoformat())
        make_date_entry(self, self.pay_date_var, width=12).grid(row=1, column=1, sticky="w", pady=2)

        # Amount fields
        ttk.Label(self, text="請求残高").grid(row=2, column=0, sticky="e", pady=2)
        self.remaining_var = tk.StringVar(value="0")
        ttk.Label(self, textvariable=self.remaining_var).grid(row=2, column=1, sticky="w", pady=2)

        ttk.Label(self, text="入金額").grid(row=3, column=0, sticky="e", pady=2)
        self.amount_entry = ttk.Entry(self)
        self.amount_entry.grid(row=3, column=1, sticky="w", pady=2)

        # Memo
        ttk.Label(self, text="メモ").grid(row=4, column=0, sticky="ne", pady=2)
        self.memo_text = tk.Text(self, height=3)
        self.memo_text.grid(row=4, column=1, sticky="ew", pady=2)

        # Buttons
        btn_frame = ttk.Frame(self)
        btn_frame.grid(row=5, column=0, columnspan=2, pady=10)
        ttk.Button(btn_frame, text="保存", command=self._save_payment).pack(side="left", padx=5)
        ttk.Button(btn_frame, text="更新", command=self._load_invoices).pack(side="left", padx=5)

        self.columnconfigure(1, weight=1)

        # remaining_var / amount_entry を作ってから読み込み（順序が大事）
        self._load_invoices()

    def _load_invoices(self):
        """Populate the invoice combo with invoices that have outstanding balances."""
        invoices = repositories.get_invoices(self.conn)
        options = []
        for inv in invoices:
            remaining = services.compute_remaining_balance(self.conn, inv.id)
            if remaining > 0 and inv.status not in ("void",):
                cust = repositories.get_customer_by_id(self.conn, inv.customer_id)
                customer_name = cust.name if cust else ""
                options.append(f"{inv.id}:{inv.invoice_no} ({customer_name})")
        self.invoice_combo["values"] = options
        if options:
            self.invoice_combo.current(0)
            self._update_amounts()
        else:
            self.remaining_var.set("0")
            self.amount_entry.delete(0, tk.END)

    def _update_amounts(self):
        """Update the remaining amount display when invoice changes."""
        sel = self.invoice_var.get()
        if not sel:
            return
        invoice_id = int(sel.split(":")[0])
        remaining = services.compute_remaining_balance(self.conn, invoice_id)
        self.remaining_var.set(f"{remaining:.0f}")
        # Suggest full amount as payment
        self.amount_entry.delete(0, tk.END)
        self.amount_entry.insert(0, f"{remaining:.0f}")

    def _save_payment(self):
        """Save a payment and update invoice status accordingly."""
        if not self.invoice_var.get():
            messagebox.showwarning("必須項目", "請求書を選択してください")
            return
        try:
            invoice_id = int(self.invoice_var.get().split(":")[0])
        except ValueError:
            messagebox.showerror("エラー", "請求書IDを解析できません")
            return
        try:
            amount = float(self.amount_entry.get().strip())
        except ValueError:
            messagebox.showwarning("入力エラー", "入金額は数字で入力してください")
            return
        if amount <= 0:
            messagebox.showwarning("入力エラー", "入金額は正の数で入力してください")
            return
        try:
            pay_date = date.fromisoformat(self.pay_date_var.get())
        except ValueError:
            pay_date = date.today()
        memo = self.memo_text.get("1.0", tk.END).strip() or None
        payment = Payment(invoice_id=invoice_id, pay_date=pay_date, amount=amount, memo=memo)
        repositories.add_payment(self.conn, payment)
        # Update invoice status
        remaining = services.compute_remaining_balance(self.conn, invoice_id)
        if remaining <= 0:
            repositories.update_invoice_status(self.conn, invoice_id, "paid")
        else:
            repositories.update_invoice_status(self.conn, invoice_id, "partial")
        messagebox.showinfo("保存", "入金情報を保存しました")
        self._load_invoices()