/* Planning, notes de quart, utilisateurs, contact et journal.
   ★ = endpoint cité dans la maquette. */
import api from './api';
import { USE_MOCK_AUTH, USE_MOCK_COLONY as USE_MOCK } from '../config'; // interrupteur de la colonie
import { toEvent, toLog, toNote, toUser } from './mappers';
import { fake } from './mock';
import { EVT_KIND } from '../data/planning';
import { DEMO_EVENTS, DEMO_NOTES, DEMO_USERS, DEMO_LOGS } from '../data/demo';
import { uid } from '../utils/format';

/* --- Planning : éphémérides + notes de quart ---
   Vraie API (backend/app/routers/colony.py, tables colony_events et shift_notes) quand
   VITE_USE_MOCK_COLONY=false. Sinon, simulation dans le localStorage.
   Les réponses de l'API (event_type, event_date…) sont traduites par mappers.js ;
   en écriture, l'API accepte directement les noms du front (type, date, time). */
const store = (key, initial) => ({
  read() {
    try { return JSON.parse(localStorage.getItem(key)) ?? initial; } catch { return initial; }
  },
  write(list) { localStorage.setItem(key, JSON.stringify(list)); }
});
const mockEvents = store('cv-events', DEMO_EVENTS.map(e => ({ ...e, title: EVT_KIND[e.type].label, time: EVT_KIND[e.type].time })));
const mockNotes = store('cv-notes-v2', DEMO_NOTES);
const inMonth = month => item => item.date.startsWith(month);

export const eventService = {
  /** GET /api/events?month=AAAA-MM → [{ id, type, title, date, time }] */
  byMonth(month) {
    if (USE_MOCK) return fake(mockEvents.read().filter(inMonth(month)), 0);
    return api.get('/api/events', { params: { month } }).then(rows => rows.map(toEvent));
  },
  /** POST /api/events — Éditeur ou Administrateur */
  create(event) {
    if (USE_MOCK) {
      const kind = EVT_KIND[event.type];
      const saved = { ...event, id: uid('e'), title: event.title || kind.label, time: event.time || kind.time };
      mockEvents.write([...mockEvents.read(), saved]);
      return fake(saved, 0);
    }
    return api.post('/api/events', event).then(toEvent);
  },
  /** PUT /api/events/:id */
  update(id, event) {
    if (USE_MOCK) {
      const kind = EVT_KIND[event.type];
      const saved = { ...event, id, title: event.title || kind.label, time: event.time || kind.time };
      mockEvents.write(mockEvents.read().map(e => (e.id === id ? saved : e)));
      return fake(saved, 0);
    }
    return api.put(`/api/events/${id}`, event).then(toEvent);
  },
  /** DELETE /api/events/:id */
  remove(id) {
    if (USE_MOCK) {
      mockEvents.write(mockEvents.read().filter(e => e.id !== id));
      return fake(null, 0);
    }
    return api.delete(`/api/events/${id}`);
  }
};

export const noteService = {
  /** GET /api/notes?month=AAAA-MM → [{ id, date, shift, content, author, mine }] */
  byMonth(month, me) {
    if (USE_MOCK) return fake(mockNotes.read().filter(inMonth(month)).map(n => ({ ...n, mine: n.author === me })), 0);
    return api.get('/api/notes', { params: { month } }).then(rows => rows.map(toNote));
  },
  /** POST /api/notes — le serveur lie la note à l'id du citoyen lu dans le JWT.
      Une note par citoyen, par jour et par quart : un 2ᵉ envoi met à jour la 1ʳᵉ. */
  create({ date, shift, content }, me) {
    if (USE_MOCK) {
      const list = mockNotes.read();
      const old = list.find(n => n.date === date && n.shift === shift && n.author === me);
      const saved = { id: old?.id ?? uid('n'), date, shift, content, author: me, mine: true };
      mockNotes.write(old ? list.map(n => (n.id === old.id ? saved : n)) : [...list, saved]);
      return fake(saved, 0);
    }
    return api.post('/api/notes', { date, shift, content }).then(toNote);
  },
  /** PUT /api/notes/:id — l'auteur ou un Administrateur */
  update(id, content) {
    if (USE_MOCK) {
      const list = mockNotes.read().map(n => (n.id === id ? { ...n, content } : n));
      mockNotes.write(list);
      return fake({ ...list.find(n => n.id === id), mine: true }, 0);
    }
    return api.put(`/api/notes/${id}`, { content }).then(toNote);
  },
  /** DELETE /api/notes/:id — l'auteur ou un Administrateur */
  remove(id) {
    if (USE_MOCK) {
      mockNotes.write(mockNotes.read().filter(n => n.id !== id));
      return fake(null, 0);
    }
    return api.delete(`/api/notes/${id}`);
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
  },
  /** Administrateur. Réponse : { mode: 'deleted' | 'anonymized' } (anonymisé s'il a des commandes) */
  remove(id) {
    if (USE_MOCK_AUTH) {
      mockUsers = mockUsers.filter(u => u.id !== id);
      return fake({ ok: true, mode: 'deleted' }, 0);
    }
    return api.delete(`/api/users/${id}`);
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
