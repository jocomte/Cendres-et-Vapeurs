/* Onglet Commandes : les plus récentes en premier */
import { useShop } from '../../context/ShopContext';
import { fr } from '../../utils/format';

export default function OrdersPanel() {
  const { orders } = useShop();
  return (
    <table className="tbl">
      <thead>
        <tr>
          <th scope="col">Commande</th><th scope="col">Date</th><th scope="col">Client</th><th scope="col">Articles</th><th scope="col">Total</th><th scope="col">Statut</th>
        </tr>
      </thead>
      <tbody>
        {[...orders].reverse().map(o => (
          <tr key={o.num}>
            <td><strong>{o.num}</strong></td>
            <td>{o.date}</td>
            <td>{o.client}</td>
            <td>{o.items}</td>
            <td className="gold">{fr(o.total)} Cu</td>
            <td className="ok">{o.status}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
