/* Configuration lue dans le fichier .env (Vite n'expose que les variables VITE_*) */

/** true = tout est simulé dans le navigateur ; false = appels réels à l'API.
    Sans réglage, c'est l'API réelle : le mode simulé (rôle choisi librement, code 418207) ne s'active
    que sur demande explicite (VITE_USE_MOCK=true), jamais par oubli le jour de la démo. */
export const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true';

/** Authentification : simulée ou réelle (vrai e-mail SMTP via l'API FastAPI de backend/).
    Par défaut, suit VITE_USE_MOCK. On peut brancher la vraie connexion seule
    (VITE_USE_MOCK_AUTH=false) pendant que le reste du site reste simulé. */
const mockAuthEnv = import.meta.env.VITE_USE_MOCK_AUTH;
export const USE_MOCK_AUTH = mockAuthEnv === undefined ? USE_MOCK : mockAuthEnv === 'true';

/** Interrupteur d'un domaine : suit VITE_USE_MOCK sauf si sa propre variable est définie */
const flag = value => (value === undefined ? USE_MOCK : value === 'true');

/** Boutique (vitrine, likes, remises, commandes, factures) : issues #10 et #11 */
export const USE_MOCK_SHOP = flag(import.meta.env.VITE_USE_MOCK_SHOP);

/** Télégraphe (chat WebSocket) : issue #13 */
export const USE_MOCK_CHAT = flag(import.meta.env.VITE_USE_MOCK_CHAT);

/** Moniteur d'air (WebSocket /ws/air, mesures générées en Python) : issue #14 */
export const USE_MOCK_AIR = flag(import.meta.env.VITE_USE_MOCK_AIR);

/** Colonie : bureau de poste (#16), journal (#17), planning et notes de quart */
export const USE_MOCK_COLONY = flag(import.meta.env.VITE_USE_MOCK_COLONY);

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
