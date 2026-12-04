/* Facture imprimable (format HTML → « Imprimer / enregistrer en PDF ») */
import { Link } from 'react-router-dom';
import { orderService } from '../../services/shopService';
import { fr } from '../../utils/format';
import { useState } from 'react';
import { USE_MOCK } from '../../config';

export default function Invoice({ invoice: inv }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const openServerInvoice = async () => {
    const tab = window.open('about:blank', '_blank');
    setBusy(true);
    setError('');
    try {
      const html = await orderService.invoiceHtml(inv.num);
      const url = URL.createObjectURL(new Blob([html], { type: 'text/html;charset=utf-8' }));
      if (tab) tab.location.href = url;
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (cause) {
      if (tab) tab.close();
      setError(cause?.detail || cause?.message || 'Impossible de récupérer la facture HTML.');
    } finally { setBusy(false); }
  };
  const downloadServerPdf = async () => {
    setBusy(true);
    setError('');
    try {
      const pdf = await orderService.invoicePdf(inv.num);
      const url = URL.createObjectURL(pdf);
      const a = document.createElement('a'); a.href = url; a.download = `${inv.num}.pdf`; a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (cause) {
      setError(cause?.detail || cause?.message || 'Impossible de télécharger le PDF.');
    } finally { setBusy(false); }
  };
  return (
    <>
      <div className="actions noprint invoice-actions">
        {!USE_MOCK && <>
          <button type="button" className="btn" onClick={openServerInvoice} disabled={busy}>Facture HTML officielle</button>
          <button type="button" className="btn ghost" onClick={downloadServerPdf} disabled={busy}>Télécharger le PDF</button>
        </>}
        <button type="button" className="btn ghost" onClick={() => window.print()}>{USE_MOCK ? 'Imprimer / enregistrer en PDF' : 'Imprimer cette page'}</button>
        <Link className="btn ghost link-btn" to="/vitrine">Retour à la vitrine</Link>
      </div>

      {error && <p className="err noprint" role="alert">{error}</p>}
      <article className="invoice">
        <div className="stamp" aria-hidden="true">PAYÉ</div>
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
          Réglé par jeton simulé. Généré par GET {orderService.invoicePath(inv.num)} — la Guilde ne rembourse pas les cendres.
        </p>
      </article>
    </>
  );
}
