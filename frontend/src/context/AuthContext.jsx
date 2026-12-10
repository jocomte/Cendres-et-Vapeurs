/* Authentification : rôle courant, inscription, connexion en 2 étapes,
   mode invité, déconnexion. Le rôle n'est accordé qu'APRÈS validation du code 2FA
   (critère d'acceptation de l'issue #9 : pas de Dashboard sans 2FA). */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { authService } from '../services/authService';
import { session } from '../services/session';
import { useLogs } from './LogContext';
import { DEMO_EMAIL } from '../data/demo';
import { displayName } from '../utils/format';
import { levelOf } from '../constants/roles';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const saved = session.get(); // null si absent ou jeton expiré
  const [role, setRole] = useState(saved?.role ?? null); // null = pas connecté
  const [email, setEmail] = useState(saved?.email ?? DEMO_EMAIL);
  const [name, setName] = useState(saved?.name ?? null);
  const [pending, setPending] = useState(null); // { email, demoRole, name, isNew } entre l'étape 1 et 2
  const { addLog } = useLogs();

  const userName = role === 'invite' ? 'Visiteur anonyme' : name || displayName(email, role);

  /** Inscription → le serveur crée le compte et envoie un code */
  const register = useCallback(async (newName, mail, password) => {
    const res = await authService.register(newName, mail, password);
    setEmail(mail);
    setPending({ email: mail, demoRole: 'user', name: newName, isNew: true, mode: res?.mode });
  }, []);

  /** Connexion étape 1 : mot de passe → envoi du code */
  const requestCode = useCallback(async (mail, password, demoRole) => {
    const res = await authService.login(mail, password);
    setEmail(mail);
    setPending({ email: mail, demoRole, name: null, isNew: false, mode: res?.mode });
  }, []);

  /** Connexion par code (sans mot de passe) → même écran 2FA ensuite */
  const requestLoginCode = useCallback(async mail => {
    const res = await authService.loginCode(mail);
    setEmail(mail);
    setPending({ email: mail, demoRole: 'user', name: null, isNew: false, viaCode: true, mode: res?.mode });
  }, []);

  /** Renvoie un nouveau code à la même adresse */
  const resendCode = useCallback(() => authService.resend(pending.email), [pending]);

  /** Étape 2 : code reçu par e-mail → session ouverte */
  const verifyCode = useCallback(async code => {
    const res = await authService.verify2fa(pending.email, code, pending.demoRole);
    const finalName = res.name || pending.name || displayName(pending.email, res.role);
    session.set({ token: res.token, role: res.role, email: pending.email, name: finalName });
    setRole(res.role);
    setName(finalName);
    setPending(null);
    addLog(finalName, pending.isNew ? 'a rejoint la colonie (inscription validée).' : 'a prouvé sa citoyenneté (2FA validée).', 'ok');
  }, [pending, addLog]);

  const enterAsGuest = useCallback(() => {
    session.set({ token: null, role: 'invite', email, name: null });
    setRole('invite');
    addLog('Visiteur anonyme', 'est entré en lecture seule.');
  }, [email, addLog]);

  const endSession = useCallback(() => {
    if (role) addLog(userName, 's’est déconnecté.');
    session.clear();
    setRole(null);
    setName(null);
    setPending(null);
  }, [role, userName, addLog]);

  /** Déconnexion demandée : le serveur ferme aussi le jeton (refusé ensuite, même s'il a été copié).
      Sans réponse du serveur, on déconnecte quand même le navigateur. */
  const logout = useCallback(() => {
    const token = session.token(); // lu AVANT d'effacer la session : la requête part après
    if (token) authService.logout(token).catch(() => {});
    endSession();
  }, [endSession]);

  // L'API a refusé le jeton (expiré, falsifié ou déjà fermé) → déconnexion locale seulement
  useEffect(() => {
    window.addEventListener('cv:unauthorized', endSession);
    return () => window.removeEventListener('cv:unauthorized', endSession);
  }, [endSession]);

  const value = useMemo(
    () => ({ role, email, userName, level: levelOf(role), pending, register, requestCode, requestLoginCode, verifyCode, resendCode, enterAsGuest, logout }),
    [role, email, userName, pending, register, requestCode, requestLoginCode, verifyCode, resendCode, enterAsGuest, logout]
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// oxlint-disable-next-line react/only-export-components -- le hook est volontairement exporté avec son Provider
export const useAuth = () => useContext(AuthContext);
