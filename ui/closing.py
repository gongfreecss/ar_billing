"""締め処理（20日締め / 月末締め）。

運用イメージ:
 - 受注の都度「売掛登録」で ar_entries に積み上げ
 - 20日締め or 月末締めで、顧客の締日区分ごとに未請求分を集計して請求書を発行
 - 発行した請求書PDFは data/invoices/YYYY/MM 配下へ出力
"""

import json
import tkinter as tk
from tkinter import ttk
from datetime import date, timedelta
from pathlib import Path

from ..infra import repositories
from ..domain.models import Invoice, InvoiceItem
from ..domain import services
from ..reports import invoice_pdf
from .widgets import make_date_entry


def _last_day_of_month(d: date) -> date:
    first_next = (d.replace(day=1) + timedelta(days=32)).replace(day=1)
    return first_next - timedelta(days=1)


def _prev_month_first(d: date) -> date:
    first = d.replace(day=1)
    return (first - timedelta(days=1)).replace(day=1)


def close_period_20(exe_date: date):
    # 実行日が20日以降なら当月20日、それ以前なら前月20日
    if exe_date.day >= 20:
        close_date = exe_date.replace(day=20)
    else:
        close_date = _prev_month_first(exe_date).replace(day=20)

    start = _prev_month_first(close_date).replace(day=21)
    end = close_date
    return start, end, close_date


def close_period_eom(exe_date: date):
    # 実行日が月末なら当月末、それ以外は前月末
    ld = _last_day_of_month(exe_date)
    if exe_date == ld:
        close_date = exe_date
    else:
        close_date = _last_day_of_month(_prev_month_first(exe_date))
    start = close_date.replace(day=1)
    end = close_date
    return start, end, close_date


class ClosingFrame(ttk.Frame):
    def __init__(self, parent, conn, *args, **kwargs):
        super().__init__(parent, *args, **kwargs)
        self.conn = conn

        cfg_path = Path(__file__).resolve().parent.parent / "config.json"
        self.config = json.loads(cfg_path.read_text(encoding="utf-8"))

        ttk.Label(self, text="締め実行日（YYYY-MM-DD）").grid(row=0, column=0, sticky="e", pady=2)
        self.exe_var = tk.StringVar(value=date.today().isoformat())
        make_date_entry(self, self.exe_var, width=14).grid(row=0, column=1, sticky="w", pady=2)

        self.log = tk.Text(self, height=18)
        self.log.grid(row=1, column=0, columnspan=3, sticky="nsew", pady=8)

        btn = ttk.Frame(self)
        btn.grid(row=2, column=0, columnspan=3, pady=5)
        ttk.Button(btn, text="20日締めを実行", command=self.run_20).pack(side="left", padx=5)
        ttk.Button(btn, text="月末締めを実行", command=self.run_eom).pack(side="left", padx=5)
        ttk.Button(btn, text="両方実行", command=self.run_all).pack(side="left", padx=5)

        self.columnconfigure(2, weight=1)
        self.rowconfigure(1, weight=1)

    def _write(self, s: str):
        self.log.insert("end", s + "\n")
        self.log.see("end")

    def _parse_date(self) -> date:
        try:
            return date.fromisoformat(self.exe_var.get().strip())
        except Exception:
            return date.today()

    def run_all(self):
        self.run_20()
        self.run_eom()

    def run_20(self):
        exe = self._parse_date()
        start, end, cd = close_period_20(exe)
        self._write(f"[20日締め] 対象: {start} ～ {end} / 請求日: {cd}")
        self._close_for_type("20", start, end, cd)

    def run_eom(self):
        exe = self._parse_date()
        start, end, cd = close_period_eom(exe)
        self._write(f"[月末締め] 対象: {start} ～ {end} / 請求日: {cd}")
        self._close_for_type("EOM", start, end, cd)

    def _close_for_type(self, closing_type: str, start: date, end: date, close_date: date):
        customers = repositories.get_customers(self.conn)
        targets = [c for c in customers if getattr(c, "closing_type", "EOM") == closing_type]
        if not targets:
            self._write("  対象顧客がありません")
            return

        for cust in targets:
            rows = repositories.get_uninvoiced_ar_entries(
                self.conn, cust.id, start.isoformat(), end.isoformat()
            )
            if not rows:
                continue

            items = []
            for idx, r in enumerate(rows, start=1):
                # 受注日を摘要に付けて分かりやすく
                desc = " ".join([p for p in [r["entry_date"], r["description"]] if p])
                items.append(
                    InvoiceItem(
                        line_no=idx,
                        description=desc,
                        qty=r["qty"] or 1,
                        unit_price=r["unit_price"] or 0,
                        amount=r["amount"] or 0,
                    )
                )

            tax_rate = self.config.get("invoice", {}).get("tax_rate", 0.10)
            subtotal, tax, total = services.calculate_invoice_amounts(items, tax_rate)
            due = services.calculate_due_date(close_date, cust.payment_terms_days)
            inv_no = services.generate_invoice_number(self.conn, close_date)

            inv = Invoice(
                invoice_no=inv_no,
                customer_id=cust.id,
                issue_date=close_date,
                due_date=due,
                title=f"{close_date.strftime('%Y/%m')} 請求分",
                note=None,
                subtotal=subtotal,
                tax=tax,
                total=total,
                status="sent",
            )

            invoice_id = repositories.add_invoice(self.conn, inv, items)
            repositories.mark_ar_entries_invoiced(self.conn, [int(r["id"]) for r in rows], invoice_id)

            # PDF出力（同名ファイルが開かれている場合の PermissionError 対策で、存在時は別名にする）
            pdf_dir = Path(__file__).resolve().parent.parent / "data" / "invoices" / close_date.strftime("%Y") / close_date.strftime("%m")
            pdf_dir.mkdir(parents=True, exist_ok=True)
            pdf_path = pdf_dir / f"{inv_no}.pdf"
            if pdf_path.exists():
                pdf_path = pdf_dir / f"{inv_no}_{date.today().strftime('%Y%m%d')}.pdf"

            try:
                invoice_pdf.generate_invoice_pdf(inv, cust, items, self.config, str(pdf_path))
                self._write(f"  ✅ {cust.name} / {inv_no} 発行 / 明細{len(items)}件 / 合計{total:.0f}円")
            except PermissionError:
                self._write(
                    f"  ⚠ PDFを書き込めませんでした（開いている可能性）: {pdf_path}"
                )
