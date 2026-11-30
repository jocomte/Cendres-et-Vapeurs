import { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { useUI } from '../context/UIContext';

const DELAY = 420; // durée de l'écran « Mise en pression des rouages… » (comme la maquette)

/**
 * Retarde l'affichage de la nouvelle page pour laisser tourner les rouages.
 * Renvoie la « location affichée », qu'on passe à <Routes location={...}>.
 */
export default function useRouteTransition() {
  const location = useLocation();
  const [shown, setShown] = useState(location);
  const { setLoading } = useUI();

  useEffect(() => {
    // Même page (ex. simple changement de paramètre) : pas de chargement
    const samePage = location.pathname === shown.pathname;
    setLoading(!samePage);
    const timer = setTimeout(() => {
      setShown(location);
      setLoading(false);
      if (!samePage) {
        window.scrollTo(0, 0);
        document.getElementById('app')?.focus({ preventScroll: true }); // accessibilité : le focus suit la page
      }
    }, samePage ? 0 : DELAY);
    return () => clearTimeout(timer);
    // On ne réagit qu'au changement d'URL (shown/setLoading ne doivent pas relancer l'effet)
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [location]);

  return shown;
}
