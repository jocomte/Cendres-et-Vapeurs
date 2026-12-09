/* Onglets accessibles : clic, ou flèches ← → / Début / Fin au clavier (pattern ARIA « tabs ») */
import { useRef } from 'react';

export default function Tabs({ tabs, active, onChange, label }) {
  const refs = useRef({});

  const onKeyDown = e => {
    const i = tabs.findIndex(t => t.key === active);
    const moves = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 };
    if (!(e.key in moves)) return;
    e.preventDefault();
    const next = tabs[(moves[e.key] + tabs.length) % tabs.length];
    onChange(next.key);
    refs.current[next.key]?.focus();
  };

  return (
    <div className="tabs" role="tablist" aria-label={label} onKeyDown={onKeyDown}>
      {tabs.map(t => (
        <button
          key={t.key}
          ref={el => { refs.current[t.key] = el; }}
          id={`tab-${t.key}`}
          type="button"
          role="tab"
          className="tab"
          aria-selected={active === t.key}
          aria-controls={`panel-${t.key}`}
          tabIndex={active === t.key ? 0 : -1}
          onClick={() => onChange(t.key)}
        >
          {t.label}
        </button>
      ))}
    </div>
  );
}
