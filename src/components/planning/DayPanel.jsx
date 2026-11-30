/* Panneau latéral : événements du jour, notes de quart et formulaire */
import { useState } from 'react';
import { EVT_KIND, MONTH, PRESSURE, SHIFTS, pressureOf } from '../../data/planning';

export default function DayPanel({ day, events, notes, canWrite, onAddNote }) {
  const [shift, setShift] = useState('matin');
  const [draft, setDraft] = useState(''); // le brouillon survit au changement de quart

  const dayEvents = (events[day] || []).map(k => EVT_KIND[k]);
  const dayNotes = notes.filter(n => n.day === day);
  const pressure = PRESSURE[pressureOf(events, day)];

  const submit = async e => {
    e.preventDefault();
    if (await onAddNote({ day, shift, text: draft.trim() })) setDraft('');
  };

  return (
    <aside className="plate col day-panel" aria-labelledby="t-day">
      <h2 id="t-day" className="day-title">{day} {MONTH.label}</h2>
      <p className="pressure" style={{ color: pressure.color }}>{pressure.name}</p>

      {dayEvents.length ? (
        <ul className="evt-list">
          {dayEvents.map((e, i) => (
            <li key={i} className="evt" style={{ borderColor: e.color }}><strong>{e.time}</strong> — {e.label}</li>
          ))}
        </ul>
      ) : (
        <p className="muted m0 small">Aucun événement. Profitez du calme, il ne dure jamais.</p>
      )}

      <h3 className="notes-title">Notes de quart</h3>
      {dayNotes.length ? dayNotes.map(n => (
        <div key={n.id} className="note">
          <div style={{ color: SHIFTS[n.shift].color }}>Quart du {n.shift} · {n.author}</div>
          {n.text}
        </div>
      )) : <p className="muted m0 small">Aucune note pour ce jour.</p>}

      {canWrite ? (
        <form className="col note-form" onSubmit={submit}>
          <fieldset className="shifts">
            <legend className="lbl">Quart</legend>
            {Object.entries(SHIFTS).map(([key, s]) => (
              <button key={key} type="button" className={`btn ghost grow ${shift === key ? 'on' : ''}`} aria-pressed={shift === key} onClick={() => setShift(key)}>
                {s.label}
              </button>
            ))}
          </fieldset>
          <label className="lbl m0" htmlFor="f-note">Consigner une note</label>
          <textarea id="f-note" className="fld" rows="3" placeholder="Pression chaudière B stable, filtre 3 à changer…" value={draft} onChange={e => setDraft(e.target.value)} />
          <button className="btn" type="submit">Enregistrer (POST /api/notes)</button>
        </form>
      ) : (
        <p className="muted m0 small">Les invités consultent le planning mais ne consignent pas de notes.</p>
      )}
    </aside>
  );
}
