"""Customer management UI for the AR Billing application.

Provides a list of customers and a simple form to add or edit
customer information. Minimal validation is performed; feel free
to extend it to suit your needs.
"""

import tkinter as tk
from tkinter import ttk, messagebox

from ..domain.models import Customer
from ..infra import repositories


class CustomersFrame(ttk.Frame):
    """Frame for listing and editing customers."""

    def __init__(self, parent, conn, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.conn = conn
        # Left pane: list of customers
        self.tree = ttk.Treeview(self, columns=("code", "name", "person", "tel"), show="headings")
        for col, text in zip(self.tree["columns"], ["コード", "名称", "担当者", "電話"]):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=100)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.pack(side="left", fill="y", padx=(0, 5), pady=5)

        # Right pane: form
        form_frame = ttk.Frame(self)
        form_frame.pack(side="left", fill="both", expand=True, pady=5)
        labels = ["コード", "名称", "担当者", "メール", "電話", "郵便番号", "住所1", "住所2", "支払条件(日)", "締日区分", "有効"]
        self.entries = {}
        for i, label in enumerate(labels):
            ttk.Label(form_frame, text=label).grid(row=i, column=0, sticky="e", pady=2)
            if label == "有効":
                var = tk.BooleanVar(value=True)
                entry = ttk.Checkbutton(form_frame, variable=var)
                self.entries[label] = var
                entry.grid(row=i, column=1, sticky="w", pady=2)
            elif label == "締日区分":
                var = tk.StringVar(value="EOM")
                combo = ttk.Combobox(form_frame, textvariable=var, state="readonly", width=12)
                combo["values"] = ["20", "EOM"]
                combo.grid(row=i, column=1, sticky="w", pady=2)
                self.entries[label] = var
            else:
                entry = ttk.Entry(form_frame)
                entry.grid(row=i, column=1, sticky="ew", pady=2)
                self.entries[label] = entry
        form_frame.columnconfigure(1, weight=1)

        # Buttons
        button_frame = ttk.Frame(form_frame)
        button_frame.grid(row=len(labels), column=0, columnspan=2, pady=10)
        ttk.Button(button_frame, text="新規", command=self._new_customer).pack(side="left", padx=5)
        ttk.Button(button_frame, text="保存", command=self._save_customer).pack(side="left", padx=5)
        ttk.Button(button_frame, text="更新", command=self._load_customers).pack(side="left", padx=5)

        self._selected_id = None
        self._load_customers()

    def _load_customers(self):
        """Load customers into the treeview."""
        for row in self.tree.get_children():
            self.tree.delete(row)
        for customer in repositories.get_customers(self.conn, active_only=False):
            self.tree.insert("", "end", iid=str(customer.id), values=(customer.code or "", customer.name, customer.person or "", customer.tel or ""))

    def _new_customer(self):
        """Clear form for a new customer."""
        self._selected_id = None
        for key, widget in self.entries.items():
            if isinstance(widget, tk.BooleanVar):
                widget.set(True)
            elif isinstance(widget, tk.StringVar):
                widget.set("EOM")
            else:
                widget.delete(0, tk.END)

    def _on_select(self, event):
        """Populate form when a customer is selected."""
        selection = self.tree.selection()
        if not selection:
            return
        cid = int(selection[0])
        customer = repositories.get_customer_by_id(self.conn, cid)
        if not customer:
            return
        self._selected_id = customer.id
        self.entries["コード"].delete(0, tk.END)
        self.entries["コード"].insert(0, customer.code or "")
        self.entries["名称"].delete(0, tk.END)
        self.entries["名称"].insert(0, customer.name or "")
        self.entries["担当者"].delete(0, tk.END)
        self.entries["担当者"].insert(0, customer.person or "")
        self.entries["メール"].delete(0, tk.END)
        self.entries["メール"].insert(0, customer.email or "")
        self.entries["電話"].delete(0, tk.END)
        self.entries["電話"].insert(0, customer.tel or "")
        self.entries["郵便番号"].delete(0, tk.END)
        self.entries["郵便番号"].insert(0, customer.zip or "")
        self.entries["住所1"].delete(0, tk.END)
        self.entries["住所1"].insert(0, customer.addr1 or "")
        self.entries["住所2"].delete(0, tk.END)
        self.entries["住所2"].insert(0, customer.addr2 or "")
        self.entries["支払条件(日)"].delete(0, tk.END)
        self.entries["支払条件(日)"].insert(0, str(customer.payment_terms_days))
        if isinstance(self.entries.get("締日区分"), tk.StringVar):
            self.entries["締日区分"].set(getattr(customer, "closing_type", "EOM") or "EOM")
        self.entries["有効"].set(customer.is_active)

    def _save_customer(self):
        """Create or update a customer."""
        try:
            name = self.entries["名称"].get().strip()
            if not name:
                messagebox.showwarning("必須項目", "名称は必須です")
                return
            customer = Customer(
                id=self._selected_id,
                code=self.entries["コード"].get().strip() or None,
                name=name,
                person=self.entries["担当者"].get().strip() or None,
                email=self.entries["メール"].get().strip() or None,
                tel=self.entries["電話"].get().strip() or None,
                zip=self.entries["郵便番号"].get().strip() or None,
                addr1=self.entries["住所1"].get().strip() or None,
                addr2=self.entries["住所2"].get().strip() or None,
                payment_terms_days=int(self.entries["支払条件(日)"].get() or 30),
                closing_type=self.entries["締日区分"].get() if isinstance(self.entries.get("締日区分"), tk.StringVar) else "EOM",
                is_active=self.entries["有効"].get(),
            )
            if customer.id:
                repositories.update_customer(self.conn, customer)
            else:
                new_id = repositories.add_customer(self.conn, customer)
                self._selected_id = new_id
            self._load_customers()
            messagebox.showinfo("保存", "顧客情報を保存しました")
        except Exception as ex:
            messagebox.showerror("エラー", str(ex))