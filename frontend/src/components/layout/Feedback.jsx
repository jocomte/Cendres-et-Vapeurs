/* Éléments globaux d'information : bandeau d'alerte, toast, loader, footer */
import { useAir } from '../../context/AirContext';
import { useUI } from '../../context/UIContext';
import { useLogs } from '../../context/LogContext';
import { GearPair } from '../icons';
import { SULFUR_THRESHOLD } from '../../config';
import { version } from '../../../package.json'; // même numéro que l'API et le tag git

/** Bandeau rouge affiché quand le soufre dépasse le seuil */
export function AlertBanner() {
  const { sulfur, alert } = useAir();
  if (!alert) return null;
  return (
    <div id="alertBanner" role="alert">
      <span className="dot blink alert-dot" />
      <span>
        ALERTE ROUGE — soufre à {Math.round(sulfur)} ppm (seuil {SULFUR_THRESHOLD}). Masques obligatoires, rejoignez les abris pressurisés.
      </span>
    </div>
  );
}

/** Toast d'erreur au format JSON de l'API */
export function Toast() {
  const { toastData } = useUI();
  return (
    <div id="toast" role="status" aria-live="assertive" className={toastData ? '' : 'hidden'}>
      {toastData && `{ "status": ${toastData.status}, "detail": "${toastData.detail}" }`}
    </div>
  );
}

/** Écran de chargement « Mise en pression des rouages… » */
export function Loader() {
  const { loading } = useUI();
  if (!loading) return null;
  return (
    <div id="loader" className="fast" role="status" aria-label="Chargement">
      <GearPair scale={2.5} />
      <span>Mise en pression des rouages…</span>
    </div>
  );
}

/** Pied de page : dernière entrée du journal */
export function Footer() {
  const last = useLogs().logs[0];
  return (
    <footer className="site-footer">
      <div className="wrap">
        <span>
          Dernier signal : <span className="last-log">{last ? `${last.t} — ${last.who} ${last.text}` : ''}</span>
        </span>
        <span>API REST v{version} · FastAPI · MySQL · 200 OK</span>
      </div>
    </footer>
  );
}
