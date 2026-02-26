"""売掛（受注）登録画面。

受注の都度、売掛データ（ar_entries）を登録します。
締め処理でまとめて請求書を発行する運用を想定しています。

※ DateEntry の▼がテーマによって表示されないケースがあるため、
   widgets.make_date_entry()（入力欄＋📅ボタン）を採用しています。
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date

from ..infra import repositories
from .widgets import make_date_entry


class ArEntryFrame(ttk.Frame):
    def __init__(self, parent, conn, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.conn = conn

        ttk.Label(self, text="顧客").grid(row=0, column=0, sticky="e", pady=2)
        self.customer_var = tk.StringVar()
        self.customer_combo = ttk.Combobox(
            self, textvariable=self.customer_var, state="readonly", width=40
        )
        self.customer_combo.grid(row=0, column=1, sticky="ew", pady=2)

        ttk.Label(self, text="受注日").grid(row=1, column=0, sticky="e", pady=2)
        self.date_var = tk.StringVar(value=date.today().isoformat())
        self.date_widget = make_date_entry(self, self.date_var, width=12)
        self.date_widget.grid(row=1, column=1, sticky="w", pady=2)

        ttk.Label(self, text="品目/摘要").grid(row=2, column=0, sticky="e", pady=2)
        self.desc_entry = ttk.Entry(self)
        self.desc_entry.grid(row=2, column=1, sticky="ew", pady=2)

        ttk.Label(self, text="数量").grid(row=3, column=0, sticky="e", pady=2)
        self.qty_entry = ttk.Entry(self, width=10)
        self.qty_entry.grid(row=3, column=1, sticky="w", pady=2)
        self.qty_entry.insert(0, "1")

        ttk.Label(self, text="単価").grid(row=4, column=0, sticky="e", pady=2)
        self.unit_entry = ttk.Entry(self, width=10)
        self.unit_entry.grid(row=4, column=1, sticky="w", pady=2)
        self.unit_entry.insert(0, "0")

        ttk.Label(self, text="メモ").grid(row=5, column=0, sticky="ne", pady=2)
        self.note_text = tk.Text(self, height=3)
        self.note_text.grid(row=5, column=1, sticky="ew", pady=2)

        btn = ttk.Frame(self)
        btn.grid(row=6, column=0, columnspan=2, pady=10)
        ttk.Button(btn, text="保存", command=self._save).pack(side="left", padx=5)
        ttk.Button(btn, text="更新", command=self._load_customers).pack(side="left", padx=5)

        self.columnconfigure(1, weight=1)
        self._load_customers()

    def _load_customers(self):
        customers = repositories.get_customers(self.conn)
        self.customer_combo["values"] = [f"{c.id}: {c.name}" for c in customers]
        if customers:
            self.customer_combo.current(0)

    def _save(self):
        if not self.customer_var.get():
            messagebox.showwarning("必須", "顧客を選択してください")
            return

        try:
            customer_id = int(self.customer_var.get().split(":")[0])
        except Exception:
            messagebox.showerror("エラー", "顧客IDを解析できません")
            return

        entry_date = self.date_var.get().strip()
        desc = self.desc_entry.get().strip()
        if not desc:
            messagebox.showwarning("必須", "品目/摘要を入力してください")
            return

        try:
            qty = float(self.qty_entry.get().strip() or "1")
            unit = float(self.unit_entry.get().strip() or "0")
        except Exception:
            messagebox.showwarning("入力", "数量・単価は数値で入力してください")
            return

        amount = qty * unit
        note = self.note_text.get("1.0", tk.END).strip() or None

        repositories.add_ar_entry(self.conn, customer_id, entry_date, desc, qty, unit, amount, note)
        messagebox.showinfo("保存", "売掛（受注）を登録しました")

        self.desc_entry.delete(0, tk.END)
        self.qty_entry.delete(0, tk.END)
        self.qty_entry.insert(0, "1")
        self.unit_entry.delete(0, tk.END)
        self.unit_entry.insert(0, "0")
        self.note_text.delete("1.0", tk.END)
