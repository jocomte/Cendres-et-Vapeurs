/* Instance Axios unique utilisée par tous les services.
   - ajoute automatiquement le jeton JWT dans l'en-tête Authorization ;
   - renvoie directement les données JSON ;
   - transforme toute erreur en { status, detail } (format d'erreur JSON de FastAPI). */
import axios from 'axios';
import { API_URL } from '../config';
import { session } from './session';

const api = axios.create({ baseURL: API_URL, timeout: 8000 });

api.interceptors.request.use(config => {
  const token = session.token();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  response => response.data,
  error => {
    const status = error.response?.status ?? 500;
    // Jeton refusé sur une route protégée → on prévient AuthContext, qui déconnecte
    const isAuthRoute = error.config?.url?.startsWith('/api/auth/');
    if (status === 401 && !isAuthRoute && session.token()) window.dispatchEvent(new Event('cv:unauthorized'));
    const detail = error.response?.data?.detail;
    // Pas de réponse, ou erreur 5xx sans message → le serveur Python ne tourne pas (le proxy Vite ne le trouve pas)
    const serverDown = !error.response || (status >= 500 && typeof detail !== 'string');
    return Promise.reject({
      status,
      detail: typeof detail === 'string'
        ? detail
        : serverDown ? 'serveur Python éteint : lancez backend/start-server.bat (port 8000).' : 'requête refusée.'
    });
  }
);

export default api;
