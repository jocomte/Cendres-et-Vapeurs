/* Panier › Mes commandes : l'historique du citoyen connecté, avec la facture du serveur.
   Même un éditeur ou un administrateur ne voit ici QUE ses propres commandes (scope=mine). */
import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import Invoice from './Invoice';
import { orderService } from '../../services/shopService';
import { useShop } from '../../context/ShopContext';
import { useUI } from '../../context/UIContext';
import { USE_MOCK_SHOP } from '../../config';
import { fr } from '../../utils/format';

const STATE_CLASS = { paid: 'ok', delivered: 'ok', pending: 'gold', cancelled: 'muted' };

export default function MyOrders() {
  const { orders: shopOrders } = useShop();
  const { toast } = useUI();
  const [orders, setOrders] = useState(null); // null = chargement
  const [open, setOpen] = useState(null); // numéro de la facture affichée
  const heading = useRef(null);
  const returning = useRef(false);

  // Rechargée quand les commandes de la boutique changent (nouvel achat, décision sur un troc…)
  useEffect(() => {
    let alive = true;
    const load = USE_MOCK_SHOP
      ? Promise.resolve([...shopOrders].filter(o => o.mine).reverse())
      : orderService.list('mine');
    load
      .then(list => alive && setOrders(list))
      .catch(e => { if (alive) { setOrders([]); toast(e.status, e.detail); } });
    return () => { alive = false; };
  }, [shopOrders, toast]);

  // Fermeture de la facture : le focus revient sur le titre de la liste (navigation clavier)
  useEffect(() => {
    if (open === null && returning.current) {
      returning.current = false;
      heading.current?.focus();
    }
  }, [open]);

  const close = () => {
    returning.current = true;
    setOpen(null);
  };

  if (open) {
    return (
      <div className="my-invoice">
        <h2 className="sr" tabIndex={-1}>Facture {open}</h2>
        <Invoice invoice={{ num: open }} onClose={close} />
      </div>
    );
  }

  return (
    <div className="plate scroll my-orders">
      <h2 ref={heading} tabIndex={-1} className="summary-title">Mes commandes</h2>
      {orders === null && <p className="muted" role="status">Lecture du registre…</p>}
      {orders?.length === 0 && (
        <div className="col empty">
          <p className="muted m0">Aucune commande à votre nom pour l'instant.</p>
          <Link className="btn link-btn" to="/vitrine">Voir la vitrine</Link>
        </div>
      )}
      {orders?.length > 0 && (
        <table className="tbl">
          <caption className="sr">Mes commandes, de la plus récente à la plus ancienne</caption>
          <thead>
            <tr>
              <th scope="col">Commande</th><th scope="col">Date</th><th scope="col">Articles</th><th scope="col">Total</th>
              <th scope="col">Règlement</th><th scope="col">Statut</th><th scope="col"><span className="sr">Facture</span></th>
            </tr>
          </thead>
          <tbody>
            {orders.map(o => (
              <tr key={o.num}>
                <td><strong>{o.num}</strong></td>
                <td>{o.date}</td>
                <td>{o.items}</td>
                <td className="gold">{fr(o.total)} Cu</td>
                <td>{o.payment}{o.barter && <span className="muted tiny"> · {o.barter.qty} × {o.barter.item}</span>}</td>
                <td className={STATE_CLASS[o.state] ?? ''}>
                  {o.status}{o.state === 'pending' && <span className="muted tiny"> (troc à trancher)</span>}
                </td>
                <td>
                  {o.state !== 'cancelled' && !USE_MOCK_SHOP && (
                    <button type="button" className="btn ghost sm" aria-label={`Voir la facture ${o.num}`} onClick={() => setOpen(o.num)}>
                      Facture
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
