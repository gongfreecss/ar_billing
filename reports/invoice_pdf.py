"""PDF report generator for invoices.

Uses ReportLab's Platypus API to build a simple invoice PDF. The
layout is intentionally straightforward to serve as a starting point.
Feel free to customize fonts, colors and arrangement to suit your
needs.
"""

from datetime import datetime
from pathlib import Path
from typing import Iterable

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
)

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.cidfonts import UnicodeCIDFont

from ..domain.models import Customer, Invoice, InvoiceItem


def generate_invoice_pdf(
    invoice: Invoice,
    customer: Customer,
    items: Iterable[InvoiceItem],
    config: dict,
    output_path: str,
) -> None:
    """Generate a PDF invoice.

    Parameters
    ----------
    invoice: Invoice
        Invoice header.
    customer: Customer
        Customer record.
    items: Iterable[InvoiceItem]
        Line items associated with the invoice.
    config: dict
        Configuration dictionary containing company info and invoice settings.
    output_path: str
        File path where the PDF will be saved.
    """
    # Ensure directory exists
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )
    styles = getSampleStyleSheet()

    # ---- 日本語フォント登録 ----
    font_name = None
    font_path = config.get("invoice", {}).get("font_path")
    if font_path:
        try:
            if Path(font_path).exists():
                pdfmetrics.registerFont(TTFont("IPAexGothic", font_path))
                font_name = "IPAexGothic"
        except Exception:
            font_name = None
    if not font_name:
        # フォールバック（ReportLab組み込みのCIDフォント）
        try:
            pdfmetrics.registerFont(UnicodeCIDFont("HeiseiKakuGo-W5"))
            font_name = "HeiseiKakuGo-W5"
        except Exception:
            font_name = None

    if font_name:
        # デフォルトのスタイルを日本語フォントに差し替え
        try:
            styles["Normal"].fontName = font_name
            styles["Title"].fontName = font_name
        except Exception:
            pass
    elements = []

    # Company header
    company = config.get("company", {})
    elements.append(Paragraph(f"<b>{company.get('name', '')}</b>", styles["Title"]))
    elements.append(Paragraph(company.get("address", ""), styles["Normal"]))
    elements.append(Paragraph(f"TEL: {company.get('phone', '')}", styles["Normal"]))
    elements.append(Spacer(1, 12))

    # Invoice title and meta
    elements.append(Paragraph("<b>請求書</b>", styles["Title"]))
    elements.append(Spacer(1, 6))
    elements.append(Paragraph(f"請求書番号: {invoice.invoice_no}", styles["Normal"]))
    elements.append(Paragraph(f"請求日: {invoice.issue_date.isoformat()}", styles["Normal"]))
    elements.append(Paragraph(f"支払期限: {invoice.due_date.isoformat()}", styles["Normal"]))
    elements.append(Spacer(1, 12))

    # Customer section
    elements.append(Paragraph(f"<b>請求先:</b> {customer.name}", styles["Normal"]))
    addr_lines = []
    if customer.zip:
        addr_lines.append(customer.zip)
    if customer.addr1:
        addr_lines.append(customer.addr1)
    if customer.addr2:
        addr_lines.append(customer.addr2)
    if addr_lines:
        elements.append(Paragraph("<br/>".join(addr_lines), styles["Normal"]))
    if customer.person:
        elements.append(Paragraph(f"担当者: {customer.person}", styles["Normal"]))
    if customer.tel:
        elements.append(Paragraph(f"TEL: {customer.tel}", styles["Normal"]))
    elements.append(Spacer(1, 12))

    # Items table
    table_data = [["No", "品目", "数量", "単価", "金額"]]
    for idx, item in enumerate(items, start=1):
        table_data.append([
            str(idx),
            item.description,
            f"{item.qty:.0f}",
            f"{item.unit_price:.0f}",
            f"{item.amount:.0f}",
        ])
    # Add empty rows to fill page up to configured line items per page
    lines_per_page = config.get("invoice", {}).get("line_items_per_page", 20)
    for _ in range(lines_per_page - len(items)):
        table_data.append(["", "", "", "", ""])
    table = Table(table_data, colWidths=[15 * mm, 75 * mm, 25 * mm, 25 * mm, 25 * mm])
    cmds = [
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
    ]
    if font_name:
        cmds.append(("FONTNAME", (0, 0), (-1, -1), font_name))
    table.setStyle(TableStyle(cmds))
    elements.append(table)
    elements.append(Spacer(1, 12))

    # Totals
    elements.append(Paragraph(f"小計: {invoice.subtotal:.0f} 円", styles["Normal"]))
    elements.append(Paragraph(f"消費税 ({int(config.get('invoice', {}).get('tax_rate', 0.1) * 100)}%): {invoice.tax:.0f} 円", styles["Normal"]))
    elements.append(Paragraph(f"合計: {invoice.total:.0f} 円", styles["Normal"]))
    elements.append(Spacer(1, 12))

    # Notes
    if invoice.note:
        elements.append(Paragraph("備考:", styles["Normal"]))
        elements.append(Paragraph(invoice.note, styles["Normal"]))
        elements.append(Spacer(1, 12))

    # Footer
    elements.append(Spacer(1, 24))
    elements.append(Paragraph("振込先: ", styles["Normal"]))
    elements.append(Paragraph(f"{company.get('bank_name', '')} {company.get('bank_branch', '')}", styles["Normal"]))
    elements.append(Paragraph(f"口座番号: {company.get('bank_account', '')}", styles["Normal"]))
    elements.append(Spacer(1, 12))
    elements.append(Paragraph(f"発行日時: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles["Normal"]))

    # Build PDF
    doc.build(elements)