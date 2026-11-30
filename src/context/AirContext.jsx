/* Moniteur de toxicité : taux de soufre en temps réel + mode « Alerte rouge ».
   - Mode simulé : on génère les valeurs ici (comme la maquette).
   - Mode API : les valeurs arrivent par WebSocket (WS /ws/air), générées côté Python. */
import { createContext, useCallback, useContext, useEffect, useMemo, useReducer, useRef } from 'react';
import useInterval from '../hooks/useInterval';
import useWebSocket from '../hooks/useWebSocket';
import { useLogs } from './LogContext';
import { USE_MOCK, WS_URL, SULFUR_THRESHOLD } from '../config';

const AirContext = createContext(null);
const HISTORY = 48; // nombre de points sur la courbe

const initialState = {
  sulfur: 46,
  spikeN: 0, // nombre de ticks d'éruption restants
  hist: Array.from({ length: HISTORY }, (_, i) => 42 + Math.sin(i / 4) * 9 + (i % 5))
};

/* Ajoute une nouvelle mesure et garde les 48 dernières */
const push = (state, value, spikeN) => ({ sulfur: value, spikeN, hist: [...state.hist.slice(-(HISTORY - 1)), value] });

/* Le reducer reste "pur" : le bruit aléatoire est calculé avant le dispatch */
function airReducer(state, action) {
  switch (action.type) {
    case 'tick': {
      let value = state.sulfur + (45 - state.sulfur) * 0.08 + action.noise; // retour vers 45 + bruit
      let spikeN = state.spikeN;
      if (spikeN > 0) { value += 11; spikeN -= 1; }
      return push(state, Math.max(4, Math.min(140, value)), spikeN);
    }
    case 'set':
      return push(state, action.value, state.spikeN);
    case 'spike':
      return { ...state, spikeN: 5 };
    case 'vent':
      return push(state, Math.min(state.sulfur, 40), 0);
    default:
      return state;
  }
}

export function AirProvider({ children }) {
  const [state, dispatch] = useReducer(airReducer, initialState);
  const { addLog } = useLogs();
  const alert = state.sulfur > SULFUR_THRESHOLD;

  // Simulation locale toutes les 1,25 s
  useInterval(() => dispatch({ type: 'tick', noise: (Math.random() - 0.5) * 9 }), USE_MOCK ? 1250 : null);

  // Flux réel du serveur Python : { "sulfur": 52.3 }
  useWebSocket(`${WS_URL}/ws/air`, msg => dispatch({ type: 'set', value: msg.sulfur }), !USE_MOCK);

  // Consigne PDF : modification dynamique du DOM → classe "alert" sur <body>
  useEffect(() => {
    document.body.classList.toggle('alert', alert);
  }, [alert]);

  // Journalise l'entrée et la sortie d'alerte (pas au premier rendu)
  const wasAlert = useRef(alert);
  useEffect(() => {
    if (alert === wasAlert.current) return;
    if (alert) addLog('Moniteur', `ALERTE ROUGE : soufre à ${Math.round(state.sulfur)} ppm.`, 'alert');
    else addLog('Moniteur', 'Retour à la normale, air respirable.', 'ok');
    wasAlert.current = alert;
  }, [alert, state.sulfur, addLog]);

  const spike = useCallback(() => dispatch({ type: 'spike' }), []);
  const vent = useCallback(() => dispatch({ type: 'vent' }), []);

  const value = useMemo(
    () => ({ sulfur: state.sulfur, hist: state.hist, alert, spike, vent }),
    [state.sulfur, state.hist, alert, spike, vent]
  );
  return <AirContext.Provider value={value}>{children}</AirContext.Provider>;
}

// oxlint-disable-next-line react/only-export-components -- le hook est volontairement exporté avec son Provider
export const useAir = () => useContext(AirContext);
