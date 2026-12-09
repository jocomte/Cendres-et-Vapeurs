/* Décor d'ambiance purement visuel (ignoré par les lecteurs d'écran) :
   - volutes de vapeur qui montent lentement du bas de l'écran ;
   - grands engrenages fantômes dans les coins.
   Tout est en CSS (layout.css) et s'arrête si « réduire les animations » est activé. */
import { Gear } from '../icons';

const PUFFS = [8, 22, 37, 55, 71, 88]; // position horizontale (%) de chaque volute

export default function Atmosphere() {
  return (
    <div className="atmosphere" aria-hidden="true">
      {PUFFS.map((left, i) => (
        <span key={left} className="steam" style={{ left: `${left}%`, animationDelay: `${i * -3.2}s` }} />
      ))}
      <Gear size={520} className="gear ghost-gear ghost-gear-a" />
      <Gear size={340} variant="small" className="gear2 ghost-gear ghost-gear-b" />
    </div>
  );
}
