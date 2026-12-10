import { useCallback, useEffect, useRef, useState } from 'react';

/**
 * Connexion WebSocket native (compatible avec les WebSockets de FastAPI).
 * - `onMessage` reçoit chaque message déjà décodé depuis le JSON ;
 * - reconnexion automatique toutes les 3 s si la connexion tombe ;
 * - pas de reconnexion si le serveur refuse l'accès (codes 4000+, ex. 4403 = rôle insuffisant) ;
 * - `enabled = false` → aucune connexion (mode simulé) ;
 * - `authMessage` : envoyé dès l'ouverture (ex. {type: 'auth', token}). Le jeton ne passe jamais dans
 *   l'URL, qui finirait dans les journaux du serveur et l'historique du navigateur.
 */
export default function useWebSocket(url, onMessage, enabled = true, authMessage = null) {
  const socket = useRef(null);
  const handler = useRef(onMessage);
  const [status, setStatus] = useState('closed'); // 'open' | 'closed' | 'refused'

  useEffect(() => {
    handler.current = onMessage;
  }, [onMessage]);

  useEffect(() => {
    if (!enabled) return undefined;
    let stopped = false;
    let retry;

    const connect = () => {
      const ws = new WebSocket(url);
      socket.current = ws;
      ws.onopen = () => {
        if (authMessage) ws.send(JSON.stringify(authMessage));
        setStatus('open');
      };
      ws.onmessage = event => {
        try { handler.current(JSON.parse(event.data)); } catch { /* message non JSON ignoré */ }
      };
      ws.onclose = event => {
        if (event.code >= 4000) { setStatus('refused'); return; } // refus volontaire du serveur
        setStatus('closed');
        if (!stopped) retry = setTimeout(connect, 3000);
      };
    };
    connect();

    return () => {
      stopped = true;
      clearTimeout(retry);
      socket.current?.close();
    };
  }, [url, enabled, authMessage]);

  const send = useCallback(data => {
    if (socket.current?.readyState === WebSocket.OPEN) socket.current.send(JSON.stringify(data));
  }, []);

  return { status, send };
}
