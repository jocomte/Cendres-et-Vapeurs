/* Télégraphe de l'ombre : chat interne éditeurs + administrateurs */
import { useEffect, useRef, useState } from 'react';
import { useChat } from '../context/ChatContext';
import { WS_URL } from '../config';
import '../styles/pages/telegraphe.css';

export default function Telegraphe() {
  const { messages, typing, send, connected, refused } = useChat();
  const [text, setText] = useState('');
  const logRef = useRef(null);

  // Défilement automatique vers le dernier message
  useEffect(() => {
    if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight;
  }, [messages, typing]);

  const submit = e => {
    e.preventDefault();
    const value = text.trim();
    if (!value) return;
    send(value);
    setText('');
  };

  return (
    <section aria-labelledby="t-chat">
      <div className="head">
        <div>
          <p className="kicker">Réservé éditeurs et administrateurs</p>
          <h1 id="t-chat" className="page-title">Le télégraphe de l'ombre</h1>
        </div>
        <span className={`ws-status ${connected ? 'on' : 'off'}`}>
          <span className="dot" />
          {refused ? 'Accès refusé par le serveur' : connected ? 'WebSocket connecté' : 'Connexion en cours…'} · {WS_URL}/ws/telegraphe
        </span>
      </div>

      <div className="plate chat">
        <div id="chatLog" ref={logRef} role="log" aria-live="polite" aria-label="Messages">
          {messages.map(m => (
            <div key={m.id} className={`msg ${m.me ? 'me' : ''}`}>
              <small>{m.who} · {m.role} · {m.t}</small>
              {m.text}
            </div>
          ))}
          {typing && <div className="blink muted tiny">Le télégraphe crépite…</div>}
        </div>
        <form className="chat-form" onSubmit={submit}>
          <label htmlFor="f-chat" className="sr">Message</label>
          <input id="f-chat" className="fld" placeholder="Transmettre un message chiffré…" autoComplete="off" value={text} onChange={e => setText(e.target.value)} />
          <button className="btn" type="submit">Envoyer</button>
        </form>
      </div>
    </section>
  );
}
