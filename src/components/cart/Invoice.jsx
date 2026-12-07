/* Facture imprimable (format HTML → « Imprimer / enregistrer en PDF ») */
import { Link } from 'react-router-dom';
import { orderService } from '../../services/shopService';
import { session } from '../../services/session';
import { USE_MOCK_SHOP } from '../../config';
import { fr } from '../../utils/format';

export default function Invoice({ invoice: inv }) {
  return (
    <>
      <div className="actions noprint invoice-actions">
        <button type="button" className="btn" onClick={() => window.print()}>Imprimer / enregistrer en PDF</button>
        {!USE_MOCK_SHOP && (
          <a className="btn ghost link-btn" href={orderService.invoiceUrl(inv.num, session.token())} target="_blank" rel="noreferrer">
            Facture du serveur (nouvel onglet)
          </a>
        )}
        <Link className="btn ghost link-btn" to="/vitrine">Retour à la vitrine</Link>
      </div>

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
