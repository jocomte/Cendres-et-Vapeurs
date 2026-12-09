/* Pastille SO₂ du header : valeur en direct, cliquable vers le moniteur */
import { Link } from 'react-router-dom';
import { useAir } from '../../context/AirContext';
import { sulfurColor } from '../../utils/format';

export default function SulfurPill() {
  const { sulfur, alert } = useAir();
  const value = Math.round(sulfur);

  return (
    <Link className="so2" to="/moniteur" aria-label={`SO₂ ${value} ppm — taux de soufre, voir le moniteur`}>
      <span className="dot" style={{ background: sulfurColor(sulfur, alert), color: sulfurColor(sulfur, alert) }} />
      SO₂ <span className="so2-val">{value}</span>
    </Link>
  );
}
