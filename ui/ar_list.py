"""売掛（受注）一覧画面。

方針:
- 未請求（invoice_id IS NULL）の売掛は「編集」「削除」可能
- 請求済み（invoice_id NOT NULL）の売掛は削除/編集不可
  代わりに「取消売掛」を追加して相殺（A案＋取消売掛方式）
"""

import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date

from ..infra import repositories
from .widgets import make_date_entry


class ArListFrame(ttk.Frame):
    def __init__(self, parent, conn, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.conn = conn

        # --- Filter bar ---
        top = ttk.Frame(self)
        top.pack(fill="x", pady=6)

        ttk.Label(top, text="開始").pack(side="left")
        self.start_var = tk.StringVar(value=date.today().replace(day=1).isoformat())
        make_date_entry(top, self.start_var, width=12).pack(side="left", padx=2)

        ttk.Label(top, text="終了").pack(side="left")
        self.end_var = tk.StringVar(value=date.today().isoformat())
        make_date_entry(top, self.end_var, width=12).pack(side="left", padx=2)

        self.uninv_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="未請求のみ", variable=self.uninv_var).pack(side="left", padx=8)
        ttk.Button(top, text="更新", command=self.refresh).pack(side="left", padx=5)

        # --- Table ---
        cols = ("date", "type", "customer", "desc", "qty", "unit", "amount", "invoice")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", selectmode="browse")
        headings = {
            "date": ("日付", 92),
            "type": ("区分", 60),
            "customer": ("顧客", 170),
            "desc": ("摘要", 320),
            "qty": ("数量", 70),
            "unit": ("単価", 80),
            "amount": ("金額", 90),
            "invoice": ("請求書", 90),
        }
        for c in cols:
            text, w = headings[c]
            self.tree.heading(c, text=text)
            self.tree.column(c, width=w)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._update_button_state())

        # --- Buttons & summary ---
        bottom = ttk.Frame(self)
        bottom.pack(fill="x", pady=8)

        btns = ttk.Frame(bottom)
        btns.pack(side="left")
        self.btn_edit = ttk.Button(btns, text="編集", command=self._edit_selected)
        self.btn_edit.pack(side="left", padx=3)
        self.btn_delete = ttk.Button(btns, text="削除", command=self._delete_selected)
        self.btn_delete.pack(side="left", padx=3)
        self.btn_cancel = ttk.Button(btns, text="取消売掛", command=self._cancel_selected)
        self.btn_cancel.pack(side="left", padx=3)

        sum_box = ttk.Frame(bottom)
        sum_box.pack(side="right")
        self.sum_var = tk.StringVar(value="0")
        ttk.Label(sum_box, text="合計(表示分): ").pack(side="left")
        ttk.Label(sum_box, textvariable=self.sum_var).pack(side="left")

        self.refresh()

    # --- helpers ---
    def _selected_entry_id(self) -> int | None:
        sel = self.tree.selection()
        if not sel:
            return None
        try:
            return int(sel[0])  # iid を entry_id にしている
        except Exception:
            return None

    def _get_selected_row(self):
        entry_id = self._selected_entry_id()
        if not entry_id:
            return None
        return repositories.get_ar_entry_by_id(self.conn, entry_id)

    def _update_button_state(self):
        row = self._get_selected_row()
        if not row:
            self.btn_edit.state(["disabled"])
            self.btn_delete.state(["disabled"])
            self.btn_cancel.state(["disabled"])
            return

        invoiced = bool(row["invoice_id"])
        etype = (row["entry_type"] or "SALE").upper()
        is_sale = etype != "CANCEL"

        # 未請求のSALEだけ編集・削除可
        if (not invoiced) and is_sale:
            self.btn_edit.state(["!disabled"])
            self.btn_delete.state(["!disabled"])
        else:
            self.btn_edit.state(["disabled"])
            self.btn_delete.state(["disabled"])

        # 取消売掛は「元がSALE」の行だけ
        if is_sale:
            self.btn_cancel.state(["!disabled"])
        else:
            self.btn_cancel.state(["disabled"])

    # --- actions ---
    def refresh(self):
        for r in self.tree.get_children():
            self.tree.delete(r)

        start = self.start_var.get().strip() or None
        end = self.end_var.get().strip() or None
        rows = repositories.get_ar_entries(
            self.conn,
            start_date=start,
            end_date=end,
            uninvoiced_only=self.uninv_var.get(),
        )

        total = 0.0
        for row in rows:
            cust = repositories.get_customer_by_id(self.conn, row["customer_id"])
            cname = cust.name if cust else ""
            total += row["amount"] or 0

            etype = (row["entry_type"] or "SALE").upper()
            etype_label = "取消" if etype == "CANCEL" else "売掛"

            self.tree.insert(
                "",
                "end",
                iid=str(row["id"]),
                values=(
                    row["entry_date"],
                    etype_label,
                    cname,
                    row["description"] or "",
                    f"{(row['qty'] or 0):.0f}",
                    f"{(row['unit_price'] or 0):.0f}",
                    f"{(row['amount'] or 0):.0f}",
                    row["invoice_id"] if row["invoice_id"] else "",
                ),
            )

        self.sum_var.set(f"{total:.0f} 円")
        self._update_button_state()

    def _edit_selected(self):
        row = self._get_selected_row()
        if not row:
            return
        if row["invoice_id"]:
            messagebox.showwarning("不可", "請求済みの売掛は編集できません。取消売掛を使ってください。")
            return
        etype = (row["entry_type"] or "SALE").upper()
        if etype == "CANCEL":
            messagebox.showwarning("不可", "取消売掛は編集できません。")
            return

        win = tk.Toplevel(self)
        win.title("売掛編集")
        win.geometry("520x260")

        ttk.Label(win, text="受注日").grid(row=0, column=0, sticky="e", pady=4, padx=6)
        date_var = tk.StringVar(value=row["entry_date"])
        make_date_entry(win, date_var, width=14).grid(row=0, column=1, sticky="w", pady=4)

        ttk.Label(win, text="摘要").grid(row=1, column=0, sticky="e", pady=4, padx=6)
        desc_var = tk.StringVar(value=row["description"] or "")
        ttk.Entry(win, textvariable=desc_var, width=46).grid(row=1, column=1, sticky="w", pady=4)

        ttk.Label(win, text="数量").grid(row=2, column=0, sticky="e", pady=4, padx=6)
        qty_var = tk.StringVar(value=str(row["qty"] or 1))
        ttk.Entry(win, textvariable=qty_var, width=12).grid(row=2, column=1, sticky="w", pady=4)

        ttk.Label(win, text="単価").grid(row=3, column=0, sticky="e", pady=4, padx=6)
        unit_var = tk.StringVar(value=str(row["unit_price"] or 0))
        ttk.Entry(win, textvariable=unit_var, width=12).grid(row=3, column=1, sticky="w", pady=4)

        ttk.Label(win, text="メモ").grid(row=4, column=0, sticky="ne", pady=4, padx=6)
        memo = tk.Text(win, height=4, width=46)
        memo.grid(row=4, column=1, sticky="w", pady=4)
        memo.insert("1.0", row["note"] or "")

        def on_save():
            try:
                q = float(qty_var.get().strip() or "1")
                u = float(unit_var.get().strip() or "0")
            except Exception:
                messagebox.showwarning("入力", "数量・単価は数値で入力してください")
                return
            amt = q * u
            repositories.update_ar_entry(
                self.conn,
                entry_id=int(row["id"]),
                entry_date=date_var.get().strip(),
                description=desc_var.get().strip(),
                qty=q,
                unit_price=u,
                amount=amt,
                note=memo.get("1.0", tk.END).strip() or None,
            )
            win.destroy()
            self.refresh()

        b = ttk.Frame(win)
        b.grid(row=5, column=0, columnspan=2, pady=10)
        ttk.Button(b, text="保存", command=on_save).pack(side="left", padx=6)
        ttk.Button(b, text="閉じる", command=win.destroy).pack(side="left", padx=6)

        win.columnconfigure(1, weight=1)

    def _delete_selected(self):
        row = self._get_selected_row()
        if not row:
            return
        if row["invoice_id"]:
            messagebox.showwarning("不可", "請求済みの売掛は削除できません。取消売掛を使ってください。")
            return
        etype = (row["entry_type"] or "SALE").upper()
        if etype == "CANCEL":
            messagebox.showwarning("不可", "取消売掛は削除できません。")
            return
        if not messagebox.askyesno("確認", "この売掛を削除しますか？"):
            return
        repositories.delete_ar_entry(self.conn, int(row["id"]))
        self.refresh()

    def _cancel_selected(self):
        row = self._get_selected_row()
        if not row:
            return
        etype = (row["entry_type"] or "SALE").upper()
        if etype == "CANCEL":
            messagebox.showwarning("不可", "取消売掛は取消できません。")
            return

        win = tk.Toplevel(self)
        win.title("取消売掛")
        win.geometry("520x220")

        ttk.Label(win, text="取消日").grid(row=0, column=0, sticky="e", pady=6, padx=6)
        cancel_date_var = tk.StringVar(value=date.today().isoformat())
        make_date_entry(win, cancel_date_var, width=14).grid(row=0, column=1, sticky="w", pady=6)

        ttk.Label(win, text="理由").grid(row=1, column=0, sticky="e", pady=6, padx=6)
        reason_var = tk.StringVar(value="")
        ttk.Entry(win, textvariable=reason_var, width=46).grid(row=1, column=1, sticky="w", pady=6)

        info = (
            f"元売掛ID: {row['id']}\n"
            f"摘要: {row['description'] or ''}\n"
            f"金額: {(row['amount'] or 0):.0f} 円\n"
            f"状態: {'請求済み' if row['invoice_id'] else '未請求'}"
        )
        ttk.Label(win, text=info, justify="left").grid(row=2, column=0, columnspan=2, sticky="w", padx=10)

        def on_create():
            try:
                repositories.add_cancel_entry(
                    self.conn,
                    original_entry_id=int(row["id"]),
                    cancel_date=cancel_date_var.get().strip(),
                    reason=reason_var.get().strip() or None,
                )
            except Exception as e:
                messagebox.showerror("エラー", str(e))
                return
            win.destroy()
            self.refresh()

        b = ttk.Frame(win)
        b.grid(row=3, column=0, columnspan=2, pady=10)
        ttk.Button(b, text="取消売掛を作成", command=on_create).pack(side="left", padx=6)
        ttk.Button(b, text="閉じる", command=win.destroy).pack(side="left", padx=6)

        win.columnconfigure(1, weight=1)
