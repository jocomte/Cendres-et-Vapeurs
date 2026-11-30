/* Session stockée dans sessionStorage : on reste connecté si on recharge
   la page, et on est déconnecté à la fermeture de l'onglet. */
const KEY = 'cv-session';

export const session = {
  get() {
    try { return JSON.parse(sessionStorage.getItem(KEY)); } catch { return null; }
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
