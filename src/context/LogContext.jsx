/* Journal des survivants : liste des dernières actions de la colonie */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { DEMO_LOGS } from '../data/demo';
import { logService } from '../services/colonyService';
import { USE_MOCK } from '../config';
import { now, uid } from '../utils/format';

const LogContext = createContext(null);
const MAX_LOGS = 60;

export function LogProvider({ children }) {
  const [logs, setLogs] = useState(DEMO_LOGS);

  // Avec la vraie API, on charge le flux depuis GET /api/logs
  useEffect(() => {
    if (!USE_MOCK) logService.list().then(setLogs).catch(() => {});
  }, []);

  /** Ajoute une entrée en haut du journal. kind : 'info' | 'ok' | 'alert' */
  const addLog = useCallback((who, text, kind = 'info') => {
    setLogs(list => [{ id: uid('l'), t: now(), who, text, kind }, ...list].slice(0, MAX_LOGS));
  }, []);

  const value = useMemo(() => ({ logs, addLog }), [logs, addLog]);
  return <LogContext.Provider value={value}>{children}</LogContext.Provider>;
}

// oxlint-disable-next-line react/only-export-components -- le hook est volontairement exporté avec son Provider
export const useLogs = () => useContext(LogContext);
