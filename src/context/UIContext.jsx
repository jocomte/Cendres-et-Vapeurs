/* Contexte de l'interface : toast d'erreur et écran de chargement à rouages */
import { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react';

const UIContext = createContext(null);
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));

export function UIProvider({ children }) {
  const [toastData, setToastData] = useState(null); // { status, detail } ou null
  const [loading, setLoading] = useState(false);
  const timer = useRef(null);

  /** Affiche un toast façon réponse JSON de l'API pendant 3 s */
  const toast = useCallback((status, detail) => {
    setToastData({ status, detail });
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setToastData(null), 3000);
  }, []);

  /** Lance `task` en affichant le loader au moins `ms` millisecondes */
  const withLoader = useCallback(async (task, ms = 450) => {
    setLoading(true);
    try {
      const [result] = await Promise.all([task(), wait(ms)]);
      return result;
    } finally {
      setLoading(false);
    }
  }, []);

  const value = useMemo(
    () => ({ toastData, toast, loading, setLoading, withLoader }),
    [toastData, toast, loading, withLoader]
  );
  return <UIContext.Provider value={value}>{children}</UIContext.Provider>;
}

// oxlint-disable-next-line react/only-export-components -- le hook est volontairement exporté avec son Provider
export const useUI = () => useContext(UIContext);
