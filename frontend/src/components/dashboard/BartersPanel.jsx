/* Onglet Troc (Éditeur+) : les propositions d'échange faites au paiement.
   Accepter → la commande passe « payée » ; refuser → elle est annulée et le stock revient en réserve. */
import { useCallback, useEffect, useState } from 'react';
import { barterService } from '../../services/shopService';
import { useShop } from '../../context/ShopContext';
import { useUI } from '../../context/UIContext';
import { fr } from '../../utils/format';

const PILL = { proposed: 'warn', accepted: 'ok', refused: 'off' };

export default function BartersPanel({ onChange }) {
  const { decideBarter } = useShop();
  const { toast } = useUI();
  const [onlyPending, setOnlyPending] = useState(true);
  const [barters, setBarters] = useState(null);

  const load = useCallback(() => {
    barterService.list(onlyPending ? 'proposed' : undefined)
      .then(setBarters)
      .catch(e => { setBarters([]); toast(e.status, e.detail); });
  }, [onlyPending, toast]);
  useEffect(load, [load]);

  const decide = async (b, accept) => {
    if (!accept && !window.confirm(`Refuser le troc de ${b.client} ? La commande ${b.orderNum} sera annulée.`)) return;
    if (await decideBarter(b, accept)) {
      load();
      onChange?.();
    }
  };

  return (
    <>
      <div className="dash-toolbar">
        <label className="small">
          <input type="checkbox" checked={onlyPending} onChange={e => setOnlyPending(e.target.checked)} /> Seulement les trocs à trancher
        </label>
        <p className="muted small m0">La valeur estimée est celle déclarée par le citoyen.</p>
      </div>

      {barters === null && <p className="muted" role="status">Lecture des propositions…</p>}
      {barters?.length === 0 && <p className="muted">{onlyPending ? 'Aucun troc en attente.' : 'Aucune proposition de troc.'}</p>}
      {barters?.length > 0 && (
        <table className="tbl">
          <thead>
            <tr>
              <th scope="col">Date</th><th scope="col">Commande</th><th scope="col">Client</th><th scope="col">Offre</th>
              <th scope="col">Valeur estimée</th><th scope="col">Commande</th><th scope="col">Statut</th><th scope="col">Décision</th>
            </tr>
          </thead>
          <tbody>
            {barters.map(b => {
              const short = b.orderTotal != null && b.value < b.orderTotal;
              return (
                <tr key={b.id}>
                  <td>{b.date}</td>
                  <td><strong>{b.orderNum ?? '—'}</strong></td>
                  <td>{b.client}</td>
                  <td>{b.qty} × {b.item}</td>
                  <td className={short ? 'danger-text' : 'ok'}>{fr(b.value)} Cu</td>
                  <td className="gold">{b.orderTotal == null ? '—' : `${fr(b.orderTotal)} Cu`}</td>
                  <td><span className={`pill ${PILL[b.state] ?? 'off'}`}>{b.status}</span></td>
                  <td>
                    {b.state === 'proposed' && (
                      <div className="card-actions">
                        <button type="button" className="btn sm" aria-label={`Accepter le troc ${b.orderNum}`} onClick={() => decide(b, true)}>Accepter</button>
                        <button type="button" className="btn ghost sm danger-text" aria-label={`Refuser le troc ${b.orderNum}`} onClick={() => decide(b, false)}>Refuser</button>
                      </div>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </>
  );
}
