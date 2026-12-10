/* Télégraphe de l'ombre (chat éditeurs + admins).
   - Mode simulé : un camarade répond automatiquement après 1,4 s.
   - Mode API (issue #13) :
     · connexion WebSocket sur /ws/telegraphe, jeton envoyé dans le 1er message : le serveur vérifie
       le rôle à la connexion ET à chaque envoi (Éditeur / Admin seulement) ;
     · l'historique est relu depuis SQL (GET /api/telegraphe/messages) ;
     · on n'envoie que le texte : l'auteur et le rôle sont lus dans le jeton
       côté serveur (impossible d'écrire au nom de quelqu'un d'autre).
   Le contexte vit au-dessus des pages : l'historique survit à la navigation. */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import useWebSocket from '../hooks/useWebSocket';
import { useAuth } from './AuthContext';
import api from '../services/api';
import { session } from '../services/session';
import { toMessage } from '../services/mappers';
import { DEMO_CHAT, CHAT_REPLIES } from '../data/demo';
import { ROLE_LABEL } from '../constants/roles';
import { USE_MOCK_CHAT as USE_MOCK, WS_URL } from '../config'; // interrupteur du télégraphe
import { now, uid } from '../utils/format';

const ChatContext = createContext(null);

export function ChatProvider({ children }) {
  const { userName, role, level } = useAuth();
  const [messages, setMessages] = useState(DEMO_CHAT);
  const [typing, setTyping] = useState(false);
  const replyTimer = useRef(null);
  const allowed = level >= 2;

  useEffect(() => () => clearTimeout(replyTimer.current), []);

  // Mode API : historique persisté en SQL
  useEffect(() => {
    if (USE_MOCK || !allowed) return;
    api.get('/api/telegraphe/messages')
      .then(rows => setMessages(rows.map(r => toMessage(r, userName))))
      .catch(() => setMessages([]));
  }, [allowed, userName]);

  // Message diffusé par le serveur (ligne de shadow_telegraph_messages + auteur)
  const receive = useCallback(msg => {
    if (msg.type === 'error') return; // ex. rôle insuffisant : le serveur ferme alors la connexion
    setMessages(list => [...list, toMessage(msg, userName)]);
  }, [userName]);

  const token = session.token() ?? '';
  // Jeton dans le premier message, jamais dans l'URL (journaux du serveur, historique du navigateur)
  const authMessage = useMemo(() => ({ type: 'auth', token }), [token]);
  const { status, send: wsSend } = useWebSocket(`${WS_URL}/ws/telegraphe`, receive, !USE_MOCK && allowed, authMessage);

  const send = useCallback(text => {
    if (!USE_MOCK) return wsSend({ content: text });

    setMessages(list => [...list, { id: uid('c'), who: userName, role: ROLE_LABEL[role], t: now(), text, me: true }]);
    setTyping(true);
    replyTimer.current = setTimeout(() => {
      setTyping(false);
      const reply = CHAT_REPLIES[Math.floor(Math.random() * CHAT_REPLIES.length)];
      setMessages(list => [...list, { id: uid('c'), who: 'Lise Charbon', role: 'Éditeur', t: now(), text: reply, me: false }]);
    }, 1400);
    return undefined;
  }, [userName, role, wsSend]);

  const connected = USE_MOCK || status === 'open';
  const refused = !USE_MOCK && status === 'refused';
  const value = useMemo(() => ({ messages, typing, send, connected, refused }), [messages, typing, send, connected, refused]);
  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>;
}

// oxlint-disable-next-line react/only-export-components -- le hook est volontairement exporté avec son Provider
export const useChat = () => useContext(ChatContext);
