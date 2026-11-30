/* Produits, remises et commandes.
   ★ = endpoint cité dans la maquette ; les autres sont des propositions à valider. */
import api from './api';
import { USE_MOCK } from '../config';
import { fake, fail } from './mock';
import { PRODUCTS, PROMOS } from '../data/products';
import { DEMO_ORDERS } from '../data/demo';

export const productService = {
  list() {
    if (USE_MOCK) return fake(PRODUCTS, 0);
    return api.get('/api/products');
  },
  /** ★ GET /api/products/:id — la consultation fait varier le cours côté serveur */
  view(id) {
    if (USE_MOCK) return fake(null, 0);
    return api.get(`/api/products/${id}`);
  },
  like(id, liked) {
    if (USE_MOCK) return fake({ ok: true }, 0);
    return liked ? api.post(`/api/products/${id}/like`) : api.delete(`/api/products/${id}/like`);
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
    return api.post('/api/promos/validate', { code });
  }
};

export const orderService = {
  list() {
    if (USE_MOCK) return fake(DEMO_ORDERS, 0);
    return api.get('/api/orders');
  },
  /** Paiement simulé + création de la commande */
  create(order) {
    if (USE_MOCK) return fake(order, 0);
    return api.post('/api/orders', order);
  },
  /** ★ URL de la facture générée par le back (GET /api/orders/:num/invoice) */
  invoicePath: num => `/api/orders/${num}/invoice`
};
