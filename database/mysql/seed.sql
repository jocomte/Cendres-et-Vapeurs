
USE cendres_et_vapeurs;
SET NAMES utf8mb4;

START TRANSACTION;

INSERT INTO roles (id, code, label, level) VALUES
    (1, 'invite', 'Invité',         0),
    (2, 'user',   'Utilisateur',    1),
    (3, 'editor', 'Éditeur',        2),
    (4, 'admin',  'Administrateur', 3);

INSERT INTO users (id, display_name, email, password_hash, role_id, two_factor_enabled) VALUES
    (1, 'Ada Ferraille',   'ada.ferraille@zone-franche.org', '$2a$10$ygWsrTbKFQ5E1gPi0Stt8OURSKYgL/jOkRvB6FvosiqD07WDDI8Bu', 4, TRUE),
    (2, 'Gaspard Soupape', 'g.soupape@zone-franche.org',     '$2a$10$nuB9r8PJX3rGR9FKzeNRluY/jZmFgUQPzEMN7VzEpiQ2tH/LwbKP6', 4, TRUE),
    (3, 'Lise Charbon',    'lise.c@zone-franche.org',        '$2a$10$o3l5YVTwXtGQ0vjvvUjZBu/pQtKuZz8NDnPf/ZVgZmVvmjfTKRS9S', 3, TRUE),
    (4, 'Oscar Rivet',     'oscar.rivet@zone-franche.org',   '$2a$10$qvMTE36fKGFokw1IT4pY5OU5gdGIs3EWKqIWZ8P1pLZigELdxbixu', 2, TRUE),
    (5, 'Nina Vapeur',     'nina.v@zone-franche.org',        '$2a$10$s3mcDxFdwungeS4WtjguE.2/cd8UV.MKV30Z/0TMieNjI8hs9nUnO', 2, FALSE);

INSERT INTO two_factor_sessions (user_id, code_hash, attempts, ip_address, created_at, expires_at, validated_at) VALUES
    (1, SHA2('482913', 256), 1, '127.0.0.1', NOW() - INTERVAL 2 HOUR, NOW() - INTERVAL 110 MINUTE, NOW() - INTERVAL 119 MINUTE),
    (4, SHA2('482913', 256), 0, '127.0.0.1', NOW(),                   NOW() + INTERVAL 10 MINUTE,  NULL);

INSERT INTO access_logs (user_id, ip_address, method, path, status_code, created_at) VALUES
    (1,    '127.0.0.1', 'POST', '/auth/login',      200, NOW() - INTERVAL 2 HOUR),
    (1,    '127.0.0.1', 'POST', '/auth/2fa/verify', 200, NOW() - INTERVAL 119 MINUTE),
    (1,    '127.0.0.1', 'GET',  '/products',        200, NOW() - INTERVAL 118 MINUTE),
    (NULL, '10.0.0.42', 'POST', '/auth/login',      401, NOW() - INTERVAL 30 MINUTE);

INSERT INTO products (id, name, category, description, base_price, price, previous_price, stock, created_by) VALUES
    (1, 'Masque filtrant au charbon', 'Survie',    'Double cartouche, joint en cuir huilé. Tient 40 heures de brume soufrée.', 48.00, 48.00, 48.00,  14, 1),
    (2, 'Bidon d’eau purifiée 5 L',   'Vivres',    'Filtrée trois fois à la chaudière centrale, scellée à la cire.',           22.00, 22.50, 22.00,  60, 1),
    (3, 'Engrenage de laiton n°7',    'Mécanique', '48 dents usinées à la main. Compatible pompes de la Guilde.',              15.00, 15.00, 15.00, 120, 1),
    (4, 'Lampe à huile de schiste',   'Éclairage', 'Verre trempé, mèche réglable, 9 heures d’autonomie.',                      34.00, 34.00, 34.00,  22, 1),
    (5, 'Bobine de fil de cuivre',    'Mécanique', '50 mètres gainés de toile. Monnaie d’échange courante.',                   19.00, 19.00, 19.00,  45, 1),
    (6, 'Ration lyophilisée',         'Vivres',    'Lentilles et lichen fumé. Se conserve un hiver entier.',                    9.00,  9.00,  9.00, 200, 1),
    (7, 'Valve de surpression',       'Mécanique', 'Tarée à 6 bars. Empêche votre chaudière de vous emporter.',                57.00, 57.00, 57.00,   6, 1),
    (8, 'Graines de lichen azuré',    'Culture',   'Pousse sans soleil. Sachet de 200 graines.',                                6.00,  6.00,  6.00,  80, 1);

INSERT INTO price_history (product_id, old_price, new_price, reason, created_at)
SELECT id, base_price, base_price, 'init', '2026-02-01 08:00:00' FROM products;
INSERT INTO price_history (product_id, old_price, new_price, reason, created_at) VALUES
    (2, 22.00, 22.50, 'purchase', '2026-02-08 10:02:00');

INSERT INTO product_likes (user_id, product_id) VALUES
    (1, 2), (2, 2), (3, 2), (4, 2), (5, 2),
    (1, 5), (3, 5), (4, 5),
    (2, 1), (4, 1),
    (5, 4),
    (3, 8),
    (1, 6);

INSERT INTO discounts (code, discount_type, value) VALUES
    ('VAPEUR10',  'percent', 10),
    ('CUIVRE5',   'fixed',    5),
    ('CONSEIL20', 'percent', 20);


