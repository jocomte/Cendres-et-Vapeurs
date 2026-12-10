/* Onglet Produits (Éditeur+) : mise en vitrine, modification de fiche, retrait,
   réapprovisionnement et retour au cours de base. */
import { useRef, useState } from 'react';
import { useShop } from '../../context/ShopContext';
import { fr } from '../../utils/format';

const EMPTY = { name: '', cat: '', base: '', stock: 0, desc: '' };

export default function ProductsPanel() {
  const { products, restock, resetPrice, saveProduct, deleteProduct } = useShop();
  const [form, setForm] = useState(null); // null = fermé ; { id?, …champs }
  const firstField = useRef(null);

  const openForm = p => {
    setForm(p ? { id: p.id, name: p.name, cat: p.cat, base: p.base, stock: p.stock, desc: p.desc ?? '' } : EMPTY);
    setTimeout(() => firstField.current?.focus(), 0);
  };

  const set = field => e => setForm(f => ({ ...f, [field]: e.target.value }));

  const submit = async e => {
    e.preventDefault();
    if (await saveProduct(form.id, form)) setForm(null);
  };

  const remove = p => {
    if (window.confirm(`Retirer « ${p.name} » de la vitrine ? Les factures passées restent intactes.`)) deleteProduct(p.id);
  };

  return (
    <>
      <div className="dash-toolbar">
        <p className="muted small m0">{products.length} produits en vitrine</p>
        {!form && <button type="button" className="btn sm" onClick={() => openForm(null)}>+ Nouveau produit</button>}
      </div>

      {form && (
        <form className="dash-form" onSubmit={submit} aria-label={form.id ? `Modifier ${form.name}` : 'Nouveau produit'}>
          <div>
            <label className="lbl" htmlFor="p-name">Nom</label>
            <input id="p-name" ref={firstField} className="fld" required minLength={2} maxLength={150} value={form.name} onChange={set('name')} />
          </div>
          <div>
            <label className="lbl" htmlFor="p-cat">Catégorie</label>
            <input id="p-cat" className="fld" required maxLength={50} list="p-cats" value={form.cat} onChange={set('cat')} />
            <datalist id="p-cats">
              {[...new Set(products.map(p => p.cat))].map(c => <option key={c} value={c} />)}
            </datalist>
          </div>
          <div>
            <label className="lbl" htmlFor="p-base">Cours de base (Cu)</label>
            <input id="p-base" className="fld" type="number" required min="0.01" step="0.01" value={form.base} onChange={set('base')} />
          </div>
          <div>
            <label className="lbl" htmlFor="p-stock">Stock</label>
            <input id="p-stock" className="fld" type="number" required min="0" step="1" value={form.stock} onChange={set('stock')} />
          </div>
          <div className="wide">
            <label className="lbl" htmlFor="p-desc">Description</label>
            <textarea id="p-desc" className="fld" rows={2} maxLength={5000} value={form.desc} onChange={set('desc')} />
          </div>
          <div className="actions">
            <button type="submit" className="btn sm">{form.id ? 'Enregistrer la fiche' : 'Mettre en vitrine'}</button>
            <button type="button" className="btn ghost sm" onClick={() => setForm(null)}>Annuler</button>
          </div>
        </form>
      )}

      <table className="tbl">
        <thead>
          <tr>
            <th scope="col">Produit</th><th scope="col">Catégorie</th><th scope="col">Cours</th><th scope="col">Base</th>
            <th scope="col">Votes</th><th scope="col">Stock</th><th scope="col">Actions</th>
          </tr>
        </thead>
        <tbody>
          {products.map(p => (
            <tr key={p.id}>
              <td><strong>{p.name}</strong></td>
              <td className="muted">{p.cat}</td>
              <td>{fr(p.price)} Cu</td>
              <td className="muted">{fr(p.base)}</td>
              <td>{p.likes}</td>
              <td className={p.stock === 0 ? 'danger-text' : ''}>{p.stock}</td>
              <td>
                <div className="card-actions">
                  <button type="button" className="btn ghost sm" aria-label={`+10 stock : ${p.name}`} onClick={() => restock(p.id)}>+10 stock</button>
                  <button type="button" className="btn ghost sm" aria-label={`Cours de base : ${p.name}`} onClick={() => resetPrice(p.id)}>Cours de base</button>
                  <button type="button" className="btn ghost sm" aria-label={`Modifier : ${p.name}`} onClick={() => openForm(p)}>Modifier</button>
                  <button type="button" className="btn ghost sm danger-text" aria-label={`Retirer : ${p.name}`} onClick={() => remove(p)}>Retirer</button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
