/* Manomètre à aiguille en SVG (cadran de 240°, de 0 à 140 ppm).
   Calcul : une valeur v donne un angle a = -120° + v/140 × 240°
   (0° = aiguille verticale). Un point du cadran à l'angle a et au rayon r :
   x = cx + r·sin(a), y = cy − r·cos(a). */
import { SULFUR_THRESHOLD } from '../../config';

const MAX = 140, CX = 100, CY = 100, SWEEP = 240;
const angle = v => -SWEEP / 2 + (Math.min(Math.max(v, 0), MAX) / MAX) * SWEEP;
const point = (a, r) => {
  const rad = (a * Math.PI) / 180;
  return [CX + r * Math.sin(rad), CY - r * Math.cos(rad)];
};
/* Arc de cercle entre deux valeurs (zone rouge, zone orange) */
const arc = (from, to, r) => {
  const [x1, y1] = point(angle(from), r);
  const [x2, y2] = point(angle(to), r);
  const large = angle(to) - angle(from) > 180 ? 1 : 0;
  return `M ${x1} ${y1} A ${r} ${r} 0 ${large} 1 ${x2} ${y2}`;
};

const TICKS = Array.from({ length: MAX / 10 + 1 }, (_, i) => i * 10);

export default function Manometer({ value, color }) {
  return (
    <svg className="manometer" viewBox="0 0 200 172" aria-hidden="true">
      <defs>
        <radialGradient id="mano-face" cx="50%" cy="40%" r="65%">
          <stop offset="0%" stopColor="#2a221b" />
          <stop offset="100%" stopColor="#0e0b09" />
        </radialGradient>
        <linearGradient id="mano-bezel" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#f6d79c" />
          <stop offset="45%" stopColor="#b87333" />
          <stop offset="100%" stopColor="#4a2a12" />
        </linearGradient>
      </defs>

      {/* Boîtier en laiton + cadran */}
      <circle cx={CX} cy={CY} r="96" fill="url(#mano-bezel)" />
      <circle cx={CX} cy={CY} r="88" fill="url(#mano-face)" stroke="#000" strokeWidth="2" />

      {/* Zones de couleur : vigilance (60–75) et danger (75–140) */}
      <path d={arc(60, SULFUR_THRESHOLD, 74)} stroke="#F0A04B" strokeWidth="7" fill="none" opacity=".75" />
      <path d={arc(SULFUR_THRESHOLD, MAX, 74)} stroke="#FF5A4A" strokeWidth="7" fill="none" opacity=".85" />

      {/* Graduations : grande tous les 20, petite tous les 10 */}
      {TICKS.map(t => {
        const major = t % 20 === 0;
        const [x1, y1] = point(angle(t), major ? 62 : 66);
        const [x2, y2] = point(angle(t), 78);
        const [tx, ty] = point(angle(t), 50);
        return (
          <g key={t}>
            <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="#efe6d2" strokeWidth={major ? 2 : 1} opacity={major ? 0.9 : 0.5} />
            {major && <text x={tx} y={ty + 3} textAnchor="middle" className="mano-num">{t}</text>}
          </g>
        );
      })}

      {/* Aiguille : tourne autour du centre, avec un léger rebond */}
      <g className="mano-needle" style={{ transform: `rotate(${angle(value)}deg)` }}>
        <path d={`M ${CX - 3.5} ${CY + 12} L ${CX} ${CY - 72} L ${CX + 3.5} ${CY + 12} Z`} fill={color} />
      </g>
      <circle cx={CX} cy={CY} r="9" fill="url(#mano-bezel)" stroke="#000" />
      <circle cx={CX} cy={CY} r="3" fill="#1A140E" />

      {/* Valeur numérique dans la partie basse du cadran */}
      <text x={CX} y="146" textAnchor="middle" className="mano-value" fill={color}>{Math.round(value)}</text>
      <text x={CX} y="162" textAnchor="middle" className="mano-unit">SO₂ · PPM</text>
    </svg>
  );
}
