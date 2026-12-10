/* Produits, remises et commandes.
   Mode réel : les réponses de l'API sont traduites par mappers.js
   (noms de colonnes de database/mysql/schema.sql → objets du front).
   ★ = endpoint cité dans la maquette ; les autres sont à créer côté back. */
import api from './api';
import { USE_MOCK_SHOP as USE_MOCK } from '../config'; // interrupteur de la boutique
import { fake, fail } from './mock';
import { PRODUCTS, PROMOS } from '../data/products';
import { DEMO_ORDERS } from '../data/demo';
import { toBarter, toOrder, toProduct, toPromo, toPromoAdmin } from './mappers';

/* Mode simulé : petites « tables » en mémoire pour le dashboard (remises et trocs) */
let mockPromos = Object.values(PROMOS).map((p, i) => ({
  id: i + 1, code: p.code, type: p.type, v: p.v, active: true, from: '', until: '',
  maxUses: null, used: 0, state: 'active', stateLabel: 'Actif'
}));
let mockBarters = [];

/** Corps envoyé à l'API pour un code de remise (dates du formulaire → début / fin de journée) */
const promoBody = f => ({
  discount_type: f.type === 'pct' ? 'percent' : 'fixed',
  value: Number(f.v),
  valid_from: f.from ? `${f.from}T00:00:00` : null,
  valid_until: f.until ? `${f.until}T23:59:59` : null,
  max_uses: f.maxUses ? Number(f.maxUses) : null
});

/** Fiche produit du formulaire du dashboard → colonnes de l'API */
const productBody = f => ({
  name: f.name?.trim(), category: f.cat?.trim(), description: f.desc?.trim() ?? '',
  base_price: Number(f.base), stock: Number(f.stock)
});

export const productService = {
  list() {
    if (USE_MOCK) return fake(PRODUCTS, 0);
    return api.get('/api/products').then(rows => rows.map(toProduct)); // triés par likes côté front
  },
  /** ★ GET /api/products/:id — la consultation fait varier le cours côté serveur */
  view(id) {
    if (USE_MOCK) return fake(null, 0);
    return api.get(`/api/products/${id}`).then(toProduct);
  },
  /** Réponse : { likes, liked } recalculés par la base */
  like(id, liked) {
    if (USE_MOCK) return fake({ ok: true }, 0);
    return liked ? api.post(`/api/products/${id}/like`) : api.delete(`/api/products/${id}/like`);
  },
  /** Mise à jour éditeur/admin (stock, retour au cours de base) */
  update(id, patch) {
    if (USE_MOCK) return fake({ ok: true }, 0);
    return api.patch(`/api/products/${id}`, patch);
  },
  /** Fiche complète (nom, catégorie, cours de base, stock, description) */
  edit(id, form) {
    if (USE_MOCK) return fake(null, 0);
    return api.patch(`/api/products/${id}`, productBody(form)).then(toProduct);
  },
  create(form) {
    if (USE_MOCK) return fake(null, 0);
    return api.post('/api/products', productBody(form)).then(toProduct);
  },
  /** Retrait de la vitrine (les factures passées gardent leurs lignes) */
  remove(id) {
    if (USE_MOCK) return fake(null, 0);
    return api.delete(`/api/products/${id}`);
  }
};

export const promoService = {
  validate(code) {
    if (USE_MOCK) {
      const promo = PROMOS[code];
      return promo ? fake(promo, 0) : fail(404, 'code de remise inconnu.', 0);
    }
    return api.post('/api/promos/validate', { code }).then(toPromo); // le back vérifie dates, quotas, actif
  },
  /* ---- gestion des codes (dashboard, Éditeur+) ---- */
  list() {
    if (USE_MOCK) return fake(mockPromos, 0);
    return api.get('/api/promos').then(rows => rows.map(toPromoAdmin));
  },
  create(form) {
    if (USE_MOCK) {
      const code = form.code.trim().toUpperCase();
      if (mockPromos.some(p => p.code === code)) return fail(409, 'ce code existe déjà.', 0);
      const promo = { ...form, id: Date.now(), code, v: Number(form.v), active: true, used: 0, state: 'active', stateLabel: 'Actif' };
      mockPromos = [promo, ...mockPromos];
      return fake(promo, 0);
    }
    return api.post('/api/promos', { code: form.code.trim(), ...promoBody(form) }).then(toPromoAdmin);
  },
  /** form = fiche complète, ou { active } pour activer / désactiver */
  update(id, form) {
    if (USE_MOCK) {
      mockPromos = mockPromos.map(p => (p.id === id
        ? { ...p, ...form, ...('active' in form ? { state: form.active ? 'active' : 'inactive', stateLabel: form.active ? 'Actif' : 'Désactivé' } : {}) }
        : p));
      return fake(mockPromos.find(p => p.id === id), 0);
    }
    const body = 'active' in form && Object.keys(form).length === 1 ? { is_active: form.active } : promoBody(form);
    return api.patch(`/api/promos/${id}`, body).then(toPromoAdmin);
  },
  remove(id) {
    if (USE_MOCK) {
      mockPromos = mockPromos.filter(p => p.id !== id);
      return fake(null, 0);
    }
    return api.delete(`/api/promos/${id}`);
  }
};

