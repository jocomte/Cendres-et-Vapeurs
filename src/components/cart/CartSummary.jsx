/* Récapitulatif : code de remise, sous-total, total, validation */
import { useState } from 'react';
import { useShop } from '../../context/ShopContext';
import { fr } from '../../utils/format';

export default function CartSummary({ onValidate }) {
  const { promo, applyPromo, totals } = useShop();
  const [code, setCode] = useState('');
  const [error, setError] = useState('');

  const submit = async e => {
    e.preventDefault();
    setError(await applyPromo(code));
  };

  return (
    <aside className="plate col cart-summary" aria-label="Récapitulatif">
      <h2 className="summary-title">Récapitulatif</h2>
      <form className="promo" onSubmit={submit}>
        <div className="grow">
          <label className="lbl" htmlFor="f-promo">Code de remise</label>
          <input id="f-promo" className="fld upper" placeholder="VAPEUR10" value={code} onChange={e => setCode(e.target.value)} />
        </div>
        <button className="btn ghost" type="submit">Appliquer</button>
      </form>
      <p className="muted promo-help">Essayez VAPEUR10, CUIVRE5 ou CONSEIL20.</p>
      {error && <p className="err" role="alert">{error}</p>}

      <div className="sum">
        <span className="muted">Sous-total</span><span>{fr(totals.sub)} Cu</span>
        {promo && (
          <>
            <span className="ok">Remise {promo.label}</span><span className="ok">−{fr(totals.disc)} Cu</span>
          </>
        )}
        <span className="tot">Total</span><span className="tot tot-v">{fr(totals.total)} Cu</span>
      </div>
      <button type="button" className="btn" onClick={onValidate}>Valider la commande</button>
    </aside>
  );
}
