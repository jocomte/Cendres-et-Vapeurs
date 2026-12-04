"""Génération de la facture : HTML imprimable (Ctrl+P) et PDF téléchargeable (reportlab)."""
from datetime import datetime
from html import escape
from io import BytesIO
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

SELLER = "Cendres & Vapeur"
SELLER_LINES = ["Zone franche — comptoir de troc et de commerce"]
PAYMENT_LABELS = {"card_simulated": "Carte bancaire (paiement simulé)", "barter": "Troc"}
STATUS_LABELS = {"pending": "En attente", "paid": "Payée", "delivered": "Livrée"}


def eur(value) -> str:
    return f"{value:,.2f}".replace(",", " ").replace(".", ",") + " €"


def _date(d: datetime | None) -> str:
    return (d or datetime.utcnow()).strftime("%d/%m/%Y")


def _rows(lines):
    return [(p.name, i.quantity, i.unit_price, i.unit_price * i.quantity) for i, p in lines]


def build_html(order, customer, lines, discount_code: str | None) -> str:
    rows = "".join(
        f"<tr><td>{escape(n)}</td><td class=r>{q}</td><td class=r>{eur(u)}</td><td class=r>{eur(t)}</td></tr>"
        for n, q, u, t in _rows(lines))
    discount_row = (f"<tr><td colspan=3 class=r>Remise{f' ({escape(discount_code)})' if discount_code else ''}</td>"
                    f"<td class=r>- {eur(order.discount_amount)}</td></tr>") if order.discount_amount else ""
    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><title>Facture {escape(order.number)}</title>
<style>
 body{{font-family:Georgia,serif;max-width:780px;margin:2rem auto;padding:0 1rem;color:#222}}
 h1{{margin:0}} .top{{display:flex;justify-content:space-between;border-bottom:2px solid #222;padding-bottom:1rem}}
 table{{width:100%;border-collapse:collapse;margin-top:1.5rem}} th,td{{padding:.5rem;border-bottom:1px solid #ccc;text-align:left}}
 .r{{text-align:right}} tfoot td{{font-weight:bold;border-top:2px solid #222}} .meta{{margin-top:1rem;line-height:1.6}}
 button{{margin-top:1.5rem;padding:.5rem 1rem}} @media print{{button{{display:none}}}}
</style></head><body>
<div class="top"><div><h1>{SELLER}</h1>{"<br>".join(escape(s) for s in SELLER_LINES)}</div>
<div class="r"><h2>FACTURE</h2>N° {escape(order.number)}<br>Date : {_date(order.paid_at or order.created_at)}</div></div>
<div class="meta"><b>Client :</b> {escape(customer.display_name)} ({escape(customer.email)})<br>
<b>Paiement :</b> {PAYMENT_LABELS.get(order.payment_method, escape(order.payment_method or '—'))}<br>
<b>Statut :</b> {STATUS_LABELS.get(order.status, escape(order.status))}</div>
<table><thead><tr><th>Produit</th><th class=r>Qté</th><th class=r>Prix unitaire</th><th class=r>Total</th></tr></thead>
<tbody>{rows}</tbody>
<tfoot><tr><td colspan=3 class=r>Sous-total</td><td class=r>{eur(order.subtotal)}</td></tr>{discount_row}
<tr><td colspan=3 class=r>TOTAL À PAYER</td><td class=r>{eur(order.total)}</td></tr></tfoot></table>
<button onclick="window.print()">Imprimer / enregistrer en PDF</button>
</body></html>"""


def build_pdf(order, customer, lines, discount_code: str | None) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=20 * mm,
                            bottomMargin=20 * mm, title=f"Facture {order.number}", author=SELLER)
    st = getSampleStyleSheet()
    cell = ParagraphStyle("cell", parent=st["Normal"], fontSize=10)
    P = lambda t, s=cell: Paragraph(xml_escape(str(t)), s)  # noqa: E731 - échappe le contenu utilisateur
    story = [Paragraph(xml_escape(SELLER), st["Title"]),
             P(f"Facture N° {order.number} — {_date(order.paid_at or order.created_at)}", st["Heading3"]),
             P(f"Client : {customer.display_name} ({customer.email})"),
             P(f"Paiement : {PAYMENT_LABELS.get(order.payment_method, order.payment_method or '—')}"),
             P(f"Statut : {STATUS_LABELS.get(order.status, order.status)}"), Spacer(1, 8 * mm)]
    data = [["Produit", "Qté", "Prix unitaire", "Total"]]
    data += [[P(n), q, eur(u), eur(t)] for n, q, u, t in _rows(lines)]
    data.append(["", "", "Sous-total", eur(order.subtotal)])
    if order.discount_amount:
        data.append(["", "", f"Remise{f' ({discount_code})' if discount_code else ''}", f"- {eur(order.discount_amount)}"])
    data.append(["", "", "TOTAL", eur(order.total)])
    table = Table(data, colWidths=[85 * mm, 15 * mm, 35 * mm, 35 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2b2b2b")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 1), (-1, -4 if order.discount_amount else -3), 0.25, colors.grey),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("LINEABOVE", (2, -1), (-1, -1), 1, colors.black),
    ]))
    story.append(table)
    doc.build(story)
    return buf.getvalue()
