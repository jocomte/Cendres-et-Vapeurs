/* Configuration lue dans le fichier .env (Vite n'expose que les variables VITE_*) */

/** true = tout est simulé dans le navigateur ; false = appels réels à l'API */
export const USE_MOCK = import.meta.env.VITE_USE_MOCK !== 'false';

/** Authentification : simulée ou réelle (vrai e-mail SMTP via le serveur FastAPI de server/).
    Par défaut, suit VITE_USE_MOCK. On peut brancher la vraie connexion seule
    (VITE_USE_MOCK_AUTH=false) pendant que le reste du site reste simulé. */
const mockAuthEnv = import.meta.env.VITE_USE_MOCK_AUTH;
export const USE_MOCK_AUTH = mockAuthEnv === undefined ? USE_MOCK : mockAuthEnv !== 'false';

/** Planning (éphémérides + notes de quart) : simulé ou réel (tables SQL via server/planning.py).
    Par défaut, suit VITE_USE_MOCK. VITE_USE_MOCK_PLANNING=false branche la vraie API. */
const mockPlanningEnv = import.meta.env.VITE_USE_MOCK_PLANNING;
export const USE_MOCK_PLANNING = mockPlanningEnv === undefined ? USE_MOCK : mockPlanningEnv !== 'false';

/** Adresse de l'API REST (FastAPI) */
// Vide par défaut : les appels passent par le proxy de Vite (voir vite.config.js).
// À renseigner seulement si l'API est hébergée ailleurs (ex. https://api.mon-site.fr).
export const API_URL = import.meta.env.VITE_API_URL ?? '';

/** Adresse WebSocket déduite de l'API : http → ws, https → wss */
export const WS_URL = API_URL
  ? API_URL.replace(/^http/, 'ws')
  : `${window.location.protocol === 'https:' ? 'wss' : 'ws'}://${window.location.host}`;

/** Seuil d'alerte rouge (ppm de soufre) */
export const SULFUR_THRESHOLD = 75;
