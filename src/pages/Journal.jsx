/* Journal des survivants : flux public des dernières actions */
import { useLogs } from '../context/LogContext';
import '../styles/pages/journal.css';

const KIND_COLOR = { info: '#D4A75A', ok: '#8FCB7A', alert: '#FF6A5A' };

export default function Journal() {
  const { logs } = useLogs();

  return (
    <section aria-labelledby="t-log">
      <p className="kicker">Flux public · GET /api/logs</p>
      <h1 id="t-log" className="page-title">Journal des survivants</h1>
      <ol className="plate log stagger" aria-live="polite">
        {logs.map(l => (
          <li key={l.id}>
            <span className="muted log-time">{l.t}</span>
            <span className="dot" style={{ background: KIND_COLOR[l.kind] }} />
            <strong className="log-who">{l.who}</strong>
            <span className="log-text">{l.text}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}
