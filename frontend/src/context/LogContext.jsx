/* Journal des survivants : liste des dernières actions de la colonie */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import useInterval from '../hooks/useInterval';
import { DEMO_LOGS } from '../data/demo';
import { logService } from '../services/colonyService';
import { USE_MOCK_COLONY as USE_MOCK } from '../config'; // interrupteur de la colonie
import { now, uid } from '../utils/format';

const LogContext = createContext(null);
const MAX_LOGS = 60;

export function LogProvider({ children }) {
  const [logs, setLogs] = useState(DEMO_LOGS);

  const refresh = useCallback(() => {
    if (!USE_MOCK) logService.list().then(setLogs).catch(() => {});
  }, []);

  /* Mode API : le journal est écrit PAR LE SERVEUR (table survivor_journal_logs)
     au moment où les actions ont lieu. Le site le relit toutes les 4 s. */
  useEffect(() => { refresh(); }, [refresh]);
  useInterval(refresh, USE_MOCK ? null : 4000);
  const refreshTimer = useRef(null);

  /** Ajoute une entrée en haut du journal. kind : 'info' | 'ok' | 'alert'
      Mode API : le serveur a déjà écrit l'entrée → on relit simplement le flux. */
  const addLog = useCallback((who, text, kind = 'info') => {
    if (!USE_MOCK) {
      clearTimeout(refreshTimer.current);
      refreshTimer.current = setTimeout(refresh, 600);
      return;
    }
    setLogs(list => [{ id: uid('l'), t: now(), who, text, kind }, ...list].slice(0, MAX_LOGS));
  }, [refresh]);

  const value = useMemo(() => ({ logs, addLog }), [logs, addLog]);
  return <LogContext.Provider value={value}>{children}</LogContext.Provider>;
}

// oxlint-disable-next-line react/only-export-components -- le hook est volontairement exporté avec son Provider
export const useLogs = () => useContext(LogContext);
