/* Boutique : catalogue, « bourse du cuivre », votes, panier, remises,
   paiement simulé, commandes et facture. */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import useInterval from '../hooks/useInterval';
import { useAuth } from './AuthContext';
import { useLogs } from './LogContext';
import { useUI } from './UIContext';
import { productService, promoService, orderService, barterService } from '../services/shopService';
import { PRODUCTS } from '../data/products';
import { USE_MOCK_SHOP as USE_MOCK } from '../config'; // interrupteur de la boutique
import { fr, round2 } from '../utils/format';

const ShopContext = createContext(null);

/* Ajoute les champs d'affichage à un produit venant de l'API */
const withUi = p => ({ ...p, price: p.price ?? p.base, prev: p.price ?? p.base, liked: false, open: false });

/* Bourse du cuivre : la demande fait monter le cours de `pct` (0.04 = +4 %) */
const bump = (p, pct) => ({ ...p, prev: p.price, price: round2(p.price * (1 + pct)) });

export function ShopProvider({ children }) {
  const { userName, email, level } = useAuth();
  const { addLog } = useLogs();
  const { withLoader, toast } = useUI();

  const [products, setProducts] = useState(() => PRODUCTS.map(withUi));
  const [cart, setCart] = useState({}); // { idProduit: quantité }
  const [promo, setPromo] = useState(null); // remise appliquée
  const [orders, setOrders] = useState([]);
  const [payStep, setPayStep] = useState('cart'); // 'cart' | 'pay' | 'invoice'
  const [invoice, setInvoice] = useState(null);

  /* Mode API : (re)charge le catalogue en gardant l'état d'affichage local
     (fiche « Inspecter » ouverte). Les cours, likes et stocks viennent de la base. */
  const refreshProducts = useCallback(() => {
    if (USE_MOCK) return;
    productService.list()
      .then(list => setProducts(old => list.map(p => ({ ...p, open: old.find(o => o.id === p.id)?.open ?? false }))))
      .catch(() => {});
  }, []);

  const refreshOrders = useCallback(() => {
    orderService.list().then(setOrders).catch(() => {}); // 403 pour un simple utilisateur : liste vide
  }, []);

  // Chargement au démarrage ET à chaque changement de compte : les commandes
  // (éditeurs/admins) et les « likes » dépendent de la personne connectée.
  useEffect(() => {
    refreshOrders();
    refreshProducts();
  }, [refreshOrders, refreshProducts, email, level]);

  // Mode API : vitrine « temps réel » → nouvelle lecture toutes les 4 s (cours, votes, stocks)
  useInterval(refreshProducts, USE_MOCK ? null : 4000);

  /* Mode simulé : l'offre fait redescendre les cours vers leur base,
     2 produits au hasard toutes les 4 s (en mode API, c'est le serveur qui le fait). */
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
  }, USE_MOCK ? 4000 : null);

  const product = useCallback(id => products.find(p => p.id === id), [products]);
  const update = (id, fn) => setProducts(list => list.map(p => (p.id === id ? fn(p) : p)));

  /* ---------- Vitrine ---------- */
  const toggleLike = id => {
    const p = product(id);
    const liked = !p.liked;
    update(id, x => ({ ...x, liked, likes: x.likes + (liked ? 1 : -1) })); // affichage immédiat
    if (liked) addLog(userName, `a voté pour « ${p.name} ».`);
    productService.like(id, liked)
      .then(res => { if (res?.likes !== undefined) update(id, x => ({ ...x, likes: res.likes, liked: res.liked })); }) // valeur de la base
      .catch(e => { update(id, x => ({ ...x, liked: !liked, likes: x.likes + (liked ? -1 : 1) })); toast(e.status, e.detail); });
  };

  const inspect = id => {
    const p = product(id);
    const pct = 0.01 + Math.random() * 0.03; // la consultation fait monter le cours
    if (!USE_MOCK) {
      update(id, x => ({ ...x, open: !x.open }));
      if (!p.open) productService.view(id).then(fresh => update(id, x => ({ ...fresh, open: x.open }))).catch(() => {}); // cours monté par le serveur
      return;
    }
    update(id, x => (x.open ? { ...x, open: false } : { ...bump(x, pct), open: true }));
  };

  const addToCart = id => {
    setCart(c => ({ ...c, [id]: (c[id] || 0) + 1 }));
    if (USE_MOCK) update(id, p => bump(p, 0.04)); // l'achat fait monter le cours (en mode API : au paiement, côté serveur)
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

  /** Paiement simulé (jeton) ou proposition de troc → commande, baisse du stock, facture.
      payment = { method: 'card', card } | { method: 'barter', barter: { item, qty, value } } */
  const checkout = (payment = { method: 'card' }) =>
    withLoader(async () => {
      try {
        const lines = Object.entries(cart).map(([id, qty]) => {
          const p = product(id);
          return { id, name: p.name, price: p.price, qty };
        });
        let num = `FAC-2026-${String(40 + orders.length).padStart(4, '0')}`;
        const date = new Date().toLocaleDateString('fr-FR');
        const items = lines.reduce((a, l) => a + l.qty, 0);
        const barter = payment.method === 'barter';
        const saved = await orderService.create({ items: lines, discountCode: promo?.code ?? null, payment });

        if (saved) {
          // Mode API : la facture reprend EXACTEMENT ce que le serveur a facturé
          num = saved.num;
          setInvoice({ num, date: saved.date, client: saved.client, lines: saved.lines, sub: saved.sub, disc: saved.disc, total: saved.total, promo: saved.promoCode ?? '(aucune)' });
          refreshProducts();
          refreshOrders();
        } else {
          setProducts(list => list.map(p => {
            const line = lines.find(l => l.id === p.id);
            return line ? { ...p, stock: Math.max(0, p.stock - line.qty) } : p;
          }));
          setInvoice({ num, date, client: userName, lines, ...totals, promo: promo ? promo.label : '(aucune)', pending: barter });
          setOrders(list => [...list, {
            num, date, client: userName, items, total: totals.total,
            state: barter ? 'pending' : 'paid', status: barter ? 'En attente' : 'Payée', payment: barter ? 'Troc' : 'Jeton', mine: true
          }]);
          if (barter) {
            barterService.mockPropose({
              id: Date.now(), item: payment.barter.item, qty: Number(payment.barter.qty), value: Number(payment.barter.value),
              state: 'proposed', status: 'À trancher', date, client: userName, orderNum: num, orderTotal: totals.total
            });
          }
        }
        setCart({});
        setPromo(null);
        setPayStep('invoice');
        const amount = `${fr(saved ? saved.total : totals.total)} Cu`;
        addLog(userName, barter ? `a proposé un troc pour la commande ${num} (${amount}).` : `a réglé la commande ${num} (${amount}).`, 'ok');
      } catch (e) {
        toast(e.status, e.detail); // ex. 409 stock insuffisant, 404 code expiré
      }
    }, 900);

  /* ---------- Dashboard ---------- */
  const restock = id => {
    update(id, p => ({ ...p, stock: p.stock + 10 }));
    addLog(userName, `a réapprovisionné « ${product(id).name} » (+10).`, 'ok');
    productService.update(id, { stock: product(id).stock + 10 }).catch(e => toast(e.status, e.detail));
  };

  const resetPrice = id => {
    update(id, p => ({ ...p, prev: p.price, price: p.base }));
    productService.update(id, { price: product(id).base }).catch(e => toast(e.status, e.detail));
  };

  /** Fiche produit : création, modification, retrait. Renvoie true si l'opération a abouti. */
  const saveProduct = async (id, form) => {
    try {
      if (USE_MOCK) {
        const data = { name: form.name.trim(), cat: form.cat.trim(), desc: form.desc?.trim() ?? '', base: Number(form.base), stock: Number(form.stock) };
        if (id) update(id, p => ({ ...p, ...data }));
        else setProducts(list => [...list, withUi({ ...data, id: `p${Date.now()}`, likes: 0 })]);
      } else if (id) {
        await productService.edit(id, form);
      } else {
        await productService.create(form);
      }
      addLog(userName, id ? `a mis à jour la fiche « ${form.name.trim()} ».` : `a mis en vitrine « ${form.name.trim()} ».`, 'ok');
      refreshProducts();
      return true;
    } catch (e) {
      toast(e.status, e.detail);
      return false;
    }
  };

  const deleteProduct = async id => {
    const p = product(id);
    try {
      await productService.remove(id);
      setProducts(list => list.filter(x => x.id !== id));
      setCart(c => { const next = { ...c }; delete next[id]; return next; });
      addLog(userName, `a retiré « ${p.name} » de la vitrine.`);
    } catch (e) {
      toast(e.status, e.detail);
    }
  };

  /** Dashboard : livrer ou annuler une commande (l'annulation remet le stock en réserve) */
  const setOrderStatus = async (order, status) => {
    try {
      await orderService.setStatus(order.num, status);
      if (USE_MOCK) {
        const label = { delivered: 'Livrée', cancelled: 'Annulée' }[status];
        setOrders(list => list.map(o => (o.num === order.num ? { ...o, state: status, status: label } : o)));
      } else {
        refreshOrders();
        refreshProducts();
      }
      addLog(userName, `${status === 'delivered' ? 'a livré' : 'a annulé'} la commande ${order.num}.`);
      return true;
    } catch (e) {
      toast(e.status, e.detail);
      return false;
    }
  };

  /** Dashboard : accepter (commande payée) ou refuser (commande annulée) un troc */
  const decideBarter = async (barter, accept) => {
    try {
      await barterService.decide(barter.id, accept);
      if (USE_MOCK) {
        setOrders(list => list.map(o => (o.num === barter.orderNum
          ? { ...o, state: accept ? 'paid' : 'cancelled', status: accept ? 'Payée' : 'Annulée' }
          : o)));
      } else {
        refreshOrders();
        refreshProducts();
      }
      addLog(userName, `${accept ? 'a accepté' : 'a refusé'} le troc de la commande ${barter.orderNum}.`, accept ? 'ok' : 'info');
      return true;
    } catch (e) {
      toast(e.status, e.detail);
      return false;
    }
  };

  const value = {
    products, product, toggleLike, inspect, addToCart,
    cart, cartCount, changeQty, removeFromCart, promo, applyPromo, totals,
    payStep, setPayStep, invoice, checkout,
    orders, refreshOrders, restock, resetPrice, saveProduct, deleteProduct, setOrderStatus, decideBarter
  };
  return <ShopContext.Provider value={value}>{children}</ShopContext.Provider>;
}

// oxlint-disable-next-line react/only-export-components -- le hook est volontairement exporté avec son Provider
export const useShop = () => useContext(ShopContext);
