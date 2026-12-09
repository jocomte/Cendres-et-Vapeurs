/* Traduction « colonnes MySQL » → « objets du front ».
   Les noms viennent de database/mysql/schema.sql. Si l'API renvoie d'autres
   noms, c'est ICI seulement qu'il faut adapter (les pages ne changent pas). */

const num = v => (v === null || v === undefined ? 0 : Number(v)); // DECIMAL arrive souvent en texte

/** products (+ nombre de likes et like de l'utilisateur connecté) */
export const toProduct = row => ({
  id: String(row.id),
  name: row.name,
  cat: row.category,
  desc: row.description ?? '',
  base: num(row.base_price),
  price: num(row.price ?? row.base_price),
  prev: num(row.previous_price ?? row.price ?? row.base_price),
  stock: num(row.stock),
  likes: num(row.likes ?? row.likes_count),
  liked: Boolean(row.liked ?? row.liked_by_me),
  open: false
});

/** discounts : 'percent' | 'fixed' → 'pct' | 'abs' */
export const toPromo = row => {
  const pct = row.discount_type === 'percent';
  const value = num(row.value);
  return { code: row.code, type: pct ? 'pct' : 'abs', v: value, label: `${row.code} (−${value}${pct ? ' %' : ' Cu'})` };
};

const STATUS_LABEL = { cart: 'Panier', pending: 'En attente', paid: 'Payée', delivered: 'Livrée', cancelled: 'Annulée' };

/** orders (+ nom du client et nombre d'articles) */
export const toOrder = row => ({
  id: row.id,
  num: row.number,
  date: row.created_at ? new Date(row.created_at).toLocaleDateString('fr-FR') : '',
  client: row.client ?? row.display_name ?? '',
  items: num(row.items ?? row.items_count),
  total: num(row.total),
  state: row.status, // code brut : pending | paid | delivered | cancelled
  status: STATUS_LABEL[row.status] ?? row.status,
  payment: row.payment_method === 'barter' ? 'Troc' : 'Jeton',
  barter: row.barter ? toBarter(row.barter) : null
});

const BARTER_LABEL = { proposed: 'À trancher', accepted: 'Accepté', refused: 'Refusé' };

/** barter_transactions (+ commande et client pour le dashboard) */
export function toBarter(row) {
  return {
    id: row.id,
    item: row.offered_item,
    qty: num(row.offered_quantity),
    value: num(row.estimated_value),
    state: row.status,
    status: BARTER_LABEL[row.status] ?? row.status,
    date: row.created_at ? new Date(row.created_at).toLocaleDateString('fr-FR') : '',
    client: row.client ?? '',
    orderNum: row.order_number ?? null,
    orderTotal: row.order_total == null ? null : num(row.order_total)
  };
}

const PROMO_STATE = { active: 'Actif', inactive: 'Désactivé', upcoming: 'À venir', expired: 'Expiré', exhausted: 'Épuisé' };
const day = v => (v ? String(v).slice(0, 10) : ''); // '2026-12-09T00:00:00' → '2026-12-09'

/** discounts, vue de gestion (dashboard) */
export const toPromoAdmin = row => ({
  id: row.id,
  code: row.code,
  type: row.discount_type === 'percent' ? 'pct' : 'abs',
  v: num(row.value),
  active: Boolean(row.is_active),
  from: day(row.valid_from),
  until: day(row.valid_until),
  maxUses: row.max_uses ?? null,
  used: num(row.used_count),
  state: row.state,
  stateLabel: PROMO_STATE[row.state] ?? row.state
});

/** shadow_telegraph_messages (+ auteur et rôle) */
export const toMessage = (row, myName) => {
  const who = row.who ?? row.display_name ?? 'Inconnu';
  const time = row.created_at ? new Date(row.created_at) : new Date();
  return {
    id: `c${row.id ?? Math.random().toString(36).slice(2)}`,
    who,
    role: row.role_label ?? row.role ?? '',
    t: time.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' }),
    text: row.content ?? row.text ?? '',
    me: who === myName
  };
};

/** users (+ code du rôle) → ligne de l'onglet Utilisateurs du dashboard */
export const toUser = row => ({
  id: String(row.id),
  name: row.display_name,
  mail: row.email,
  role: row.role,
  fa: Boolean(row.two_factor_enabled),
  last: row.last_login_at
    ? new Date(row.last_login_at).toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' })
    : 'jamais'
});

/** colony_events → éphéméride du planning */
export const toEvent = row => ({
  id: String(row.id),
  type: row.event_type ?? row.type,
  title: row.title,
  date: row.event_date ?? row.date,
  time: (row.event_time ?? row.time ?? '').slice(0, 5)
});

/** shift_notes (+ auteur) → note de quart ; `mine` = je peux la modifier ou la supprimer */
export const toNote = row => ({
  id: String(row.id),
  date: row.note_date ?? row.date,
  shift: row.shift,
  author: row.author,
  content: row.content,
  mine: Boolean(row.mine)
});

/** survivor_journal_logs → entrée du journal */
export const toLog = row => ({
  id: `l${row.id}`,
  t: new Date(row.created_at).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' }),
  who: row.actor_label,
  text: row.message,
  kind: row.kind
});
