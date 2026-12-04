/* Planning : types d'éphémérides, niveaux de pression, quarts et outils de dates.
   Les dates circulent partout au format texte « AAAA-MM-JJ » (comme l'API),
   ce qui évite les décalages de fuseau horaire. */

/* Types d'événements : les clés sont celles de la colonne colony_events.event_type */
export const EVT_KIND = {
  ravitaillement: { color: '#8FCB7A', short: 'Ravitaillement', label: 'Ravitaillement — convoi nord', time: '07:00' },
  maintenance: { color: '#F0A04B', short: 'Maint. chaudière', label: 'Maintenance de la chaudière B', time: '10:00' },
  couvre_feu: { color: '#8FC1EE', short: 'Couvre-feu', label: 'Couvre-feu renforcé', time: '21:00' },
  conseil: { color: '#D9A6F0', short: 'Conseil', label: 'Séance du Grand Conseil', time: '15:00' },
  alerte: { color: '#FF7A6A', short: 'Exercice alerte', label: 'Exercice d’alerte soufre', time: '18:00' },
  filtres: { color: '#F0C987', short: 'Filtres', label: 'Inspection des filtres à air', time: '09:00' }
};

/* Niveaux de « pression » d'une journée (0 à 3 selon le nombre d'événements) */
export const PRESSURE = [
  { name: 'Jour calme', short: 'Calme', color: '#8FCB7A' },
  { name: 'Activité normale', short: 'Activité', color: '#D4A75A' },
  { name: 'Journée chargée', short: 'Chargé', color: '#F0A04B' },
  { name: 'Haute pression', short: 'Haute pression', color: '#FF8A7A' }
];

/** Niveau de pression (0 à 3) d'un jour selon son nombre d'événements */
export const pressureLevel = count => Math.min(3, count);

export const SHIFTS = {
  matin: { label: 'Matin · 06 h–14 h', short: 'Matin', color: '#F0C987' },
  soir: { label: 'Soir · 14 h–22 h', short: 'Soir', color: '#8FC1EE' }
};

export const WEEKDAYS = ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim'];
const MONTHS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
const WEEKDAYS_LONG = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'];

/* ---------- Dates « AAAA-MM-JJ » ---------- */
const pad = n => String(n).padStart(2, '0');

/** Date JavaScript (heure locale) → « AAAA-MM-JJ » */
export const toISO = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

/** « AAAA-MM-JJ » → Date JavaScript à midi (heure locale, à l'abri des changements d'heure) */
export const fromISO = iso => {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(y, m - 1, d, 12);
};

export const todayISO = () => toISO(new Date());

/** Ajoute (ou retire) des jours à une date « AAAA-MM-JJ » */
export const addDays = (iso, n) => {
  const d = fromISO(iso);
  d.setDate(d.getDate() + n);
  return toISO(d);
};

/** Même jour (ou dernier jour possible) n mois plus tard, ramené au 1er */
export const addMonths = (iso, n) => {
  const d = fromISO(iso);
  return toISO(new Date(d.getFullYear(), d.getMonth() + n, 1, 12));
};

/** « AAAA-MM » d'une date */
export const monthKey = iso => iso.slice(0, 7);

/** Lundi de la semaine qui contient cette date */
export const weekStart = iso => addDays(iso, -((fromISO(iso).getDay() + 6) % 7));

/** Les 7 jours (lundi → dimanche) de la semaine qui contient cette date */
export const weekDays = iso => Array.from({ length: 7 }, (_, i) => addDays(weekStart(iso), i));

/** Cases d'un mois : null pour les cases vides avant le 1er, puis chaque date du mois */
export function monthGrid(iso) {
  const first = fromISO(`${monthKey(iso)}-01`);
  const offset = (first.getDay() + 6) % 7; // lundi = 0
  const days = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate();
  return [
    ...Array.from({ length: offset }, () => null),
    ...Array.from({ length: days }, (_, i) => `${monthKey(iso)}-${pad(i + 1)}`)
  ];
}

/** « décembre 2026 » */
export const monthLabel = iso => {
  const d = fromISO(iso);
  return `${MONTHS[d.getMonth()]} ${d.getFullYear()}`;
};

/** « jeudi 12 février » */
export const dayLabel = iso => {
  const d = fromISO(iso);
  return `${WEEKDAYS_LONG[(d.getDay() + 6) % 7]} ${d.getDate()} ${MONTHS[d.getMonth()]}`;
};

/** « 9 – 15 février 2026 » */
export const weekLabel = iso => {
  const [first, last] = [weekStart(iso), addDays(weekStart(iso), 6)].map(fromISO);
  const start = first.getMonth() === last.getMonth() ? first.getDate() : `${first.getDate()} ${MONTHS[first.getMonth()]}`;
  return `${start} – ${last.getDate()} ${MONTHS[last.getMonth()]} ${last.getFullYear()}`;
};

/** Mois (« AAAA-MM ») à charger pour afficher une liste de dates */
export const monthsOf = dates => [...new Set(dates.filter(Boolean).map(monthKey))];

/** Regroupe une liste d'objets { date, … } par date */
export const groupByDate = items =>
  items.reduce((acc, it) => ({ ...acc, [it.date]: [...(acc[it.date] || []), it] }), {});
