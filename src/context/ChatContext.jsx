/* Télégraphe de l'ombre (chat éditeurs + admins).
   - Mode simulé : un camarade répond automatiquement après 1,4 s.
   - Mode API : WebSocket obligatoire (consigne PDF) sur WS /ws/telegraphe.
   Le contexte vit au-dessus des pages : l'historique survit à la navigation. */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import useWebSocket from '../hooks/useWebSocket';
import { useAuth } from './AuthContext';
import { DEMO_CHAT, CHAT_REPLIES } from '../data/demo';
import { ROLE_LABEL } from '../constants/roles';
import { USE_MOCK, WS_URL } from '../config';
import { now, uid } from '../utils/format';

const ChatContext = createContext(null);

export function ChatProvider({ children }) {
  const { userName, role, level } = useAuth();
  const [messages, setMessages] = useState(DEMO_CHAT);
  const [typing, setTyping] = useState(false);
  const replyTimer = useRef(null);

  useEffect(() => () => clearTimeout(replyTimer.current), []);

  // Message reçu du serveur : { who, role, t, text }
  const receive = useCallback(msg => {
    setMessages(list => [...list, { id: uid('c'), ...msg, me: msg.who === userName }]);
  }, [userName]);

  const { status, send: wsSend } = useWebSocket(`${WS_URL}/ws/telegraphe`, receive, !USE_MOCK && level >= 2);

  const send = useCallback(text => {
    const msg = { who: userName, role: ROLE_LABEL[role], t: now(), text };
    if (!USE_MOCK) return wsSend(msg); // le serveur renverra le message à tout le monde

    setMessages(list => [...list, { id: uid('c'), ...msg, me: true }]);
    setTyping(true);
    replyTimer.current = setTimeout(() => {
      setTyping(false);
      const text = CHAT_REPLIES[Math.floor(Math.random() * CHAT_REPLIES.length)];
      setMessages(list => [...list, { id: uid('c'), who: 'Lise Charbon', role: 'Éditeur', t: now(), text, me: false }]);
    }, 1400);
    return undefined;
  }, [userName, role, wsSend]);

  const connected = USE_MOCK || status === 'open';
  const value = useMemo(() => ({ messages, typing, send, connected }), [messages, typing, send, connected]);
  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>;
}

// oxlint-disable-next-line react/only-export-components -- le hook est volontairement exporté avec son Provider
export const useChat = () => useContext(ChatContext);
