/* Panneau latéral du jour choisi :
   - éphémérides (Éditeur / Admin : ajouter, modifier, annuler) ;
   - notes de quart séparées matin / soir (Utilisateur connecté : écrire,
     corriger ou retirer SES notes). */
import { useState } from 'react';
import { EVT_KIND, PRESSURE, SHIFTS, dayLabel, pressureLevel } from '../../data/planning';

const EMPTY_EVENT = { id: null, type: 'ravitaillement', time: '', title: '' };

export default function DayPanel({ date, events, notes, canWrite, canPlan, actions }) {
  const pressure = PRESSURE[pressureLevel(events.length)];

  return (
    <aside className="plate col day-panel" aria-labelledby="t-day">
      <h2 id="t-day" className="day-title">{dayLabel(date)}</h2>
      <p className="pressure" style={{ color: pressure.color }}>
        {pressure.name} · {events.length} événement{events.length > 1 ? 's' : ''}
      </p>

      {/* key = date : le formulaire se referme quand on change de jour */}
      <Events key={date} date={date} events={events} canPlan={canPlan} actions={actions} />

      <h3 className="notes-title">Notes de quart</h3>
      {Object.entries(SHIFTS).map(([key, s]) => (
        <ShiftNotes
          key={`${date}-${key}`}
          date={date}
          shift={key}
          info={s}
          notes={notes.filter(n => n.shift === key)}
          canWrite={canWrite}
          actions={actions}
        />
      ))}
      {!canWrite && <p className="muted m0 small">Les invités consultent le planning mais ne consignent pas de notes.</p>}
    </aside>
  );
}

/* ---------- Éphémérides du jour ---------- */
function Events({ date, events, canPlan, actions }) {
  const [form, setForm] = useState(null); // null = fermé, sinon l'événement en cours d'édition

  const submit = async e => {
    e.preventDefault();
    const ok = await actions.saveEvent({ id: form.id, type: form.type, date, time: form.time || null, title: form.title.trim() || null });
    if (ok) setForm(null);
  };

  const remove = event => {
    if (window.confirm(`Annuler « ${event.title} » ?`)) actions.deleteEvent(event);
  };

  return (
    <>
      {events.length ? (
        <ul className="evt-list">
          {events.map(e => (
            <li key={e.id} className="evt" style={{ borderColor: EVT_KIND[e.type]?.color }}>
              <span><strong>{e.time}</strong> — {e.title}</span>
              {canPlan && (
                <span className="evt-actions">
                  <button type="button" className="link" onClick={() => setForm({ id: e.id, type: e.type, time: e.time, title: e.title })}>Modifier</button>
                  <button type="button" className="link danger" onClick={() => remove(e)}>Annuler</button>
                </span>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p className="muted m0 small">Aucun événement. Profitez du calme, il ne dure jamais.</p>
      )}

      {canPlan && !form && (
        <button type="button" className="btn ghost sm" onClick={() => setForm(EMPTY_EVENT)}>+ Planifier une éphéméride</button>
      )}

      {canPlan && form && (
        <form className="col event-form" onSubmit={submit}>
          <label className="lbl m0" htmlFor="f-type">Type</label>
          <select
            id="f-type"
            className="fld"
            value={form.type}
            onChange={e => setForm(f => ({ ...f, type: e.target.value }))}
          >
            {Object.entries(EVT_KIND).map(([key, k]) => <option key={key} value={key}>{k.short}</option>)}
          </select>
          <div className="row tight">
            <div className="col grow">
              <label className="lbl m0" htmlFor="f-time">Heure</label>
              <input id="f-time" className="fld" type="time" value={form.time} placeholder={EVT_KIND[form.type].time}
                onChange={e => setForm(f => ({ ...f, time: e.target.value }))} />
            </div>
            <div className="col grow2">
              <label className="lbl m0" htmlFor="f-title">Titre (facultatif)</label>
              <input id="f-title" className="fld" maxLength={255} value={form.title} placeholder={EVT_KIND[form.type].label}
                onChange={e => setForm(f => ({ ...f, title: e.target.value }))} />
            </div>
          </div>
          <div className="row tight">
            <button className="btn sm grow" type="submit">{form.id ? 'Enregistrer' : 'Planifier'}</button>
            <button className="btn ghost sm" type="button" onClick={() => setForm(null)}>Fermer</button>
          </div>
        </form>
      )}
    </>
  );
}

/* ---------- Notes d'un quart (matin OU soir) ---------- */
function ShiftNotes({ date, shift, info, notes, canWrite, actions }) {
  const [editing, setEditing] = useState(null); // id de la note corrigée, ou 'new'
  const [draft, setDraft] = useState('');

  const open = note => { setEditing(note ? note.id : 'new'); setDraft(note ? note.content : ''); };
  const close = () => { setEditing(null); setDraft(''); };

  const submit = async e => {
    e.preventDefault();
    const ok = await actions.saveNote({ id: editing === 'new' ? null : editing, date, shift, content: draft.trim() });
    if (ok) close();
  };

  const remove = note => {
    if (window.confirm('Retirer cette note de quart ?')) actions.deleteNote(note);
  };

  const formId = `f-note-${shift}`;
  return (
    <section className="shift-block" style={{ borderColor: info.color }} aria-label={`Quart du ${shift}`}>
      <h4 className="shift-title" style={{ color: info.color }}>{info.label}</h4>

      {notes.length ? notes.map(n => (
        editing === n.id ? null : (
          <div key={n.id} className="note">
            <div>{n.author}</div>
            {n.content}
            {n.mine && (
              <span className="evt-actions">
                <button type="button" className="link" onClick={() => open(n)}>Modifier</button>
                <button type="button" className="link danger" onClick={() => remove(n)}>Supprimer</button>
              </span>
            )}
          </div>
        )
      )) : <p className="muted m0 small">Aucune note pour ce quart.</p>}

      {canWrite && editing === null && (
        <button type="button" className="btn ghost sm" onClick={() => open(null)}>+ Note du {shift}</button>
      )}

      {canWrite && editing !== null && (
        <form className="col note-form" onSubmit={submit}>
          <label className="lbl m0" htmlFor={formId}>{editing === 'new' ? `Consigner une note du ${shift}` : 'Corriger la note'}</label>
          <textarea id={formId} className="fld" rows="3" maxLength={2000} autoFocus
            placeholder="Pression chaudière B stable, filtre 3 à changer…" value={draft} onChange={e => setDraft(e.target.value)} />
          <div className="row tight">
            <button className="btn sm grow" type="submit">Enregistrer</button>
            <button className="btn ghost sm" type="button" onClick={close}>Fermer</button>
          </div>
        </form>
      )}
    </section>
  );
}
