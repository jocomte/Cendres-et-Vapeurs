/* Chronomètre de la colonie : éphémérides + notes de quart persistées en SQL
   (tables colony_events et shift_notes, via backend/app/routers/colony.py). */
import { useCallback, useEffect, useMemo, useState } from 'react';
import Calendar from '../components/planning/Calendar';
import DayPanel from '../components/planning/DayPanel';
import { useAuth } from '../context/AuthContext';
import { useLogs } from '../context/LogContext';
import { useUI } from '../context/UIContext';
import { eventService, noteService } from '../services/colonyService';
import {
  PRESSURE, addDays, addMonths, dayLabel, groupByDate, monthGrid, monthKey, monthLabel, monthsOf,
  pressureLevel, todayISO, weekDays, weekLabel
} from '../data/planning';
import '../styles/pages/planning.css';

export default function Planning() {
  const { level, userName } = useAuth();
  const { addLog } = useLogs();
  const { toast } = useUI();
  const [view, setView] = useState('month'); // 'month' | 'week'
  const [selected, setSelected] = useState(todayISO());
  // key = mois chargés ; tant qu'elle ne correspond pas aux mois affichés, on est en chargement
  const [data, setData] = useState({ key: null, events: [], notes: [] });

  // Jours affichés : le mois entier, ou la semaine (lundi → dimanche) du jour choisi
  const cells = useMemo(() => (view === 'month' ? monthGrid(selected) : weekDays(selected)), [view, selected]);
  const monthsKey = monthsOf(cells).join(',');
  const loading = data.key !== monthsKey;
  const { events, notes } = data;

  // Lecture depuis l'API des mois affichés (une semaine peut couvrir 2 mois)
  const fetchMonths = useCallback(async () => {
    const months = monthsKey.split(',');
    const [ev, no] = await Promise.all([
      Promise.all(months.map(m => eventService.byMonth(m))),
      Promise.all(months.map(m => noteService.byMonth(m, userName)))
    ]);
    return { key: monthsKey, events: ev.flat(), notes: no.flat() };
  }, [monthsKey, userName]);

  useEffect(() => {
    let alive = true; // ignore une réponse arrivée après un changement de mois
    fetchMonths()
      .then(d => alive && setData(d))
      .catch(e => {
        if (!alive) return;
        toast(e.status, e.detail);
        setData(d => ({ ...d, key: monthsKey }));
      });
    return () => { alive = false; };
  }, [fetchMonths, monthsKey, toast]);

  const reload = async () => setData(await fetchMonths());

  const eventsByDate = useMemo(() => groupByDate(events), [events]);
  const notesByDate = useMemo(() => groupByDate(notes), [notes]);

  // Charge du mois affiché : combien de jours à chaque niveau de pression
  const monthDays = useMemo(() => monthGrid(selected).filter(Boolean), [selected]);
  const load = useMemo(() => {
    const counts = [0, 0, 0, 0];
    monthDays.forEach(d => { counts[pressureLevel((eventsByDate[d] || []).length)] += 1; });
    return counts;
  }, [monthDays, eventsByDate]);
  const hotDays = monthDays.filter(d => pressureLevel((eventsByDate[d] || []).length) === 3);

  const move = step => setSelected(s => (view === 'month' ? addMonths(s, step) : addDays(s, 7 * step)));

  /* Toutes les actions renvoient true si l'API a accepté l'écriture */
  const run = async (action, log) => {
    try {
      await action();
      if (log) addLog(userName, log);
      await reload();
      return true;
    } catch (e) {
      toast(e.status, e.detail);
      return false;
    }
  };

  const actions = {
    saveNote: ({ id, date, shift, content }) => {
      if (!content) { toast(422, 'Une note vide ne sert à personne.'); return Promise.resolve(false); }
      return id
        ? run(() => noteService.update(id, content), `a corrigé sa note du quart du ${shift} (${dayLabel(date)}).`)
        : run(() => noteService.create({ date, shift, content }, userName), `a consigné une note du quart du ${shift} (${dayLabel(date)}).`);
    },
    deleteNote: note => run(() => noteService.remove(note.id), `a retiré une note du quart du ${note.shift} (${dayLabel(note.date)}).`),
    saveEvent: ({ id, ...event }) =>
      id
        ? run(() => eventService.update(id, event), `a modifié une éphéméride du ${dayLabel(event.date)}.`)
        : run(() => eventService.create(event), `a planifié une éphéméride le ${dayLabel(event.date)}.`),
    deleteEvent: event => run(() => eventService.remove(event.id), `a annulé « ${event.title} » (${dayLabel(event.date)}).`)
  };

  return (
    <section aria-labelledby="t-plan">
      <div className="head">
        <div>
          <p className="kicker">Le chronomètre de la colonie</p>
          <h1 id="t-plan" className="page-title">Éphémérides — {view === 'month' ? monthLabel(selected) : weekLabel(selected)}</h1>
        </div>
        <div className="plan-tools">
          <div className="seg" role="group" aria-label="Vue du calendrier">
            <button type="button" className={`btn ghost sm ${view === 'month' ? 'on' : ''}`} aria-pressed={view === 'month'} onClick={() => setView('month')}>Mois</button>
            <button type="button" className={`btn ghost sm ${view === 'week' ? 'on' : ''}`} aria-pressed={view === 'week'} onClick={() => setView('week')}>Semaine</button>
          </div>
          <div className="seg" role="group" aria-label="Navigation">
            <button type="button" className="btn ghost sm" onClick={() => move(-1)} aria-label={view === 'month' ? 'Mois précédent' : 'Semaine précédente'}>‹</button>
            <button type="button" className="btn ghost sm" onClick={() => setSelected(todayISO())}>Aujourd’hui</button>
            <button type="button" className="btn ghost sm" onClick={() => move(1)} aria-label={view === 'month' ? 'Mois suivant' : 'Semaine suivante'}>›</button>
          </div>
        </div>
      </div>

      {/* Synoptique : la charge du mois lisible d'un coup d'œil */}
      <div className="plate load-strip" aria-label={`Charge de ${monthLabel(selected)}`}>
        {PRESSURE.map((p, i) => (
          <div key={p.name} className={`load-cell p${i}`}>
            <strong>{load[i]}</strong>
            <span>{p.short}</span>
          </div>
        ))}
        <div className="load-hot">
          <span className="lbl m0">Haute pression</span>
          {hotDays.length
            ? hotDays.map(d => (
                <button key={d} type="button" className="chip hot" onClick={() => setSelected(d)}>{dayLabel(d)}</button>
              ))
            : <span className="muted small">aucun jour ce mois-ci</span>}
        </div>
      </div>

      <div className="row">
        <Calendar
          view={view}
          cells={cells}
          month={monthKey(selected)}
          eventsByDate={eventsByDate}
          notesByDate={notesByDate}
          selected={selected}
          onSelect={setSelected}
          loading={loading}
        />
        <DayPanel
          date={selected}
          events={eventsByDate[selected] || []}
          notes={notesByDate[selected] || []}
          canWrite={level >= 1}
          canPlan={level >= 2}
          actions={actions}
        />
      </div>
    </section>
  );
}
