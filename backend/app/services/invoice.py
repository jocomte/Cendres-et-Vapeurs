"""Génération de la facture : HTML imprimable (Ctrl+P, au style du site, repris du serveur de mamad)
et PDF téléchargeable (reportlab, repris de l'API d'Ilija). Montants en cuivre (Cu), comme le front."""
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
SELLER_LINES = ["Comptoir de la zone franche · secteur 7"]
PAYMENT_LABELS = {"card_simulated": "Jeton de paiement (simulé)", "barter": "Troc"}
STATUS_LABELS = {"pending": "En attente", "paid": "Payée", "delivered": "Livrée"}


def cu(value) -> str:
    return f"{value:,.2f}".replace(",", " ").replace(".", ",") + " Cu"


def _date(d: datetime | None) -> str:
    return (d or datetime.utcnow()).strftime("%d/%m/%Y")


def _rows(lines):
    return [(p.name, i.quantity, i.unit_price, i.unit_price * i.quantity) for i, p in lines]


def stamp_label(order) -> str | None:
    """Tampon de la facture : PAYÉ (réglée ou livrée), EN ATTENTE (troc pas encore accepté)."""
    return {"paid": "PAYÉ", "delivered": "PAYÉ", "pending": "EN ATTENTE"}.get(order.status)


def build_html(order, customer, lines, discount_code: str | None, embed: bool = False) -> str:
    """`embed` : version intégrée dans la page Panier du site (fond transparent, sans bouton)."""
    rows = "".join(
        f"<tr><td>{escape(n)}</td><td>{q}</td><td>{cu(u)}</td><td class='r'>{cu(t)}</td></tr>"
        for n, q, u, t in _rows(lines))
    remise = escape(discount_code) if discount_code else "(aucune)"
    number = escape(order.number or "")
    label = stamp_label(order)
    stamp = f'<div class="stamp" aria-hidden="true">{label}</div>' if label else ""
    button = "" if embed else '<button onclick="print()">Imprimer / enregistrer en PDF</button>'
    page_bg = "transparent" if embed else "#120F0C"
    page_margin = "0 auto" if embed else "30px auto"
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Facture {number}</title>
<style>
 body{{margin:0;background:{page_bg};font-family:'Courier New',monospace;color:#2A1F15}}
 .page{{position:relative;max-width:760px;margin:{page_margin};background:#F3EAD7;padding:44px;border-radius:4px}}
 .stamp{{position:absolute;left:70px;bottom:96px;transform:rotate(-14deg);font:bold 40px 'Courier New',monospace;
   letter-spacing:.12em;color:#a8261c;opacity:.7;border:4px double #a8261c;padding:2px 18px;border-radius:6px}}
 .head{{display:flex;justify-content:space-between;border-bottom:3px double #6e4220;padding-bottom:16px}}
 h1{{margin:0;font-size:26px;letter-spacing:3px}} table{{width:100%;border-collapse:collapse;margin-top:18px}}
 th{{text-align:left;font-size:11px;letter-spacing:2px;color:#5a4632;border-bottom:2px solid #6e4220;padding:8px}}
 td{{padding:8px;border-bottom:1px solid #cdbb9a}} .r{{text-align:right}}
 .sum{{margin:16px 0 0 auto;max-width:300px;display:grid;grid-template-columns:1fr auto;gap:6px}}
 .net{{border-top:2px solid #2A1F15;padding-top:6px;font-weight:bold}} .foot{{margin-top:28px;font-size:12px;color:#5a4632}}
 button{{display:block;margin:20px auto 0;padding:10px 18px;font:bold 14px 'Courier New';background:#D4A75A;border:2px solid #8a6230;cursor:pointer}}
 @media print{{body{{background:#fff}} .page{{margin:0}} button{{display:none}}}}
</style></head><body><div class="page">
 <div class="head"><div><h1>CENDRES &amp; VAPEUR</h1><div>{"<br>".join(escape(x) for x in SELLER_LINES)}</div></div>
 <div class="r"><strong>FACTURE {number}</strong><div>Émise le {_date(order.paid_at or order.created_at)}</div>
 <div>Client : {escape(customer.display_name)}</div>
 <div>{escape(PAYMENT_LABELS.get(order.payment_method, order.payment_method or "—"))} · {escape(STATUS_LABELS.get(order.status, order.status))}</div></div></div>
 <table><thead><tr><th>Article</th><th>Qté</th><th>Cours</th><th class="r">Total</th></tr></thead><tbody>{rows}</tbody></table>
 <div class="sum"><span>Sous-total</span><span>{cu(order.subtotal)}</span>
 <span>Remise {remise}</span><span>−{cu(order.discount_amount)}</span>
 <span class="net">Net à payer</span><span class="net">{cu(order.total)}</span></div>
 <p class="foot">Réglé par jeton simulé — la Guilde ne rembourse pas les cendres.</p>
 {stamp}{button}</div></body></html>"""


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
    data += [[P(n), q, cu(u), cu(t)] for n, q, u, t in _rows(lines)]
    data.append(["", "", "Sous-total", cu(order.subtotal)])
    if order.discount_amount:
        data.append(["", "", f"Remise{f' ({discount_code})' if discount_code else ''}", f"- {cu(order.discount_amount)}"])
    data.append(["", "", "TOTAL", cu(order.total)])
    table = Table(data, colWidths=[85 * mm, 15 * mm, 35 * mm, 35 * mm], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2b2b2b")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 1), (-1, -4 if order.discount_amount else -3), 0.25, colors.grey),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("LINEABOVE", (2, -1), (-1, -1), 1, colors.black),
    ]))
    story.append(table)
    label = stamp_label(order)

    def draw_stamp(canvas, _doc):
        if not label:
            return
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#a8261c"))
        canvas.setFillColor(colors.HexColor("#a8261c"))
        canvas.setLineWidth(2)
        canvas.translate(45 * mm, 60 * mm)
        canvas.rotate(14)
        canvas.setFont("Helvetica-Bold", 30)
        width = canvas.stringWidth(label, "Helvetica-Bold", 30)
        canvas.roundRect(-6 * mm, -4 * mm, width + 12 * mm, 16 * mm, 3 * mm)
        canvas.drawString(0, 0, label)
        canvas.restoreState()

    doc.build(story, onFirstPage=draw_stamp)
    return buf.getvalue()
