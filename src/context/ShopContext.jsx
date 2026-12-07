/* Boutique : catalogue, « bourse du cuivre », votes, panier, remises,
   paiement simulé, commandes et facture. */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import useInterval from '../hooks/useInterval';
import { useAuth } from './AuthContext';
import { useLogs } from './LogContext';
import { useUI } from './UIContext';
import { productService, promoService, orderService } from '../services/shopService';
import { PRODUCTS } from '../data/products';
import { USE_MOCK } from '../config';
import { fr, round2 } from '../utils/format';

const ShopContext = createContext(null);

/* Ajoute les champs d'affichage à un produit venant de l'API */
const withUi = p => ({ ...p, price: p.price ?? p.base, prev: p.price ?? p.base, liked: false, open: false });

/* Délai entre deux relectures du catalogue : les votes des autres citoyens reclassent la vitrine */
const REFRESH_MS = 5000;

/* Bourse du cuivre : la demande fait monter le cours de `pct` (0.04 = +4 %) */
const bump = (p, pct) => ({ ...p, prev: p.price, price: round2(p.price * (1 + pct)) });

export function ShopProvider({ children }) {
  const { userName, role } = useAuth();
  const { addLog } = useLogs();
  const { withLoader, toast } = useUI();

  const [products, setProducts] = useState(() => (USE_MOCK ? PRODUCTS.map(withUi) : []));
  const [cart, setCart] = useState({}); // { idProduit: quantité }
  const [promo, setPromo] = useState(null); // remise appliquée
  const [orders, setOrders] = useState([]);
  const [payStep, setPayStep] = useState('cart'); // 'cart' | 'pay' | 'invoice'
  const [invoice, setInvoice] = useState(null);

  // Chargement initial depuis l'API (ou les données de démo)
  useEffect(() => {
    orderService.list().then(setOrders).catch(() => {});
  }, []);

  /* Catalogue en direct. `syncId` change à chaque vote ou changement de compte :
     une réponse demandée avant est périmée, on l'ignore. */
  const syncId = useRef(0);
  const voting = useRef(new Set()); // produits dont le vote est en cours d'envoi

  const refreshProducts = useCallback(async () => {
    const id = syncId.current;
    const fresh = await productService.list();
    if (id !== syncId.current) return;
    // Likes et stock viennent de la base ; le cours affiché et le volet ouvert restent ceux de l'écran
    setProducts(list => fresh.map(p => {
      const old = list.find(x => x.id === p.id);
      return old ? { ...p, price: old.price, prev: old.prev, open: old.open } : p;
    }));
    // Un produit retiré de la vente quitte aussi le panier
    setCart(c => Object.fromEntries(Object.entries(c).filter(([pid]) => fresh.some(p => p.id === pid))));
  }, []);

  // Au démarrage et à chaque connexion/déconnexion (« mon vote » dépend du compte)
  useEffect(() => {
    if (USE_MOCK) return;
    syncId.current += 1;
    refreshProducts().catch(e => toast(e.status, e.detail));
  }, [role, refreshProducts, toast]);

  useInterval(() => {
    if (voting.current.size === 0) refreshProducts().catch(() => {}); // nouvel essai au prochain passage
  }, USE_MOCK ? null : REFRESH_MS);

  /* L'offre fait redescendre les cours vers leur base : 2 produits au hasard toutes les 4 s.
     (Avec la vraie API, ces variations devraient venir du serveur.) */
  useInterval(() => {
    const picks = [0, 1].map(() => ({ index: Math.floor(Math.random() * PRODUCTS.length), noise: Math.random() - 0.55 }));
    setProducts(list => {
      const next = [...list];
      picks.forEach(({ index, noise }) => {
        const p = next[index];
        if (!p) return;
        const np = Math.max(p.base * 0.6, p.price + (p.base - p.price) * 0.06 + noise * 0.03 * p.base);
        next[index] = { ...p, prev: p.price, price: round2(np) };
      });
      return next;
    });
  }, 4000);

  const product = useCallback(id => products.find(p => p.id === id), [products]);
  const update = (id, fn) => setProducts(list => list.map(p => (p.id === id ? fn(p) : p)));

  /* ---------- Vitrine ---------- */
  const toggleLike = async id => {
    if (voting.current.has(id)) return; // double clic
    const p = product(id);
    const liked = !p.liked;
    voting.current.add(id);
    syncId.current += 1;
    update(id, x => ({ ...x, liked, likes: x.likes + (liked ? 1 : -1) })); // reclassement immédiat
    try {
      const saved = await productService.like(id, liked);
      if (saved) update(id, x => ({ ...x, liked: saved.liked, likes: saved.likes })); // total réel de la base
      if (liked) addLog(userName, `a voté pour « ${p.name} ».`);
    } catch (e) {
      update(id, x => ({ ...x, liked: p.liked, likes: p.likes })); // vote refusé : on annule
      toast(e.status, e.detail);
    } finally {
      voting.current.delete(id);
    }
  };

  const inspect = id => {
    const p = product(id);
    const pct = 0.01 + Math.random() * 0.03; // la consultation fait monter le cours
    update(id, x => (x.open ? { ...x, open: false } : { ...bump(x, pct), open: true }));
    if (!p.open) productService.view(id).catch(() => {});
  };

  const addToCart = id => {
    setCart(c => ({ ...c, [id]: (c[id] || 0) + 1 }));
    update(id, p => bump(p, 0.04)); // l'achat fait monter le cours
    addLog(userName, `a mis « ${product(id).name} » en caisse.`);
  };

  /* ---------- Panier ---------- */
  const changeQty = (id, delta) =>
    setCart(c => {
      const n = (c[id] || 0) + delta;
      const next = { ...c };
      if (n <= 0) delete next[id];
      else next[id] = n;
      return next;
    });

  const removeFromCart = id => changeQty(id, -Infinity);

  /** Valide un code de remise. Renvoie un message d'erreur ou '' */
  const applyPromo = async code => {
    try {
      setPromo(await promoService.validate(code.trim().toUpperCase()));
      return '';
    } catch (e) {
      setPromo(null);
      return `${e.status} — ${e.detail}`;
    }
  };

  const cartCount = Object.values(cart).reduce((a, b) => a + b, 0);

  const totals = useMemo(() => {
    const sub = Object.entries(cart).reduce((a, [id, q]) => a + (products.find(p => p.id === id)?.price ?? 0) * q, 0);
    const disc = !promo ? 0 : promo.type === 'pct' ? (sub * promo.v) / 100 : Math.min(promo.v, sub);
    return { sub, disc, total: sub - disc };
  }, [cart, products, promo]);

  /** Paiement simulé → commande, baisse du stock, facture */
  const checkout = card =>
    withLoader(async () => {
      const lines = Object.entries(cart).map(([id, qty]) => {
        const p = product(id);
        return { id, name: p.name, price: p.price, qty };
      });
      let num = `FAC-2026-${String(40 + orders.length).padStart(4, '0')}`;
      const date = new Date().toLocaleDateString('fr-FR');
      const items = lines.reduce((a, l) => a + l.qty, 0);
      const saved = await orderService.create({ items: lines, discountCode: promo?.code ?? null, card });
      if (saved?.num) num = saved.num; // numéro généré par la base (trigger orders_before_insert)

      setProducts(list => list.map(p => {
        const line = lines.find(l => l.id === p.id);
        const savedLine = saved?.lines?.find(item => String(item.id) === String(p.id) || String(item.product_id) === String(p.id));
        return line ? { ...p, stock: savedLine?.stock ?? Math.max(0, p.stock - line.qty) } : p;
      }));
      setInvoice({ id: saved?.id, num, date: saved?.date || date, client: saved?.client || userName,
        lines: saved?.lines?.length ? saved.lines : lines,
        sub: saved?.sub ?? totals.sub, disc: saved?.disc ?? totals.disc,
        total: saved?.total ?? totals.total, promo: saved?.promo || (promo ? promo.label : '(aucune)') });
      setOrders(list => [...list, { id: saved?.id, num, date, client: userName, items, total: saved?.total ?? totals.total, status: 'Payée' }]);
      setCart({});
      setPromo(null);
      setPayStep('invoice');
      addLog(userName, `a réglé la commande ${num} (${fr(saved?.total ?? totals.total)} Cu).`, 'ok');
    }, 900);

  /* ---------- Dashboard ---------- */
  const restock = id => {
    update(id, p => ({ ...p, stock: p.stock + 10 }));
    addLog(userName, `a réapprovisionné « ${product(id).name} » (+10).`, 'ok');
    productService.update(id, { stock: product(id).stock + 10 }).catch(() => {});
  };

  const resetPrice = id => {
    update(id, p => ({ ...p, prev: p.price, price: p.base }));
    productService.update(id, { price: product(id).base }).catch(() => {});
  };

  const value = {
    products, product, toggleLike, inspect, addToCart,
    cart, cartCount, changeQty, removeFromCart, promo, applyPromo, totals,
    payStep, setPayStep, invoice, checkout,
    orders, restock, resetPrice
  };
  return <ShopContext.Provider value={value}>{children}</ShopContext.Provider>;
}

// oxlint-disable-next-line react/only-export-components -- le hook est volontairement exporté avec son Provider
export const useShop = () => useContext(ShopContext);
