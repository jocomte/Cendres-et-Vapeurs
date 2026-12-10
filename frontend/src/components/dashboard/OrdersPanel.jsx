/* Onglet Commandes (Éditeur+) : suivi et gestion, les plus récentes en premier.
   payée → livrée / annulée ; en attente (troc) → annulée. Le paiement d'un troc se décide dans l'onglet Troc.
   Annuler remet le stock en réserve et rend le code promo (côté serveur). */
import { useState } from 'react';
import Invoice from '../cart/Invoice';
import { useShop } from '../../context/ShopContext';
import { USE_MOCK_SHOP } from '../../config';
import { fr } from '../../utils/format';

const FILTERS = [
  { key: 'all', label: 'Toutes' },
  { key: 'pending', label: 'En attente' },
  { key: 'paid', label: 'À livrer' },
  { key: 'delivered', label: 'Livrées' },
  { key: 'cancelled', label: 'Annulées' }
];
const PILL = { paid: 'warn', delivered: 'ok', pending: 'warn', cancelled: 'off' };

export default function OrdersPanel() {
  const { orders, setOrderStatus } = useShop();
  const [filter, setFilter] = useState('all');
  const [open, setOpen] = useState(null);

  const list = [...orders].reverse().filter(o => filter === 'all' || o.state === filter);

  const cancel = o => {
    if (window.confirm(`Annuler la commande ${o.num} ? Le stock sera remis en réserve.`)) setOrderStatus(o, 'cancelled');
  };

  return (
    <>
      <div className="dash-toolbar">
        <label className="small muted" htmlFor="o-filter">
          Afficher{' '}
          <select id="o-filter" className="fld role-select" value={filter} onChange={e => setFilter(e.target.value)}>
            {FILTERS.map(f => <option key={f.key} value={f.key}>{f.label}</option>)}
          </select>
        </label>
        <p className="muted small m0">{list.length} commande(s)</p>
      </div>

      <table className="tbl">
        <thead>
          <tr>
            <th scope="col">Commande</th><th scope="col">Date</th><th scope="col">Client</th><th scope="col">Articles</th>
            <th scope="col">Total</th><th scope="col">Règlement</th><th scope="col">Statut</th><th scope="col">Actions</th>
          </tr>
        </thead>
        <tbody>
          {list.map(o => (
            <tr key={o.num}>
              <td><strong>{o.num}</strong></td>
              <td>{o.date}</td>
              <td>{o.client}</td>
              <td>{o.items}</td>
              <td className="gold">{fr(o.total)} Cu</td>
              <td>{o.payment ?? 'Jeton'}</td>
              <td><span className={`pill ${PILL[o.state] ?? 'off'}`}>{o.status}</span></td>
              <td>
                <div className="card-actions">
                  {o.state === 'paid' && (
                    <button type="button" className="btn ghost sm" aria-label={`Marquer ${o.num} comme livrée`} onClick={() => setOrderStatus(o, 'delivered')}>Livrer</button>
                  )}
                  {(o.state === 'paid' || o.state === 'pending') && (
                    <button type="button" className="btn ghost sm danger-text" aria-label={`Annuler ${o.num}`} onClick={() => cancel(o)}>Annuler</button>
                  )}
                  {o.state !== 'cancelled' && !USE_MOCK_SHOP && (
                    <button type="button" className="btn ghost sm" aria-label={`Facture ${o.num}`} aria-expanded={open === o.num} onClick={() => setOpen(open === o.num ? null : o.num)}>Facture</button>
                  )}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {list.length === 0 && <p className="muted">Aucune commande dans cette catégorie.</p>}

      {open && (
        <div className="dash-invoice">
          <Invoice invoice={{ num: open }} onClose={() => setOpen(null)} />
        </div>
      )}
    </>
  );
}
