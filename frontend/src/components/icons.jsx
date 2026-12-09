/* Icônes sur mesure de la maquette (aucune icône Lucide ne les reproduit fidèlement).
   Les icônes « classiques » (cœur, cadenas) viennent de lucide-react. */

/** Engrenage : variante "big" (laiton, 3 cercles) ou "small" (cuivre) */
export function Gear({ size, variant = 'big', className = 'gear', style }) {
  const big = variant === 'big';
  const color = big ? '#D4A75A' : '#B87333';
  return (
    <svg className={className} width={size} height={size} viewBox="0 0 40 40" style={style} aria-hidden="true">
      <circle cx="20" cy="20" r="14" fill="none" stroke={color} strokeWidth={big ? 6 : 7} strokeDasharray="4.4 3" />
      {big && <circle cx="20" cy="20" r="8" fill="none" stroke={color} strokeWidth="3" />}
      <circle cx="20" cy="20" r={big ? 3 : 4} fill={color} />
    </svg>
  );
}

/** Paire d'engrenages qui tournent en sens inverse (logo + loader) */
export function GearPair({ scale = 1 }) {
  return (
    <span className="gear-pair" style={{ width: 54 * scale, height: 44 * scale }} aria-hidden="true">
      <Gear size={40 * scale} className="gear" style={{ left: 0, top: 2 * scale }} />
      <Gear size={26 * scale} variant="small" className="gear2" style={{ left: 30 * scale, top: 0 }} />
    </span>
  );
}

/** Flèches de laiton de la bourse du cuivre */
export function ArrowUp() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" role="img" aria-label="hausse">
      <path d="M8 1 L15 9 H10.5 V15 H5.5 V9 H1 Z" fill="#F0A04B" stroke="#8a5530" />
    </svg>
  );
}

export function ArrowDown() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" role="img" aria-label="baisse">
      <path d="M8 15 L15 7 H10.5 V1 H5.5 V7 H1 Z" fill="#8FC1EE" stroke="#3d5f80" />
    </svg>
  );
}
