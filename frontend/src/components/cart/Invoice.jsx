/* Facture affichée à la fin du tunnel d'achat.
   - Mode API : c'est LA facture du serveur (GET /api/orders/:num/invoice?embed=true), affichée
     dans la page, avec son tampon PAYÉ. Le navigateur ne calcule rien : il montre le document officiel.
   - Mode simulé (pas de serveur) : facture construite à partir de la commande simulée. */
import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { orderService } from '../../services/shopService';
import { USE_MOCK_SHOP } from '../../config';
import { useUI } from '../../context/UIContext';
import { fr } from '../../utils/format';

/** onClose (facultatif) : la facture est ouverte depuis une liste (Mes commandes, dashboard) →
    bouton « Fermer » au lieu du retour à la vitrine.
    onOrders (facultatif) : fin du tunnel d'achat → bouton vers « Mes commandes ». */
export default function Invoice({ invoice, onClose, onOrders }) {
  return USE_MOCK_SHOP
    ? <LocalInvoice invoice={invoice} onClose={onClose} onOrders={onOrders} />
    : <ServerInvoice num={invoice.num} onClose={onClose} onOrders={onOrders} />;
}

function Actions({ onPrint, onPdf, busy, onClose, onOrders }) {
  return (
    <div className="actions noprint invoice-actions">
      <button type="button" className="btn" onClick={onPrint} disabled={busy}>Imprimer</button>
      {onPdf && <button type="button" className="btn ghost" onClick={onPdf} disabled={busy}>Télécharger le PDF</button>}
      {onClose
        ? <button type="button" className="btn ghost" onClick={onClose}>Fermer la facture</button>
        : <Link className="btn ghost link-btn" to="/vitrine">Retour à la vitrine</Link>}
      {onOrders && <button type="button" className="btn ghost" onClick={onOrders}>Mes commandes</button>}
    </div>
  );
}

/** Facture du serveur, intégrée dans la page (iframe isolée : ses styles ne débordent pas sur le site) */
function ServerInvoice({ num, onClose, onOrders }) {
  const { toast } = useUI();
  const frame = useRef(null);
  const [html, setHtml] = useState(null);
  const [height, setHeight] = useState(600);

  useEffect(() => {
    let alive = true;
    orderService.invoiceHtml(num)
      .then(doc => alive && setHtml(doc))
      .catch(e => alive && toast(e.status, e.detail));
    return () => { alive = false; };
  }, [num, toast]);

  // La hauteur suit le document : pas de barre de défilement dans la facture
  const fit = () => {
    const doc = frame.current?.contentDocument;
    if (doc) setHeight(doc.documentElement.scrollHeight + 4);
  };

  const downloadPdf = async () => {
    try {
      const blob = await orderService.invoicePdf(num);
      const url = URL.createObjectURL(blob);
      const a = Object.assign(document.createElement('a'), { href: url, download: `${num}.pdf` });
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      toast(e.status, e.detail);
    }
  };

  return (
    <>
      <Actions busy={!html} onPrint={() => frame.current?.contentWindow?.print()} onPdf={downloadPdf} onClose={onClose} onOrders={onOrders} />
      {html
        ? (
          <iframe
            ref={frame}
            className="invoice-frame"
            title={`Facture ${num}`}
            srcDoc={html}
            sandbox="allow-same-origin allow-modals"
            onLoad={fit}
            style={{ height }}
          />
        )
        : <p className="muted" style={{ textAlign: 'center' }} role="status">Chargement de la facture {num}…</p>}
    </>
  );
}

/** Mode simulé : pas de serveur, la facture est construite à partir de la commande simulée */
function LocalInvoice({ invoice: inv, onClose, onOrders }) {
  return (
    <>
      <Actions onPrint={() => window.print()} onClose={onClose} onOrders={onOrders} />
      <article className="invoice">
        <div className="stamp" aria-hidden="true">{inv.pending ? 'EN ATTENTE' : 'PAYÉ'}</div>
        <div className="invoice-head">
          <div>
            <div className="invoice-brand">CENDRES &amp; VAPEUR</div>
            <div className="tiny">Comptoir de la zone franche · secteur 7</div>
          </div>
          <div className="invoice-meta">
            <div className="invoice-num">FACTURE {inv.num}</div>
            <div>Émise le {inv.date}</div>
            <div>Client : {inv.client}</div>
          </div>
        </div>

        <table className="tbl invoice-tbl">
          <thead>
            <tr><th scope="col">Article</th><th scope="col">Qté</th><th scope="col">Cours</th><th scope="col" className="right">Total</th></tr>
          </thead>
          <tbody>
            {inv.lines.map(l => (
              <tr key={l.id}>
                <td>{l.name}</td><td>{l.qty}</td><td>{fr(l.price)}</td><td className="right">{fr(l.price * l.qty)} Cu</td>
              </tr>
            ))}
          </tbody>
        </table>

        <div className="sum invoice-sum">
          <span>Sous-total</span><span>{fr(inv.sub)} Cu</span>
          <span>Remise {inv.promo}</span><span>−{fr(inv.disc)} Cu</span>
          <strong className="net">Net à payer</strong><strong className="net">{fr(inv.total)} Cu</strong>
        </div>
        <p className="invoice-foot">
          {inv.pending
            ? 'Troc proposé, en attente de la décision de la Guilde (mode démo, sans serveur).'
            : 'Réglé par jeton simulé (mode démo, sans serveur) — la Guilde ne rembourse pas les cendres.'}
        </p>
      </article>
    </>
  );
}
