/* Chronomètre de la colonie : éphémérides + notes de quart persistées */
import { useEffect, useState } from 'react';
import Calendar from '../components/planning/Calendar';
import DayPanel from '../components/planning/DayPanel';
import { useAuth } from '../context/AuthContext';
import { useLogs } from '../context/LogContext';
import { useUI } from '../context/UIContext';
import { eventService, noteService } from '../services/colonyService';
import { MONTH } from '../data/planning';
import '../styles/pages/planning.css';

const LEGEND = [
  { label: 'Calme', cls: 'p0' }, { label: 'Activité', cls: 'p1' },
  { label: 'Chargé', cls: 'p2' }, { label: 'Haute pression', cls: 'p3' }
];

export default function Planning() {
  const { level, userName, email } = useAuth();
  const { addLog } = useLogs();
  const { toast } = useUI();
  const [events, setEvents] = useState({});
  const [notes, setNotes] = useState([]);
  const [day, setDay] = useState(12);

  // Chargement depuis l'API (ou les données simulées)
  useEffect(() => {
    eventService.byMonth(MONTH.key).then(setEvents).catch(e => toast(e.status, e.detail));
    noteService.list().then(setNotes).catch(e => toast(e.status, e.detail));
  }, [toast]);

  /** Renvoie true si la note a été enregistrée */
  const addNote = async ({ day: d, shift, text }) => {
    if (!text) { toast(422, 'Une note vide ne sert à personne.'); return false; }
    try {
      const saved = await noteService.create({ day: d, shift, text, author: userName, authorEmail: email });
      setNotes(list => [...list.filter(n => n.id !== saved.id), saved]); // même id = note du quart mise à jour
      addLog(userName, `a consigné une note du quart du ${shift} (${d} février).`);
      return true;
    } catch (e) {
      toast(e.status, e.detail);
      return false;
    }
  };

  return (
    <section aria-labelledby="t-plan">
      <div className="head">
        <div>
          <p className="kicker">Le chronomètre de la colonie</p>
          <h1 id="t-plan" className="page-title">Éphémérides — {MONTH.label}</h1>
        </div>
        <div className="legend" aria-label="Légende">
          {LEGEND.map(l => <span key={l.cls}><i className={`legend-${l.cls}`} />{l.label}</span>)}
        </div>
      </div>
      <div className="row">
        <Calendar events={events} notes={notes} selected={day} onSelect={setDay} />
        <DayPanel day={day} events={events} notes={notes} canWrite={level >= 1} onAddNote={addNote} />
      </div>
    </section>
  );
}
