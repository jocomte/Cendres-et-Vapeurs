import { useEffect, useRef } from 'react';

/**
 * Exécute `callback` toutes les `delay` ms (delay = null → en pause).
 * On garde le callback dans une ref pour toujours appeler sa dernière version
 * sans redémarrer le minuteur à chaque rendu.
 */
export default function useInterval(callback, delay) {
  const saved = useRef(callback);

  useEffect(() => {
    saved.current = callback;
  }, [callback]);

  useEffect(() => {
    if (delay === null) return undefined;
    const id = setInterval(() => saved.current(), delay);
    return () => clearInterval(id);
  }, [delay]);
}
