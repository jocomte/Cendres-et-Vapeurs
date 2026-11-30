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
  error =>
    Promise.reject({
      status: error.response?.status ?? 500,
      detail: error.response?.data?.detail ?? 'Serveur injoignable.'
    })
);

export default api;
