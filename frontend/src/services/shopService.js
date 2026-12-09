/* Produits, remises et commandes.
   Mode réel : les réponses de l'API sont traduites par mappers.js
   (noms de colonnes de database/mysql/schema.sql → objets du front).
   ★ = endpoint cité dans la maquette ; les autres sont à créer côté back. */
import api from './api';
import { USE_MOCK_SHOP as USE_MOCK } from '../config'; // interrupteur de la boutique
import { fake, fail } from './mock';
import { PRODUCTS, PROMOS } from '../data/products';
import { DEMO_ORDERS } from '../data/demo';
import { toOrder, toProduct, toPromo } from './mappers';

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
  create({ items, discountCode }) {
    if (USE_MOCK) return fake(null, 0);
    return api
      .post('/api/orders', {
        items: items.map(i => ({ product_id: Number(i.id), quantity: i.qty })),
        discount_code: discountCode,
        payment_method: 'card_simulated'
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
