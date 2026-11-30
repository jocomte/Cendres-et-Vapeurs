import { useCallback, useEffect, useRef, useState } from 'react';

/**
 * Connexion WebSocket native (compatible avec les WebSockets de FastAPI).
 * - `onMessage` reçoit chaque message déjà décodé depuis le JSON ;
 * - reconnexion automatique toutes les 3 s si la connexion tombe ;
 * - `enabled = false` → aucune connexion (mode simulé).
 */
export default function useWebSocket(url, onMessage, enabled = true) {
  const socket = useRef(null);
  const handler = useRef(onMessage);
  const [status, setStatus] = useState('closed');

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
      ws.onopen = () => setStatus('open');
      ws.onmessage = event => {
        try { handler.current(JSON.parse(event.data)); } catch { /* message non JSON ignoré */ }
      };
      ws.onclose = () => {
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
  }, [url, enabled]);

  const send = useCallback(data => {
    if (socket.current?.readyState === WebSocket.OPEN) socket.current.send(JSON.stringify(data));
  }, []);

  return { status, send };
}
