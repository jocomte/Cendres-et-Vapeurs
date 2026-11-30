/* Onglet Produits : réapprovisionnement et retour au cours de base */
import { useShop } from '../../context/ShopContext';
import { fr } from '../../utils/format';

export default function ProductsPanel() {
  const { products, restock, resetPrice } = useShop();
  return (
    <table className="tbl">
      <thead>
        <tr>
          <th scope="col">Produit</th><th scope="col">Catégorie</th><th scope="col">Cours</th><th scope="col">Votes</th><th scope="col">Stock</th><th scope="col">Actions</th>
        </tr>
      </thead>
      <tbody>
        {products.map(p => (
          <tr key={p.id}>
            <td><strong>{p.name}</strong></td>
            <td className="muted">{p.cat}</td>
            <td>{fr(p.price)} Cu</td>
            <td>{p.likes}</td>
            <td>{p.stock}</td>
            <td>
              <div className="card-actions">
                <button type="button" className="btn ghost sm" aria-label={`Réapprovisionner ${p.name} de 10 unités`} onClick={() => restock(p.id)}>+10 stock</button>
                <button type="button" className="btn ghost sm" aria-label={`Réinitialiser le cours de ${p.name}`} onClick={() => resetPrice(p.id)}>Cours de base</button>
              </div>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
