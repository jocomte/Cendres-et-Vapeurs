/* Calendrier mensuel ou hebdomadaire. La couleur de fond d'un jour dépend de
   sa « pression » (nombre d'événements) → jours chargés repérables d'un coup d'œil. */
import { EVT_KIND, PRESSURE, SHIFTS, WEEKDAYS, dayLabel, fromISO, monthKey, pressureLevel, todayISO } from '../../data/planning';

export default function Calendar({ view, cells, month, eventsByDate, notesByDate, selected, onSelect, loading }) {
  const today = todayISO();

  return (
    <div className={`plate calendar ${view}`} aria-busy={loading}>
      <div className="cal-h" aria-hidden="true">
        {WEEKDAYS.map(d => <span key={d}>{d}</span>)}
      </div>
      <div className="cal">
        {cells.map((date, i) => {
          if (!date) return <div key={`vide${i}`} aria-hidden="true" />;

          const events = eventsByDate[date] || [];
          const notes = notesByDate[date] || [];
          const level = pressureLevel(events.length);
          const outside = monthKey(date) !== month; // semaine à cheval sur deux mois
          const shifts = Object.keys(SHIFTS).filter(s => notes.some(n => n.shift === s));
          const label = `${dayLabel(date)}, ${events.length || 'aucun'} événement${events.length > 1 ? 's' : ''}, ${PRESSURE[level].name.toLowerCase()}${notes.length ? `, ${notes.length} note${notes.length > 1 ? 's' : ''} de quart` : ''}`;
          const shown = view === 'week' ? events : events.slice(0, 2);

          return (
            <button
              key={date}
              type="button"
              className={`day p${level} ${outside ? 'outside' : ''}`}
              aria-pressed={selected === date}
              aria-label={label}
              onClick={() => onSelect(date)}
            >
              <span className="day-top">
                <strong>{fromISO(date).getDate()}</strong>
                {date === today && <span className="today">AUJ.</span>}
                {events.length > 0 && <span className="count" title={PRESSURE[level].name}>{events.length}</span>}
              </span>

              {shown.map(e => (
                <span key={e.id} className="ev" style={{ borderColor: EVT_KIND[e.type]?.color }}>
                  {view === 'week' && <b>{e.time} </b>}
                  {view === 'week' ? e.title : EVT_KIND[e.type]?.short}
                </span>
              ))}
              {events.length > shown.length && <span className="more">+{events.length - shown.length} autre{events.length - shown.length > 1 ? 's' : ''}</span>}

              {view === 'week' && (
                <span className="week-notes">
                  {Object.entries(SHIFTS).map(([key, s]) => {
                    const n = notes.filter(x => x.shift === key).length;
                    return <span key={key} style={{ color: n ? s.color : undefined }} className={n ? '' : 'muted'}>{s.short} : {n || '—'}</span>;
                  })}
                </span>
              )}

              <span className="bars" aria-hidden="true">
                {events.map(e => <i key={e.id} style={{ background: EVT_KIND[e.type]?.color }} />)}
              </span>
              {view === 'month' && shifts.length > 0 && (
                <span className="note-dots" aria-hidden="true">
                  {shifts.map(s => <i key={s} style={{ background: SHIFTS[s].color }} title={`Note du quart du ${s}`} />)}
                </span>
              )}
            </button>
          );
        })}
      </div>
    </div>
  );
}
