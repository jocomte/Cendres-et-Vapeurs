/* Session stockée dans sessionStorage : on reste connecté si on recharge
   la page, et on est déconnecté à la fermeture de l'onglet.

   Sécurité (issue #9) :
   - le jeton JWT est vérifié au chargement : s'il a expiré, la session est effacée ;
   - aucune donnée sensible (mot de passe, code 2FA) n'est jamais stockée ;
   - le serveur revérifie le jeton à chaque appel : modifier le rôle dans le
     navigateur ne donne aucun droit réel sur l'API.
   (Encore plus sûr : un cookie httpOnly posé par le serveur, illisible par JavaScript.) */
const KEY = 'cv-session';

/** Lit la date d'expiration (exp, en secondes) dans la partie centrale d'un JWT */
function expiresAt(token) {
  try {
    const payload = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')));
    return payload.exp ? payload.exp * 1000 : null;
  } catch {
    return null; // jeton de démo (pas un vrai JWT) : pas d'expiration
  }
}

export const session = {
  get() {
    try {
      const data = JSON.parse(sessionStorage.getItem(KEY));
      const exp = data?.token ? expiresAt(data.token) : null;
      if (exp && exp < Date.now()) { this.clear(); return null; } // jeton expiré
      return data;
    } catch {
      return null;
    }
  },
  set(data) {
    sessionStorage.setItem(KEY, JSON.stringify(data));
  },
  clear() {
    sessionStorage.removeItem(KEY);
  },
  token() {
    return this.get()?.token || null;
  }
};