export const barterService = {
  /** state : 'proposed' pour les trocs à trancher, rien pour tout l'historique */
  list(state) {
    if (USE_MOCK) return fake(state ? mockBarters.filter(b => b.state === state) : mockBarters, 0);
    return api.get('/api/barters', { params: state ? { status: state } : {} }).then(rows => rows.map(toBarter));
  },
  decide(id, accept) {
    if (USE_MOCK) {
      mockBarters = mockBarters.map(b => (b.id === id
        ? { ...b, state: accept ? 'accepted' : 'refused', status: accept ? 'Accepté' : 'Refusé' }
        : b));
      return fake(mockBarters.find(b => b.id === id), 0);
    }
    return api.post(`/api/barters/${id}/${accept ? 'accept' : 'refuse'}`).then(toBarter);
  },
  /** Mode simulé uniquement : enregistre une proposition faite au paiement */
  mockPropose: barter => { mockBarters = [barter, ...mockBarters]; }
};

export const orderService = {
  /** scope 'mine' : uniquement mes commandes (même pour un éditeur/admin) */
  list(scope) {
    if (USE_MOCK) return fake(DEMO_ORDERS, 0);
    return api.get('/api/orders', { params: scope ? { scope } : {} }).then(rows => rows.map(toOrder));
  },
  /** Dashboard : 'delivered' | 'cancelled' (l'annulation remet le stock côté serveur) */
  setStatus(num, status) {
    if (USE_MOCK) return fake(null, 0);
    return api.patch(`/api/orders/${encodeURIComponent(num)}/status`, { status }).then(toOrder);
  },
  /** Paiement simulé + création de la commande.
      On n'envoie QUE les produits, quantités et le code : le back recalcule
      les prix et la remise (le navigateur ne décide jamais du montant). */
  /** payment = { method: 'card', card } ou { method: 'barter', barter: { item, qty, value } } */
  create({ items, discountCode, payment }) {
    if (USE_MOCK) return fake(null, 0);
    const barter = payment?.method === 'barter';
    return api
      .post('/api/orders', {
        items: items.map(i => ({ product_id: Number(i.id), quantity: i.qty })),
        discount_code: discountCode,
        payment_method: barter ? 'barter' : 'card_simulated',
        ...(barter
          ? { barter: { offered_item: payment.barter.item.trim(), offered_quantity: Number(payment.barter.qty), estimated_value: Number(payment.barter.value) } }
          : payment?.card ? { card: payment.card } : {})
      })
      .then(row => ({
        ...toOrder(row),
        sub: Number(row.subtotal),
        disc: Number(row.discount_amount),
        promoCode: row.discount_code,
        // lignes de la facture, avec les prix réellement facturés par le serveur
        lines: (row.lines ?? []).map(l => ({ id: String(l.product_id), name: l.name, price: Number(l.unit_price), qty: l.quantity }))
      }));
  },
  /** ★ URL de la facture générée par le back (GET /api/orders/:num/invoice) */
  invoicePath: num => `/api/orders/${num}/invoice`,
  /** Facture du serveur, version intégrée à la page Panier (HTML, avec le tampon PAYÉ) */
  invoiceHtml: num => api.get(`/api/orders/${encodeURIComponent(num)}/invoice`, { params: { embed: true }, responseType: 'text' }),
  /** Facture PDF du serveur (fichier à télécharger) */
  invoicePdf: num => api.get(`/api/orders/${encodeURIComponent(num)}/invoice.pdf`, { responseType: 'blob' }),
  /** Lien de la facture serveur (le jeton passe dans l'URL : un lien ne peut pas envoyer d'en-tête) */
  invoiceUrl: (num, token) => `/api/orders/${num}/invoice?token=${encodeURIComponent(token ?? '')}`
};