INSERT INTO orders (id, number, user_id, subtotal, discount_amount, total, status, payment_method, created_at, paid_at, delivered_at) VALUES
    (1, 'FAC-2026-0040', 4, 71.50, 0, 71.50, 'delivered', 'card_simulated', '2026-02-08 10:00:00', '2026-02-08 10:02:00', '2026-02-09 09:00:00'),
    (2, 'FAC-2026-0041', 3, 48.00, 0, 48.00, 'paid',      'barter',         '2026-02-09 14:30:00', '2026-02-09 14:31:00', NULL),
    (3, NULL,            5, 24.00, 0, 24.00, 'cart',     NULL,             NOW(),                 NULL,                  NULL);

INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES
    (1, 4, 1, 34.00),
    (1, 2, 1, 22.50),
    (1, 3, 1, 15.00),
    (2, 1, 1, 48.00),
    (3, 6, 2,  9.00),
    (3, 8, 1,  6.00);

INSERT INTO barter_transactions (user_id, product_id, order_id, offered_item, offered_quantity, estimated_value, status, created_at, decided_at) VALUES
    (3, 1,    2,    'Bobines de fil de cuivre', 3, 48.00, 'accepted', '2026-02-09 14:20:00', '2026-02-09 14:31:00'),
    (4, 4,    NULL, 'Rations lyophilisées',     3, 27.00, 'refused',  '2026-02-10 11:00:00', '2026-02-10 11:30:00'),
    (5, 7,    NULL, 'Engrenages de laiton n°7', 4, 60.00, 'proposed', NOW() - INTERVAL 1 HOUR, NULL);

INSERT INTO colony_events (event_type, title, event_date, event_time, created_by) VALUES
    ('ravitaillement', 'Ravitaillement — convoi nord',  '2026-02-02', '07:00', 1),
    ('maintenance',    'Maintenance de la chaudière B', '2026-02-03', '10:00', 1),
    ('couvre_feu',     'Couvre-feu renforcé',           '2026-02-06', '21:00', 1),
    ('couvre_feu',     'Couvre-feu renforcé',           '2026-02-07', '21:00', 1),
    ('ravitaillement', 'Ravitaillement — convoi nord',  '2026-02-09', '07:00', 1),
    ('filtres',        'Inspection des filtres à air',  '2026-02-09', '09:00', 1),
    ('maintenance',    'Maintenance de la chaudière B', '2026-02-12', '10:00', 1),
    ('conseil',        'Séance du Grand Conseil',       '2026-02-12', '15:00', 1),
    ('alerte',         'Exercice d’alerte soufre',      '2026-02-12', '18:00', 1),
    ('couvre_feu',     'Couvre-feu renforcé',           '2026-02-13', '21:00', 1),
    ('couvre_feu',     'Couvre-feu renforcé',           '2026-02-14', '21:00', 1),
    ('ravitaillement', 'Ravitaillement — convoi nord',  '2026-02-16', '07:00', 1),
    ('maintenance',    'Maintenance de la chaudière B', '2026-02-17', '10:00', 1),
    ('alerte',         'Exercice d’alerte soufre',      '2026-02-19', '18:00', 1),
    ('filtres',        'Inspection des filtres à air',  '2026-02-19', '09:00', 1),
    ('maintenance',    'Maintenance de la chaudière B', '2026-02-19', '10:00', 1),
    ('couvre_feu',     'Couvre-feu renforcé',           '2026-02-20', '21:00', 1),
    ('couvre_feu',     'Couvre-feu renforcé',           '2026-02-21', '21:00', 1),
    ('ravitaillement', 'Ravitaillement — convoi nord',  '2026-02-23', '07:00', 1),
    ('filtres',        'Inspection des filtres à air',  '2026-02-23', '09:00', 1),
    ('maintenance',    'Maintenance de la chaudière B', '2026-02-24', '10:00', 1),
    ('conseil',        'Séance du Grand Conseil',       '2026-02-26', '15:00', 1),
    ('ravitaillement', 'Ravitaillement — convoi nord',  '2026-02-26', '07:00', 1),
    ('alerte',         'Exercice d’alerte soufre',      '2026-02-26', '18:00', 1),
    ('maintenance',    'Maintenance de la chaudière B', '2026-02-26', '10:00', 1),
    ('couvre_feu',     'Couvre-feu renforcé',           '2026-02-27', '21:00', 1),
    ('couvre_feu',     'Couvre-feu renforcé',           '2026-02-28', '21:00', 1);

INSERT INTO shift_notes (user_id, note_date, shift, content) VALUES
    (2, '2026-02-12', 'matin', 'Chaudière B relancée à 5,2 bars. Rien à signaler côté valves.'),
    (3, '2026-02-12', 'soir',  'Exercice d’alerte : 4 min pour rejoindre les abris. Trop lent, on refait jeudi.');

INSERT INTO shadow_telegraph_messages (user_id, content, created_at) VALUES
    (2, 'Chaudière B relancée. Pression stable.',                               '2026-02-12 08:14:00'),
    (3, '40 bobines de cuivre arrivées avec le convoi nord, catalogue à jour.', '2026-02-12 08:31:00'),
    (2, 'Parfait. Montez le stock, la demande grimpe.',                         '2026-02-12 08:33:00');

INSERT INTO survivor_journal_logs (user_id, actor_label, message, kind, created_at) VALUES
    (4,    'Oscar Rivet', 'A proposé 3 rations contre une lampe à huile.',  'info',  NOW() - INTERVAL 70 MINUTE),
    (NULL, 'Moniteur',    'Pic de soufre à 81 ppm, résorbé en 4 minutes.', 'alert', NOW() - INTERVAL 45 MINUTE),
    (NULL, 'Chaudière B', 'Redémarrage réussi après maintenance.',         'ok',    NOW() - INTERVAL 28 MINUTE),
    (NULL, 'Convoi nord', 'Arrivée de 40 bobines de cuivre au dépôt 3.',   'info',  NOW() - INTERVAL 20 MINUTE);

COMMIT;
