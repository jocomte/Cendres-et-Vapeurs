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
  num: row.number,
  date: row.created_at ? new Date(row.created_at).toLocaleDateString('fr-FR') : '',
  client: row.client ?? row.display_name ?? '',
  items: num(row.items ?? row.items_count),
  total: num(row.total),
  status: STATUS_LABEL[row.status] ?? row.status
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

/** colony_events → { jour: [codes] } (codes utilisés par data/planning.js) */
const EVENT_CODE = { ravitaillement: 'rav', maintenance: 'mnt', couvre_feu: 'cvf', conseil: 'cns', alerte: 'alr', filtres: 'fil' };
export const toEventsByDay = rows =>
  rows.reduce((acc, row) => {
    const day = Number(row.event_date.slice(8, 10));
    (acc[day] ??= []).push(EVENT_CODE[row.event_type] ?? 'cns');
    return acc;
  }, {});

/** shift_notes (+ auteur) → note du planning */
export const toNote = row => ({
  id: String(row.id),
  day: Number(row.note_date.slice(8, 10)),
  shift: row.shift,
  author: row.author,
  text: row.content
});

/** survivor_journal_logs → entrée du journal */
export const toLog = row => ({
  id: `l${row.id}`,
  t: new Date(row.created_at).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' }),
  who: row.actor_label,
  text: row.message,
  kind: row.kind
});
