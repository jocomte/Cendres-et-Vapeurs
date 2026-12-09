/* Données de démonstration : elles jouent le rôle de la base SQL
   tant que le back-end n'est pas branché (VITE_USE_MOCK=true). */

export const DEMO_EMAIL = 'ada.ferraille@zone-franche.org';
export const DEMO_OTP = '418207'; // code 2FA de démo (normalement généré et envoyé par l'API)

export const DEMO_ORDERS = [
  { num: 'FAC-2026-0040', date: '08/02/2026', client: 'Oscar Rivet', items: 3, total: 71.5, state: 'delivered', status: 'Livrée', payment: 'Jeton' },
  { num: 'FAC-2026-0041', date: '09/02/2026', client: 'Lise Charbon', items: 1, total: 48, state: 'paid', status: 'Payée', payment: 'Jeton' }
];

/* Notes de quart et éphémérides du mode simulé (mêmes données que database/mysql/seed.sql) */
export const DEMO_NOTES = [
  { id: 'n1', date: '2026-02-12', shift: 'matin', author: 'Gaspard Soupape', content: 'Chaudière B relancée à 5,2 bars. Rien à signaler côté valves.' },
  { id: 'n2', date: '2026-02-12', shift: 'soir', author: 'Lise Charbon', content: 'Exercice d’alerte : 4 min pour rejoindre les abris. Trop lent, on refait jeudi.' }
];

const DEMO_EVENT_DAYS = {
  ravitaillement: [2, 9, 16, 23, 26], maintenance: [3, 12, 17, 19, 24, 26], couvre_feu: [6, 7, 13, 14, 20, 21, 27, 28],
  conseil: [12, 26], alerte: [12, 19, 26], filtres: [9, 19, 23]
};
export const DEMO_EVENTS = Object.entries(DEMO_EVENT_DAYS).flatMap(([type, days]) =>
  days.map(d => ({ id: `e_${type}_${d}`, type, date: `2026-02-${String(d).padStart(2, '0')}` }))
);

export const DEMO_CHAT = [
  { id: 'c1', who: 'Gaspard Soupape', role: 'Admin', t: '08:14', text: 'Chaudière B relancée. Pression stable.', me: false },
  { id: 'c2', who: 'Lise Charbon', role: 'Éditeur', t: '08:31', text: '40 bobines de cuivre arrivées avec le convoi nord, catalogue à jour.', me: false },
  { id: 'c3', who: 'Gaspard Soupape', role: 'Admin', t: '08:33', text: 'Parfait. Montez le stock, la demande grimpe.', me: false }
];

/* Réponses automatiques du télégraphe en mode simulé */
export const CHAT_REPLIES = [
  'Bien reçu. Je transmets au secteur 4.',
  'Noté. Les valves tiennent pour l’instant.',
  'Le convoi a 20 minutes de retard, prévoyez large.',
  'Confirmé. Fermez le canal après lecture.'
];

export const DEMO_LOGS = [
  { id: 'l4', t: '08:40', who: 'Convoi nord', text: 'Arrivée de 40 bobines de cuivre au dépôt 3.', kind: 'info' },
  { id: 'l3', t: '08:12', who: 'Chaudière B', text: 'Redémarrage réussi après maintenance.', kind: 'ok' },
  { id: 'l2', t: '07:55', who: 'Moniteur', text: 'Pic de soufre à 81 ppm, résorbé en 4 minutes.', kind: 'alert' },
  { id: 'l1', t: '07:30', who: 'Oscar Rivet', text: 'A troqué 3 rations contre une lampe à huile.', kind: 'info' }
];

export const DEMO_USERS = [
  { id: 'u1', name: 'Ada Ferraille', mail: 'ada.ferraille@zone-franche.org', role: 'admin', fa: true, last: 'à l’instant' },
  { id: 'u2', name: 'Gaspard Soupape', mail: 'g.soupape@zone-franche.org', role: 'admin', fa: true, last: 'il y a 12 min' },
  { id: 'u3', name: 'Lise Charbon', mail: 'lise.c@zone-franche.org', role: 'editor', fa: true, last: 'il y a 40 min' },
  { id: 'u4', name: 'Oscar Rivet', mail: 'oscar.rivet@zone-franche.org', role: 'user', fa: true, last: 'hier' },
  { id: 'u5', name: 'Nina Vapeur', mail: 'nina.v@zone-franche.org', role: 'user', fa: false, last: 'il y a 3 jours' }
];

export const CONTACT_SUBJECTS = ['Ravitaillement', 'Réclamation sur une commande', 'Signalement de fuite', 'Candidature à la Guilde'];
