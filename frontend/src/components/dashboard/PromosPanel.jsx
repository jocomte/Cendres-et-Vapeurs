/* Onglet Remises (Éditeur+) : création, modification, activation et suppression des codes.
   Un code déjà utilisé ne se supprime pas (il figure sur des factures) : on le désactive. */
import { useCallback, useEffect, useRef, useState } from 'react';
import { promoService } from '../../services/shopService';
import { useAuth } from '../../context/AuthContext';
import { useLogs } from '../../context/LogContext';
import { useUI } from '../../context/UIContext';
import { fr } from '../../utils/format';

const EMPTY = { code: '', type: 'pct', v: '', from: '', until: '', maxUses: '' };
const PILL = { active: 'ok', upcoming: 'warn', expired: 'off', exhausted: 'off', inactive: 'off' };

export default function PromosPanel() {
  const { userName } = useAuth();
  const { addLog } = useLogs();
  const { toast } = useUI();
  const [promos, setPromos] = useState(null);
  const [form, setForm] = useState(null);
  const firstField = useRef(null);

  const load = useCallback(() => {
    promoService.list().then(setPromos).catch(e => { setPromos([]); toast(e.status, e.detail); });
  }, [toast]);
  useEffect(load, [load]);

  const openForm = p => {
    setForm(p ? { id: p.id, code: p.code, type: p.type, v: p.v, from: p.from, until: p.until, maxUses: p.maxUses ?? '' } : EMPTY);
    setTimeout(() => firstField.current?.focus(), 0);
  };
  const set = field => e => setForm(f => ({ ...f, [field]: e.target.value }));

  // Le journal public ne reçoit jamais le code lui-même (sinon tout le monde le lirait)
  const run = async (action, message) => {
    try {
      await action();
      if (message) addLog(userName, message);
      load();
      return true;
    } catch (e) {
      toast(e.status, e.detail);
      return false;
    }
  };

  const submit = async e => {
    e.preventDefault();
    if (form.type === 'pct' && Number(form.v) > 100) return toast(422, 'Une remise en pourcentage ne dépasse pas 100 %.');
    if (form.from && form.until && form.until < form.from) return toast(422, 'La date de fin doit suivre la date de début.');
    const ok = await run(
      () => (form.id ? promoService.update(form.id, form) : promoService.create(form)),
      form.id ? 'a révisé un code de remise.' : 'a émis un nouveau code de remise.'
    );
    if (ok) setForm(null);
    return ok;
  };

  const toggle = p => run(() => promoService.update(p.id, { active: !p.active }));
  const remove = p => {
    if (window.confirm(`Supprimer le code ${p.code} ?`)) run(() => promoService.remove(p.id));
  };

  return (
    <>
      <div className="dash-toolbar">
        <p className="muted small m0">Les codes sont vérifiés par le serveur au panier puis au paiement.</p>
        {!form && <button type="button" className="btn sm" onClick={() => openForm(null)}>+ Nouveau code</button>}
      </div>

      {form && (
        <form className="dash-form" onSubmit={submit} aria-label={form.id ? `Modifier le code ${form.code}` : 'Nouveau code de remise'}>
          <div>
            <label className="lbl" htmlFor="d-code">Code</label>
            <input id="d-code" ref={firstField} className="fld upper" required minLength={2} maxLength={50} pattern="[A-Za-z0-9_\-]+"
              title="Lettres, chiffres, tiret ou souligné" value={form.code} onChange={set('code')} readOnly={Boolean(form.id)} />
          </div>
          <div>
            <label className="lbl" htmlFor="d-type">Type</label>
            <select id="d-type" className="fld" value={form.type} onChange={set('type')}>
              <option value="pct">Pourcentage (%)</option>
              <option value="abs">Montant fixe (Cu)</option>
            </select>
          </div>
          <div>
            <label className="lbl" htmlFor="d-v">Valeur</label>
            <input id="d-v" className="fld" type="number" required min="0.01" max={form.type === 'pct' ? 100 : undefined} step="0.01" value={form.v} onChange={set('v')} />
          </div>
          <div>
            <label className="lbl" htmlFor="d-max">Utilisations max.</label>
            <input id="d-max" className="fld" type="number" min="1" step="1" placeholder="illimité" value={form.maxUses} onChange={set('maxUses')} />
          </div>
          <div>
            <label className="lbl" htmlFor="d-from">Valable du</label>
            <input id="d-from" className="fld" type="date" value={form.from} onChange={set('from')} />
          </div>
          <div>
            <label className="lbl" htmlFor="d-until">au</label>
            <input id="d-until" className="fld" type="date" min={form.from || undefined} value={form.until} onChange={set('until')} />
          </div>
          <div className="actions">
            <button type="submit" className="btn sm">{form.id ? 'Enregistrer' : 'Émettre le code'}</button>
            <button type="button" className="btn ghost sm" onClick={() => setForm(null)}>Annuler</button>
          </div>
        </form>
      )}

      {promos === null && <p className="muted" role="status">Lecture des codes…</p>}
      {promos?.length === 0 && <p className="muted">Aucun code de remise.</p>}
      {promos?.length > 0 && (
        <table className="tbl">
          <thead>
            <tr>
              <th scope="col">Code</th><th scope="col">Remise</th><th scope="col">Validité</th>
              <th scope="col">Utilisations</th><th scope="col">État</th><th scope="col">Actions</th>
            </tr>
          </thead>
          <tbody>
            {promos.map(p => (
              <tr key={p.id}>
                <td><strong>{p.code}</strong></td>
                <td>−{p.type === 'pct' ? `${fr(p.v)} %` : `${fr(p.v)} Cu`}</td>
                <td className="muted small">
                  {p.from || p.until ? `${p.from ? new Date(p.from).toLocaleDateString('fr-FR') : '…'} → ${p.until ? new Date(p.until).toLocaleDateString('fr-FR') : '…'}` : 'Sans limite'}
                </td>
                <td>{p.used}{p.maxUses ? ` / ${p.maxUses}` : ''}</td>
                <td><span className={`pill ${PILL[p.state] ?? 'off'}`}>{p.stateLabel}</span></td>
                <td>
                  <div className="card-actions">
                    <button type="button" className="btn ghost sm" aria-label={`Modifier le code ${p.code}`} onClick={() => openForm(p)}>Modifier</button>
                    <button type="button" className="btn ghost sm" aria-label={`${p.active ? 'Désactiver' : 'Activer'} le code ${p.code}`} onClick={() => toggle(p)}>
                      {p.active ? 'Désactiver' : 'Activer'}
                    </button>
                    {p.used === 0 && (
                      <button type="button" className="btn ghost sm danger-text" aria-label={`Supprimer le code ${p.code}`} onClick={() => remove(p)}>Supprimer</button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
