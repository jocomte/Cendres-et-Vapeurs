/* Outils pour simuler une API : une réponse arrive après un petit délai,
   comme un vrai appel réseau. */

/** Réponse réussie simulée (copie des données pour éviter les effets de bord) */
export const fake = (data, ms = 150) =>
  new Promise(resolve => setTimeout(() => resolve(structuredClone(data)), ms));

/** Erreur simulée au format de l'API : { status, detail } */
export const fail = (status, detail, ms = 150) =>
  new Promise((_, reject) => setTimeout(() => reject({ status, detail }), ms));
