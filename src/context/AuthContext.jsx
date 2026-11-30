/* Authentification : rôle courant, connexion en 2 étapes, mode invité, déconnexion */
import { createContext, useCallback, useContext, useMemo, useState } from 'react';
import { authService } from '../services/authService';
import { session } from '../services/session';
import { useLogs } from './LogContext';
import { DEMO_EMAIL } from '../data/demo';
import { displayName } from '../utils/format';
import { levelOf } from '../constants/roles';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const saved = session.get();
  const [role, setRole] = useState(saved?.role ?? null); // null = pas connecté
  const [email, setEmail] = useState(saved?.email ?? DEMO_EMAIL);
  const [pending, setPending] = useState(null); // { email, demoRole } entre l'étape 1 et 2
  const { addLog } = useLogs();

  const userName = displayName(email, role);

  /** Étape 1 : mot de passe → envoi du code */
  const requestCode = useCallback(async (mail, password, demoRole) => {
    await authService.login(mail, password);
    setEmail(mail);
    setPending({ email: mail, demoRole });
  }, []);

  /** Étape 2 : code reçu par e-mail → session ouverte */
  const verifyCode = useCallback(async code => {
    const { token, role: newRole } = await authService.verify2fa(pending.email, code, pending.demoRole);
    session.set({ token, role: newRole, email: pending.email });
    setRole(newRole);
    setPending(null);
    addLog(displayName(pending.email, newRole), 'a prouvé sa citoyenneté (2FA validée).', 'ok');
  }, [pending, addLog]);

  const enterAsGuest = useCallback(() => {
    session.set({ token: null, role: 'invite', email });
    setRole('invite');
    addLog('Visiteur anonyme', 'est entré en lecture seule.');
  }, [email, addLog]);

  const logout = useCallback(() => {
    if (role) addLog(userName, 's’est déconnecté.');
    session.clear();
    setRole(null);
    setPending(null);
  }, [role, userName, addLog]);

  const value = useMemo(
    () => ({ role, email, userName, level: levelOf(role), pending, requestCode, verifyCode, enterAsGuest, logout }),
    [role, email, userName, pending, requestCode, verifyCode, enterAsGuest, logout]
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// oxlint-disable-next-line react/only-export-components -- le hook est volontairement exporté avec son Provider
export const useAuth = () => useContext(AuthContext);
