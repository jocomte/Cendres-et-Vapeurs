/* Planning, notes de quart, utilisateurs, contact et journal.
   ★ = endpoint cité dans la maquette ; les autres sont des propositions à valider. */
import api from './api';
import { USE_MOCK_AUTH, USE_MOCK_COLONY as USE_MOCK } from '../config'; // interrupteur de la colonie
import { toEventsByDay, toLog, toNote, toUser } from './mappers';
import { MONTH } from '../data/planning';
import { fake } from './mock';
import { EVENTS } from '../data/planning';
import { DEMO_NOTES, DEMO_USERS, DEMO_LOGS } from '../data/demo';
import { uid } from '../utils/format';

/* --- Notes de quart ---
   Le PDF exige qu'elles soient persistées en SQL via l'API.
   En mode simulé, on utilise le localStorage pour montrer la persistance. */
const NOTES_KEY = 'cv-notes';
const readNotes = () => {
  try { return JSON.parse(localStorage.getItem(NOTES_KEY)) ?? DEMO_NOTES; } catch { return DEMO_NOTES; }
};

export const noteService = {
  /** ★ GET /api/notes */
  list() {
    if (USE_MOCK) return fake(readNotes(), 0);
    return api.get('/api/notes', { params: { month: MONTH.key } }).then(rows => rows.map(toNote));
  },
  /** ★ POST /api/notes — le back lie la note à l'identifiant du citoyen (JWT) */
  create(note) {
    if (USE_MOCK) {
      const saved = { ...note, id: uid('n') };
      localStorage.setItem(NOTES_KEY, JSON.stringify([...readNotes(), saved])); // remplacé par POST /api/notes
      return fake(saved, 0);
    }
    // Le back attend une vraie date ; il lie la note au citoyen grâce au jeton
    const noteDate = `${MONTH.key}-${String(note.day).padStart(2, '0')}`;
    return api.post('/api/notes', { note_date: noteDate, shift: note.shift, content: note.text }).then(toNote);
  }
};

export const eventService = {
  byMonth(month) {
    if (USE_MOCK) return fake(EVENTS, 0);
    return api.get('/api/events', { params: { month } }).then(toEventsByDay);
  }
};

/* --- Utilisateurs (dashboard) : en mode simulé, la liste vit en mémoire
   comme si elle était sur le serveur (les changements survivent à la navigation). */
let mockUsers = structuredClone(DEMO_USERS);

/* Les comptes sont gérés par le même serveur que la connexion :
   on suit donc VITE_USE_MOCK_AUTH (false = vrais comptes de la table users). */
export const userService = {
  list() {
    if (USE_MOCK_AUTH) return fake(mockUsers, 0);
    return api.get('/api/users').then(rows => rows.map(toUser));
  },
  updateRole(id, role) {
    if (USE_MOCK_AUTH) {
      mockUsers = mockUsers.map(u => (u.id === id ? { ...u, role } : u));
      return fake({ ok: true }, 0);
    }
    return api.patch(`/api/users/${id}/role`, { role });
  }
};

export const contactService = {
  /** Le back formate la missive et l'envoie via SendGrid / Mailtrap. Réponse : 202 + id */
  send(form) {
    if (USE_MOCK) return fake({ id: uid('msg') }, 300);
    return api.post('/api/contact', form);
  }
};

export const logService = {
  /** ★ GET /api/logs */
  list() {
    if (USE_MOCK) return fake(DEMO_LOGS, 0);
    return api.get('/api/logs').then(rows => rows.map(toLog));
  }
};
