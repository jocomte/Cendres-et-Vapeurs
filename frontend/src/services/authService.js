/* Authentification : inscription, connexion, code 2FA reçu par e-mail.
   - Mode simulé (VITE_USE_MOCK_AUTH=true) : code fixe 418207, aucun e-mail.
   - Mode réel : le serveur FastAPI (dossier backend/) vérifie le compte, génère
     un code et l'envoie VRAIMENT par SMTP à l'adresse saisie.
   ⚠ Si le back de l'équipe utilise d'autres URL, c'est ici seulement qu'il faut les changer. */
import api from './api';
import { USE_MOCK_AUTH } from '../config';
import { fake, fail } from './mock';
import { DEMO_OTP } from '../data/demo';

export const authService = {
  /** Inscription : crée le compte puis envoie un code de vérification */
  register(name, email, password) {
    if (USE_MOCK_AUTH) return fake({ sent: true, expires_in: 300 });
    return api.post('/api/auth/register', { name, email, password });
  },

  /** Connexion étape 1 : vérifie le mot de passe et déclenche l'envoi du code */
  login(email, password) {
    if (USE_MOCK_AUTH) return fake({ sent: true, expires_in: 300 });
    return api.post('/api/auth/login', { email, password });
  },

  /** Connexion sans mot de passe : envoie un code de connexion (vérifié ensuite par verify2fa) */
  loginCode(email) {
    if (USE_MOCK_AUTH) return fake({ sent: true, expires_in: 300 });
    return api.post('/api/auth/login-code', { email });
  },

  /** Mot de passe oublié, étape 1 : envoie un code de réinitialisation */
  forgotPassword(email) {
    if (USE_MOCK_AUTH) return fake({ sent: true, expires_in: 300 });
    return api.post('/api/auth/forgot-password', { email });
  },

  /** Mot de passe oublié, étape 2 : code + nouveau mot de passe */
  resetPassword(email, code, password) {
    if (USE_MOCK_AUTH) return code === DEMO_OTP ? fake({ ok: true }) : fail(401, 'code invalide ou expiré.');
    return api.post('/api/auth/reset-password', { email, code, password });
  },

  /** Renvoie un nouveau code (limité à un envoi toutes les 30 s côté serveur) */
  resend(email) {
    if (USE_MOCK_AUTH) return fake({ sent: true, expires_in: 300 });
    return api.post('/api/auth/resend', { email });
  },

  /** Déconnexion : le serveur refuse ensuite ce jeton jusqu'à son expiration */
  logout(token) {
    if (USE_MOCK_AUTH) return fake({ ok: true });
    return api.post('/api/auth/logout', null, { headers: { Authorization: `Bearer ${token}` } });
  },

  /** Étape 2 : vérifie le code. Réponse : { token, role, name } */
  verify2fa(email, code, demoRole) {
    if (USE_MOCK_AUTH) {
      return code === DEMO_OTP
        ? fake({ token: `demo.${Date.now()}`, role: demoRole, name: null })
        : fail(401, 'code invalide ou expiré.');
    }
    return api.post('/api/auth/verify-2fa', { email, code });
  }
};
