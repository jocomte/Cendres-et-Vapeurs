/* Tableau des articles du panier (quantités +/−, retrait) */
import { useShop } from '../../context/ShopContext';
import { fr } from '../../utils/format';

export default function CartTable() {
  const { cart, product, changeQty, removeFromCart } = useShop();

  return (
    <div className="plate scroll cart-table">
      <table className="tbl">
        <caption className="sr">Articles du panier</caption>
        <thead>
          <tr>
            <th scope="col">Article</th><th scope="col">Cours</th><th scope="col">Quantité</th><th scope="col">Total</th>
            <th scope="col"><span className="sr">Retirer</span></th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(cart).map(([id, qty]) => {
            const p = product(id);
            return (
              <tr key={id}>
                <td>{p.name}</td>
                <td>{fr(p.price)} Cu</td>
                <td>
                  <div className="qty">
                    <button type="button" className="btn ghost sm" aria-label={`Retirer une unité de ${p.name}`} onClick={() => changeQty(id, -1)}>−</button>
                    <span className="qty-n">{qty}</span>
                    <button type="button" className="btn ghost sm" aria-label={`Ajouter une unité de ${p.name}`} onClick={() => changeQty(id, 1)}>+</button>
                  </div>
                </td>
                <td className="line-total">{fr(p.price * qty)} Cu</td>
                <td>
                  <button type="button" className="btn ghost sm" aria-label={`Retirer ${p.name} du panier`} onClick={() => removeFromCart(id)}>Retirer</button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
