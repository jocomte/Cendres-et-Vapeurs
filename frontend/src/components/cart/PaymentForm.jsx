/* Module de paiement simulé (aucun débit réel) : jeton de paiement, ou proposition de troc.
   Un troc laisse la commande « en attente » jusqu'à la décision d'un éditeur ou d'un administrateur. */
import { useEffect, useRef, useState } from 'react';
import { useAuth } from '../../context/AuthContext';
import { useShop } from '../../context/ShopContext';
import { useUI } from '../../context/UIContext';
import { fr } from '../../utils/format';

export default function PaymentForm({ onBack }) {
  const { userName } = useAuth();
  const { totals, checkout } = useShop();
  const { toast } = useUI();
  const [method, setMethod] = useState('card');
  const [card, setCard] = useState({ number: '', exp: '', cvc: '' });
  const [barter, setBarter] = useState({ item: '', qty: 1, value: '' });
  const numberRef = useRef(null);
  const itemRef = useRef(null);

  // focus direct sur le premier champ du mode choisi (comme la maquette)
  useEffect(() => (method === 'card' ? numberRef : itemRef).current?.focus(), [method]);

  const set = field => e => setCard(c => ({ ...c, [field]: e.target.value }));
  const setB = field => e => setBarter(b => ({ ...b, [field]: e.target.value }));

  const submit = e => {
    e.preventDefault();
    if (method === 'barter') {
      if (!barter.item.trim()) return toast(422, 'Indiquez ce que vous proposez en échange.');
      if (!(Number(barter.qty) >= 1)) return toast(422, 'Quantité offerte invalide.');
      if (barter.value === '' || !(Number(barter.value) >= 0)) return toast(422, 'Valeur estimée invalide.');
      return checkout({ method: 'barter', barter });
    }
    if (card.number.replace(/\D/g, '').length < 12) return toast(422, 'Numéro de jeton incomplet.');
    return checkout({ method: 'card', card: { number: card.number } }); // seul le numéro part (contrôle de Luhn côté serveur)
  };

  return (
    <div className="center">
      <form className="plate col pay-form" onSubmit={submit} noValidate>
        <h1 id="t-pay" className="pay-title">Module de paiement simulé</h1>

        <fieldset className="pay-methods">
          <legend className="lbl">Mode de règlement</legend>
          <label className="pay-method">
            <input type="radio" name="method" value="card" checked={method === 'card'} onChange={() => setMethod('card')} />
            Jeton de paiement
          </label>
          <label className="pay-method">
            <input type="radio" name="method" value="barter" checked={method === 'barter'} onChange={() => setMethod('barter')} />
            Troc
          </label>
        </fieldset>

        {method === 'card' ? (
          <>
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
          </>
        ) : (
          <>
            <p className="muted m0 small">
              Proposez un échange : la commande reste en attente jusqu'à ce qu'un éditeur de la Guilde accepte ou refuse votre offre.
            </p>
            <div>
              <label className="lbl" htmlFor="f-item">Objet offert</label>
              <input id="f-item" ref={itemRef} className="fld" maxLength={255} placeholder="Bobine de fil de cuivre" value={barter.item} onChange={setB('item')} />
            </div>
            <div className="pay-row">
              <div className="grow">
                <label className="lbl" htmlFor="f-qty">Quantité</label>
                <input id="f-qty" className="fld" type="number" min="1" max="9999" value={barter.qty} onChange={setB('qty')} />
              </div>
              <div className="grow">
                <label className="lbl" htmlFor="f-value">Valeur estimée (Cu)</label>
                <input id="f-value" className="fld" type="number" min="0" step="0.01" placeholder={fr(totals.total)} value={barter.value} onChange={setB('value')} />
              </div>
            </div>
          </>
        )}

        <div className="pay-total">
          <span>{method === 'card' ? 'À régler' : 'Valeur de la commande'}</span><strong>{fr(totals.total)} Cu</strong>
        </div>
        <div className="actions">
          <button className="btn grow" type="submit">
            {method === 'card' ? `Payer ${fr(totals.total)} Cu` : 'Proposer le troc'}
          </button>
          <button className="btn ghost" type="button" onClick={onBack}>Retour</button>
        </div>
      </form>
    </div>
  );
}
