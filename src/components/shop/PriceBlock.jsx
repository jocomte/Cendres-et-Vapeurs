/* Cours d'un produit + flèche de laiton (hausse / baisse / stable) */
import { ArrowDown, ArrowUp } from '../icons';
import { fr } from '../../utils/format';

export default function PriceBlock({ price, prev }) {
  const diff = price - prev;
  const pct = prev ? ((diff / prev) * 100).toFixed(1).replace('.', ',') : '0,0';

  const dir = diff > 0.004 ? 'up' : diff < -0.004 ? 'down' : 'flat';
  let trend = <span className="muted small">= stable</span>;
  if (dir === 'up') trend = <span className="trend up"><ArrowUp />+{pct} %</span>;
  else if (dir === 'down') trend = <span className="trend down"><ArrowDown />{pct} %</span>;

  return (
    <>
      {/* key = prix : le span est recréé à chaque variation → l'éclair de couleur se rejoue */}
      <span key={price} className={`v flash-${dir}`}>{fr(price)}</span>
      <span className="muted small">Cu</span>
      {trend}
    </>
  );
}
