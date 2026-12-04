/* Calendrier mensuel. La couleur de fond d'un jour dépend de sa « pression »
   (nombre d'événements) → jours chargés repérables d'un coup d'œil. */
import { EVT_KIND, MONTH, PRESSURE, TODAY, pressureOf } from '../../data/planning';

const WEEK = ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim'];

export default function Calendar({ events, notes, selected, onSelect }) {
  const days = Array.from({ length: MONTH.days }, (_, i) => i + 1);

  return (
    <div className="plate calendar">
      <div className="cal-h" aria-hidden="true">
        {WEEK.map(d => <span key={d}>{d}</span>)}
      </div>
      <div className="cal" aria-label={`Calendrier de ${MONTH.label}`}>
        {Array.from({ length: MONTH.offset }, (_, i) => <div key={`e${i}`} aria-hidden="true" />)}

        {days.map(n => {
          const ev = (events[n] || []).map(k => EVT_KIND[k]);
          const nNotes = notes.filter(x => x.day === n).length;
          const level = pressureOf(events, n);
          const summary = `, ${ev.length || 'aucun'} événement${ev.length > 1 ? 's' : ''}, ${PRESSURE[level].name.toLowerCase()}${nNotes ? `, ${nNotes} note(s)` : ''}`;

          return (
            <button key={n} type="button" className={`day p${level}`} aria-pressed={selected === n} onClick={() => onSelect(n)}>
              <span className="day-top">
                <strong>{n}<span className="sr"> février</span></strong>
                {n === TODAY && <span className="today">AUJ.</span>}
              </span>
              {ev.slice(0, 2).map((e, i) => <span key={i} className="ev" style={{ borderColor: e.color }}>{e.short}</span>)}
              {ev.length > 2 && <span className="more">+{ev.length - 2} autre</span>}
              <span className="sr">{summary}</span>
              <span className="bars" aria-hidden="true">
                {ev.map((e, i) => <i key={i} style={{ background: e.color }} />)}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
