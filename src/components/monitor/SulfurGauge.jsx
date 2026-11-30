/* Manomètre + jauge + statut du taux de soufre */
import Manometer from './Manometer';
import { SULFUR_THRESHOLD } from '../../config';

const MAX = 140;

export default function SulfurGauge({ sulfur, alert, color }) {
  const value = Math.round(sulfur);
  const status = alert ? 'ALERTE ROUGE — confinement' : sulfur > 60 ? 'Vigilance — air chargé' : 'Nominal — air respirable';

  return (
    <div className="col">
      <Manometer value={sulfur} color={color} />
      <div className="meter" role="meter" aria-label="Niveau de soufre" aria-valuemin={0} aria-valuemax={MAX} aria-valuenow={value} aria-valuetext={`${value} ppm`}>
        <i style={{ width: `${Math.min(100, (sulfur / MAX) * 100).toFixed(1)}%`, background: color }} />
        <b style={{ left: `${(SULFUR_THRESHOLD / MAX) * 100}%` }} />
      </div>
      <div className="muted meter-scale">
        <span>0</span><span>seuil {SULFUR_THRESHOLD}</span><span>{MAX}</span>
      </div>
      <p className={`status ${alert ? 'blink' : ''}`} style={{ color }} aria-live="polite">{status}</p>
    </div>
  );
}
