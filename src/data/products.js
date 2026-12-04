/* Catalogue de démo (simule GET /api/products) */
export const PRODUCTS = [
  { id: 'p1', name: 'Masque filtrant au charbon', cat: 'Survie', desc: 'Double cartouche, joint en cuir huilé. Tient 40 heures de brume soufrée.', base: 48, likes: 31, stock: 14 },
  { id: 'p2', name: 'Bidon d’eau purifiée 5 L', cat: 'Vivres', desc: 'Filtrée trois fois à la chaudière centrale, scellée à la cire.', base: 22, likes: 44, stock: 60 },
  { id: 'p3', name: 'Engrenage de laiton n°7', cat: 'Mécanique', desc: '48 dents usinées à la main. Compatible pompes de la Guilde.', base: 15, likes: 12, stock: 120 },
  { id: 'p4', name: 'Lampe à huile de schiste', cat: 'Éclairage', desc: 'Verre trempé, mèche réglable, 9 heures d’autonomie.', base: 34, likes: 27, stock: 22 },
  { id: 'p5', name: 'Bobine de fil de cuivre', cat: 'Mécanique', desc: '50 mètres gainés de toile. Monnaie d’échange courante.', base: 19, likes: 38, stock: 45 },
  { id: 'p6', name: 'Ration lyophilisée', cat: 'Vivres', desc: 'Lentilles et lichen fumé. Se conserve un hiver entier.', base: 9, likes: 19, stock: 200 },
  { id: 'p7', name: 'Valve de surpression', cat: 'Mécanique', desc: 'Tarée à 6 bars. Empêche votre chaudière de vous emporter.', base: 57, likes: 8, stock: 6 },
  { id: 'p8', name: 'Graines de lichen azuré', cat: 'Culture', desc: 'Pousse sans soleil. Sachet de 200 graines.', base: 6, likes: 23, stock: 80 }
];

/* Codes de remise de démo (simule POST /api/promos/validate) */
export const PROMOS = {
  VAPEUR10: { code: 'VAPEUR10', type: 'pct', v: 10, label: 'VAPEUR10 (−10 %)' },
  CUIVRE5: { code: 'CUIVRE5', type: 'abs', v: 5, label: 'CUIVRE5 (−5 Cu)' },
  CONSEIL20: { code: 'CONSEIL20', type: 'pct', v: 20, label: 'CONSEIL20 (−20 %)' }
};
