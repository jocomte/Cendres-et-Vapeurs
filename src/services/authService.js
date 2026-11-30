/* Authentification en deux temps : mot de passe, puis code 2FA par e-mail.
   ⚠ Endpoints proposés, à confirmer avec l'équipe back (non définis dans le PDF). */
import api from './api';
import { USE_MOCK } from '../config';
import { fake, fail } from './mock';
import { DEMO_OTP } from '../data/demo';

export const authService = {
  /** Étape 1 : vérifie le mot de passe et déclenche l'envoi du code (Mailtrap) */
  login(email, password) {
    if (USE_MOCK) return fake({ sent: true });
    return api.post('/api/auth/login', { email, password });
  },

  /** Étape 2 : vérifie le code. Réponse attendue : { token, role } */
  verify2fa(email, code, demoRole) {
    if (USE_MOCK) {
      // En démo, le rôle est choisi dans le formulaire. En réel, il vient de l'API (JWT).
      return code === DEMO_OTP
        ? fake({ token: `demo.${Date.now()}`, role: demoRole })
        : fail(401, 'code invalide ou expiré.');
    }
    return api.post('/api/auth/verify-2fa', { email, code });
  }
};
