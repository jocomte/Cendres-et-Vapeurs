/* Carte produit de la vitrine */
import { Heart } from 'lucide-react';
import PriceBlock from './PriceBlock';
import { fr } from '../../utils/format';

export default function ProductCard({ product: p, rank, canBuy, inCart, onLike, onInspect, onAdd }) {
  return (
    <article className="plate card">
      <div className="card-top">
        <span>#{rank} · {p.cat}</span>
        <span>stock {p.stock}</span>
      </div>
      <h2 className="card-title">{p.name}</h2>
      <p className="muted card-desc">{p.desc}</p>
      <div className="price"><PriceBlock price={p.price} prev={p.prev} /></div>

      <div className="card-actions">
        <button
          type="button"
          className="like"
          aria-pressed={p.liked}
          aria-label={`${p.liked ? 'Retirer mon vote pour' : 'Voter pour'} ${p.name}, ${p.likes} votes`}
          onClick={onLike}
        >
          <Heart size={16} fill="currentColor" strokeWidth={0} aria-hidden="true" />
          {p.likes}
        </button>
        <button type="button" className="btn ghost grow" aria-expanded={p.open} onClick={onInspect}>Inspecter</button>
        <button type="button" className="btn grow" disabled={!canBuy} aria-label={`Ajouter ${p.name} au panier`} onClick={onAdd}>
          Au panier{inCart ? ` (${inCart})` : ''}
        </button>
      </div>

      {p.open && (
        <div className="details">
          <span>Cours de base</span><span>{fr(p.base)} Cu</span>
          <span>Précédent</span><span>{fr(p.prev)} Cu</span>
          <span>Endpoint</span><span>GET /api/products/{p.id}</span>
        </div>
      )}
    </article>
  );
}
