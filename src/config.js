/* Configuration lue dans le fichier .env (Vite n'expose que les variables VITE_*) */

/** true = tout est simulé dans le navigateur ; false = appels réels à l'API */
export const USE_MOCK = import.meta.env.VITE_USE_MOCK !== 'false';

/** Adresse de l'API REST (FastAPI) */
export const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

/** Adresse WebSocket déduite de l'API : http → ws, https → wss */
export const WS_URL = API_URL.replace(/^http/, 'ws');

/** Seuil d'alerte rouge (ppm de soufre) */
export const SULFUR_THRESHOLD = 75;
