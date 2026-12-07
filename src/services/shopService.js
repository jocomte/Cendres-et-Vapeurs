/* Produits, remises et commandes.
   Mode réel : les réponses de l'API sont traduites par mappers.js
   (noms de colonnes de database/mysql/schema.sql → objets du front).
   ★ = endpoint cité dans la maquette ; les autres sont à créer côté back. */
import api from './api';
import { USE_MOCK } from '../config';
import { fake, fail } from './mock';
import { PRODUCTS, PROMOS } from '../data/products';
import { DEMO_ORDERS } from '../data/demo';
import { toOrder, toProduct, toPromo } from './mappers';

export const productService = {
  list() {
    if (USE_MOCK) return fake(PRODUCTS, 0);
    return api.get('/api/products').then(rows => rows.map(toProduct)); // triés par likes
  },
  /** ★ GET /api/products/:id — la consultation fait varier le cours côté serveur */
  view(id) {
    if (USE_MOCK) return fake(null, 0);
    return api.get(`/api/products/${id}`).then(toProduct);
  },
  /** Ajoute ou retire mon vote → produit à jour (null en mode démo) */
  like(id, liked) {
    if (USE_MOCK) return fake(null, 0);
    const path = `/api/products/${id}/like`;
    return (liked ? api.post(path) : api.delete(path)).then(toProduct);
  },
  /** Mise à jour éditeur/admin (stock, retour au cours de base) */
  update(id, patch) {
    if (USE_MOCK) return fake({ ok: true }, 0);
    return api.patch(`/api/products/${id}`, patch);
  }
};

export const promoService = {
  validate(code) {
    if (USE_MOCK) {
      const promo = PROMOS[code];
      return promo ? fake(promo, 0) : fail(404, 'code de remise inconnu.', 0);
    }
    return api.post('/api/promos/validate', { code }).then(toPromo); // le back vérifie dates, quotas, actif
  }
};

export const orderService = {
  list() {
    if (USE_MOCK) return fake(DEMO_ORDERS, 0);
    return api.get('/api/orders').then(rows => rows.map(toOrder));
  },
  /** Paiement simulé + création de la commande.
      On n'envoie QUE les produits, quantités et le code : le back recalcule
      les prix et la remise (le navigateur ne décide jamais du montant). */
  create({ items, discountCode, card }) {
    if (USE_MOCK) return fake(null, 0);
    return api
      .post('/api/orders', {
        items: items.map(i => ({ product_id: Number(i.id), quantity: i.qty })),
        discount_code: discountCode,
        payment_method: 'card_simulated',
        card
      })
      .then(toOrder);
  },
  /** ★ URL de la facture générée par le back (GET /api/orders/:num/invoice) */
  invoicePath: num => `/api/orders/${encodeURIComponent(num)}/invoice`,
  invoiceHtml: num => api.get(`/api/orders/${encodeURIComponent(num)}/invoice`, { responseType: 'text' }),
  invoicePdf: num => api.get(`/api/orders/${encodeURIComponent(num)}/invoice.pdf`, { responseType: 'blob' })
};
