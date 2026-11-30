/* Calendrier de février 2026 (le 1er est un dimanche) */
export const MONTH = { label: 'février 2026', key: '2026-02', days: 28, offset: 6 /* cases vides avant le 1er (lun → dim) */ };
export const TODAY = 10;

export const EVT_KIND = {
  rav: { color: '#8FCB7A', short: 'Ravitaillement', label: 'Ravitaillement — convoi nord', time: '07 h 00' },
  mnt: { color: '#F0A04B', short: 'Maint. chaudière', label: 'Maintenance de la chaudière B', time: '10 h 00' },
  cvf: { color: '#8FC1EE', short: 'Couvre-feu', label: 'Couvre-feu renforcé', time: '21 h 00' },
  cns: { color: '#D9A6F0', short: 'Conseil', label: 'Séance du Grand Conseil', time: '15 h 00' },
  alr: { color: '#FF7A6A', short: 'Exercice alerte', label: 'Exercice d’alerte soufre', time: '18 h 00' },
  fil: { color: '#F0C987', short: 'Filtres', label: 'Inspection des filtres à air', time: '09 h 00' }
};

/* jour → liste de types d'événements (simule GET /api/events?month=2026-02) */
export const EVENTS = {
  2: ['rav'], 3: ['mnt'], 6: ['cvf'], 7: ['cvf'], 9: ['rav', 'fil'], 12: ['mnt', 'cns', 'alr'], 13: ['cvf'], 14: ['cvf'],
  16: ['rav'], 17: ['mnt'], 19: ['alr', 'fil', 'mnt'], 20: ['cvf'], 21: ['cvf'], 23: ['rav', 'fil'], 24: ['mnt'],
  26: ['cns', 'rav', 'alr', 'mnt'], 27: ['cvf'], 28: ['cvf']
};

/* Niveaux de "pression" d'une journée (0 à 3 selon le nombre d'événements) */
export const PRESSURE = [
  { name: 'Jour calme', color: '#8FCB7A' },
  { name: 'Activité normale', color: '#D4A75A' },
  { name: 'Journée chargée', color: '#F0A04B' },
  { name: 'Haute pression', color: '#FF8A7A' }
];

export const SHIFTS = {
  matin: { label: 'Matin · 06 h–14 h', color: '#F0C987' },
  soir: { label: 'Soir · 14 h–22 h', color: '#8FC1EE' }
};

/** Niveau de pression d'un jour (0 à 3) selon son nombre d'événements */
export const pressureOf = (events, day) => Math.min(3, (events[day] || []).length);
