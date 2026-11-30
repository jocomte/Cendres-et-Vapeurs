/* Courbe des dernières mesures en SVG (rendu identique à la maquette).
   viewBox 600×200 : x = rang de la mesure, y = 200 - valeur/140*200 */
import { SULFUR_THRESHOLD } from '../../config';

const W = 600, H = 200, MAX = 140;
const y = v => (H - (v / MAX) * H).toFixed(1);

export default function SulfurChart({ hist, color, sulfur }) {
  const points = hist.map((v, i) => `${((i * W) / (hist.length - 1)).toFixed(1)},${y(v)}`).join(' ');
  const area = `0,${H} ${points} ${W},${H}`; // même tracé, refermé en bas → surface remplie
  const last = y(hist[hist.length - 1]);

  return (
    <svg
      className="chart"
      viewBox={`0 0 ${W} ${H}`}
      preserveAspectRatio="none"
      role="img"
      aria-label={`Courbe du taux de soufre sur les 60 dernières secondes, valeur actuelle ${Math.round(sulfur)} ppm, seuil d'alerte ${SULFUR_THRESHOLD} ppm`}
    >
      <defs>
        <linearGradient id="chart-fill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity=".35" />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      {[50, 100, 150].map(v => <line key={v} x1="0" y1={v} x2={W} y2={v} stroke="#2f261e" />)}
      <line x1="0" y1={y(SULFUR_THRESHOLD)} x2={W} y2={y(SULFUR_THRESHOLD)} stroke="#FF5A4A" strokeWidth="1.5" strokeDasharray="6 5" />
      <polygon points={area} fill="url(#chart-fill)" />
      <polyline className="chart-line" points={points} fill="none" stroke={color} strokeWidth="3" strokeLinejoin="round" />
      {/* Point lumineux sur la dernière mesure */}
      <circle cx={W - 4} cy={last} r="5" fill={color} className="chart-head-dot" />
    </svg>
  );
}
