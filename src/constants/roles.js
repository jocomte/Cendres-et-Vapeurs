/* Rôles et niveaux d'accès (consigne PDF : 4 niveaux stricts) */
export const ROLE_LABEL = { invite: 'Invité', user: 'Utilisateur', editor: 'Éditeur', admin: 'Administrateur' };
export const ROLE_LVL = { invite: 0, user: 1, editor: 2, admin: 3 };

/** Niveau numérique d'un rôle (null = pas connecté → traité comme invité) */
export const levelOf = role => ROLE_LVL[role || 'invite'];

/* Pages affichées dans la navigation : chemin, libellé, niveau requis.
   Ajouter une page ici suffit pour qu'elle apparaisse dans le menu. */
export const PAGES = [
  { path: 'vitrine', label: 'Vitrine', level: 0 },
  { path: 'panier', label: 'Panier', level: 1 },
  { path: 'planning', label: 'Planning', level: 0 },
  { path: 'moniteur', label: 'Moniteur', level: 0 },
  { path: 'telegraphe', label: 'Télégraphe', level: 2 },
  { path: 'poste', label: 'Bureau de poste', level: 0 },
  { path: 'journal', label: 'Journal', level: 0 },
  { path: 'dashboard', label: 'Dashboard', level: 2 }
];

/** Message d'erreur simulant la réponse 401 / 403 de l'API */
export function deniedError(page, role) {
  return {
    status: role === 'invite' ? 401 : 403,
    detail: page.level === 1 ? 'Accréditation Utilisateur requise.' : 'Réservé aux éditeurs et administrateurs.'
  };
}
