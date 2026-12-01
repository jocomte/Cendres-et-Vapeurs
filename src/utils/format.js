/* Petites fonctions utilitaires partagées */

/** 12.5 → "12,50" (format français, 2 décimales) */
export const fr = n => n.toFixed(2).replace('.', ',');

/** Heure courante "08:42" */
export const now = () => new Date().toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });

/** Vérification simple d'une adresse e-mail */
export const isMail = v => /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v);

/** Arrondi à 2 décimales */
export const round2 = n => Math.round(n * 100) / 100;

/** Identifiant unique court (clé React, id de démo) */
export const uid = (prefix = 'id') => `${prefix}_${Math.random().toString(36).slice(2, 8)}`;

/** "ada.ferraille@…" → "Ada Ferraille" ; invité → "Visiteur anonyme" */
export function displayName(email, role) {
  if (role === 'invite') return 'Visiteur anonyme';
  return (email.split('@')[0] || 'citoyen')
    .split(/[._-]/)
    .map(w => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ');
}

/** Règle de mot de passe (identique au serveur). Renvoie un message ou '' */
export function passwordProblem(pwd) {
  if (pwd.length < 8) return 'mot de passe trop court (8 caractères minimum).';
  if (!/[A-Za-z]/.test(pwd) || !/\d/.test(pwd)) return 'le mot de passe doit contenir au moins une lettre et un chiffre.';
  return '';
}

/** Couleur du taux de soufre : vert, orange (vigilance) ou rouge (alerte) */
export const sulfurColor = (sulfur, alert) => (alert ? '#FF6A5A' : sulfur > 60 ? '#F0A04B' : '#8FCB7A');
