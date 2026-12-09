/* Vitrine — produits triés par « pression populaire » (likes), cours en direct */
import { Link } from 'react-router-dom';
import ProductCard from '../components/shop/ProductCard';
import { useAuth } from '../context/AuthContext';
import { useShop } from '../context/ShopContext';
import { useUI } from '../context/UIContext';
import '../styles/pages/vitrine.css';

export default function Vitrine() {
  const { level, logout } = useAuth();
  const { products, cart, toggleLike, inspect, addToCart } = useShop();
  const { toast } = useUI();
  const canBuy = level >= 1;

  // Tri dynamique par nombre de votes (consigne « Pression populaire »)
  const sorted = [...products].sort((a, b) => b.likes - a.likes);

  const like = id => (canBuy ? toggleLike(id) : toast(401, 'Les invités ne votent pas. Connectez-vous.'));

  return (
    <section aria-labelledby="t-vit">
      <div className="head">
        <div>
          <p className="kicker">La bourse du cuivre · cours en direct</p>
          <h1 id="t-vit" className="vit-title">Vitrine — classée par pression populaire</h1>
        </div>
        <p className="muted m0 vit-help">
          Chaque consultation ou achat fait monter le cours ; l'offre le fait redescendre. Les flèches de laiton indiquent la dernière variation.
        </p>
      </div>

      {!canBuy && (
        <p className="muted notice">
          Mode invité : lecture seule. <Link to="/login" onClick={logout}>Connectez-vous</Link> pour voter et acheter.
        </p>
      )}

      <div className="grid-shop stagger">
        {sorted.map((p, i) => (
          <ProductCard
            key={p.id}
            product={p}
            rank={i + 1}
            canBuy={canBuy}
            inCart={cart[p.id]}
            onLike={() => like(p.id)}
            onInspect={() => inspect(p.id)}
            onAdd={() => addToCart(p.id)}
          />
        ))}
      </div>
    </section>
  );
}
