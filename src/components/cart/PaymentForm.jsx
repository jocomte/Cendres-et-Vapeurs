/* Module de paiement simulé (aucun débit réel) */
import { useEffect, useRef, useState } from 'react';
import { useAuth } from '../../context/AuthContext';
import { useShop } from '../../context/ShopContext';
import { useUI } from '../../context/UIContext';
import { fr } from '../../utils/format';

export default function PaymentForm({ onBack }) {
  const { userName } = useAuth();
  const { totals, checkout } = useShop();
  const { toast } = useUI();
  const [card, setCard] = useState({ number: '', exp: '', cvc: '' });
  const numberRef = useRef(null);

  useEffect(() => numberRef.current?.focus(), []); // focus direct sur le numéro (comme la maquette)

  const set = field => e => setCard(c => ({ ...c, [field]: e.target.value }));

  const submit = e => {
    e.preventDefault();
    if (card.number.replace(/\D/g, '').length < 12) return toast(422, 'Numéro de jeton incomplet.');
    return checkout(card);
  };

  return (
    <div className="center">
      <form className="plate col pay-form" onSubmit={submit} noValidate>
        <h1 id="t-pay" className="pay-title">Module de paiement simulé</h1>
        <p className="muted m0 small">Aucun écu réel n'est débité. Carte de test : 4242 4242 4242 4242.</p>
        <div>
          <label className="lbl" htmlFor="f-holder">Titulaire</label>
          <input id="f-holder" className="fld" value={userName} readOnly />
        </div>
        <div>
          <label className="lbl" htmlFor="f-card">Numéro de jeton de paiement</label>
          <input id="f-card" ref={numberRef} className="fld" inputMode="numeric" autoComplete="cc-number" placeholder="4242 4242 4242 4242" value={card.number} onChange={set('number')} />
        </div>
        <div className="pay-row">
          <div className="grow">
            <label className="lbl" htmlFor="f-exp">Expiration</label>
            <input id="f-exp" className="fld" placeholder="12/28" autoComplete="cc-exp" value={card.exp} onChange={set('exp')} />
          </div>
          <div className="grow">
            <label className="lbl" htmlFor="f-cvc">Cryptogramme</label>
            <input id="f-cvc" className="fld" placeholder="123" inputMode="numeric" autoComplete="cc-csc" value={card.cvc} onChange={set('cvc')} />
          </div>
        </div>
        <div className="pay-total">
          <span>À régler</span><strong>{fr(totals.total)} Cu</strong>
        </div>
        <div className="actions">
          <button className="btn grow" type="submit">Payer {fr(totals.total)} Cu</button>
          <button className="btn ghost" type="button" onClick={onBack}>Retour</button>
        </div>
      </form>
    </div>
  );
}
