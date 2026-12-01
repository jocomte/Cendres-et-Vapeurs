
USE cendres_et_vapeurs;
SET NAMES utf8mb4;

START TRANSACTION;

INSERT INTO roles (id, code, label, level) VALUES
    (1, 'invite', 'Invité',         0),
    (2, 'user',   'Utilisateur',    1),
    (3, 'editor', 'Éditeur',        2),
    (4, 'admin',  'Administrateur', 3);

--"Demo1234!"
INSERT INTO users (id, display_name, email, password_hash, role_id, two_factor_enabled) VALUES
    (1, 'Ada Ferraille',   'ada.ferraille@zone-franche.org', '$2a$10$ygWsrTbKFQ5E1gPi0Stt8OURSKYgL/jOkRvB6FvosiqD07WDDI8Bu', 4, TRUE),
    (2, 'Gaspard Soupape', 'g.soupape@zone-franche.org',     '$2a$10$nuB9r8PJX3rGR9FKzeNRluY/jZmFgUQPzEMN7VzEpiQ2tH/LwbKP6', 4, TRUE),
    (3, 'Lise Charbon',    'lise.c@zone-franche.org',        '$2a$10$o3l5YVTwXtGQ0vjvvUjZBu/pQtKuZz8NDnPf/ZVgZmVvmjfTKRS9S', 3, TRUE),
    (4, 'Oscar Rivet',     'oscar.rivet@zone-franche.org',   '$2a$10$qvMTE36fKGFokw1IT4pY5OU5gdGIs3EWKqIWZ8P1pLZigELdxbixu', 2, TRUE),
    (5, 'Nina Vapeur',     'nina.v@zone-franche.org',        '$2a$10$s3mcDxFdwungeS4WtjguE.2/cd8UV.MKV30Z/0TMieNjI8hs9nUnO', 2, FALSE);

INSERT INTO categories (id, name) VALUES
    (1, 'Survie'), (2, 'Vivres'), (3, 'Mécanique'), (4, 'Éclairage'), (5, 'Culture');

INSERT INTO products (id, category_id, name, description, base_price, price, previous_price, stock, created_by) VALUES
    (1, 1, 'Masque filtrant au charbon', 'Double cartouche, joint en cuir huilé. Tient 40 heures de brume soufrée.', 48.00, 48.00, 48.00,  14, 1),
    (2, 2, 'Bidon d’eau purifiée 5 L',   'Filtrée trois fois à la chaudière centrale, scellée à la cire.',           22.00, 22.00, 22.00,  60, 1),
    (3, 3, 'Engrenage de laiton n°7',    '48 dents usinées à la main. Compatible pompes de la Guilde.',              15.00, 15.00, 15.00, 120, 1),
    (4, 4, 'Lampe à huile de schiste',   'Verre trempé, mèche réglable, 9 heures d’autonomie.',                      34.00, 34.00, 34.00,  22, 1),
    (5, 3, 'Bobine de fil de cuivre',    '50 mètres gainés de toile. Monnaie d’échange courante.',                   19.00, 19.00, 19.00,  45, 1),
    (6, 2, 'Ration lyophilisée',         'Lentilles et lichen fumé. Se conserve un hiver entier.',                    9.00,  9.00,  9.00, 200, 1),
    (7, 3, 'Valve de surpression',       'Tarée à 6 bars. Empêche votre chaudière de vous emporter.',                57.00, 57.00, 57.00,   6, 1),
    (8, 5, 'Graines de lichen azuré',    'Pousse sans soleil. Sachet de 200 graines.',                                6.00,  6.00,  6.00,  80, 1);

INSERT INTO price_history (product_id, old_price, new_price, reason)
SELECT id, base_price, base_price, 'init' FROM products;


INSERT INTO product_likes (user_id, product_id) VALUES
    (1, 2), (2, 2), (3, 2), (4, 2), (5, 2),
    (1, 5), (3, 5), (4, 5),
    (2, 1), (4, 1),
    (5, 4),
    (3, 8),
    (1, 6);

INSERT INTO promo_codes (code, discount_type, value) VALUES
    ('VAPEUR10',  'percent', 10),
    ('CUIVRE5',   'fixed',    5),
    ('CONSEIL20', 'percent', 20);

INSERT INTO orders (id, number, user_id, subtotal, discount_amount, total, status, created_at, paid_at, delivered_at) VALUES
    (1, 'FAC-2026-0040', 4, 71.50, 0, 71.50, 'delivered', '2026-02-08 10:00:00', '2026-02-08 10:02:00', '2026-02-09 09:00:00'),
    (2, 'FAC-2026-0041', 3, 48.00, 0, 48.00, 'paid',      '2026-02-09 14:30:00', '2026-02-09 14:31:00', NULL);

INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES
    (1, 4, 1, 34.00),
    (1, 2, 1, 22.50),
    (1, 3, 1, 15.00),
    (2, 1, 1, 48.00);

INSERT INTO payments (order_id, method, status, amount, card_last4)
SELECT id, 'card_simulated', 'succeeded', total, '4242' FROM orders;

INSERT INTO invoices (order_id, issued_at)
SELECT id, paid_at FROM orders;

UPDATE order_number_seq SET value = 41 WHERE id = 1;

INSERT INTO event_types (id, code, label, short_label, color, default_time) VALUES
    (1, 'rav', 'Ravitaillement — convoi nord',  'Ravitaillement',   '#8FCB7A', '07:00'),
    (2, 'mnt', 'Maintenance de la chaudière B', 'Maint. chaudière', '#F0A04B', '10:00'),
    (3, 'cvf', 'Couvre-feu renforcé',           'Couvre-feu',       '#8FC1EE', '21:00'),
    (4, 'cns', 'Séance du Grand Conseil',       'Conseil',          '#D9A6F0', '15:00'),
    (5, 'alr', 'Exercice d’alerte soufre',      'Exercice alerte',  '#FF7A6A', '18:00'),
    (6, 'fil', 'Inspection des filtres à air',  'Filtres',          '#F0C987', '09:00');

INSERT INTO calendar_events (event_type_id, title, event_date, event_time, created_by)
SELECT t.id, t.label, e.d, t.default_time, 1
FROM (
              SELECT 'rav' AS code, '2026-02-02' AS d
    UNION ALL SELECT 'mnt', '2026-02-03'
    UNION ALL SELECT 'cvf', '2026-02-06'
    UNION ALL SELECT 'cvf', '2026-02-07'
    UNION ALL SELECT 'rav', '2026-02-09'
    UNION ALL SELECT 'fil', '2026-02-09'
    UNION ALL SELECT 'mnt', '2026-02-12'
    UNION ALL SELECT 'cns', '2026-02-12'
    UNION ALL SELECT 'alr', '2026-02-12'
    UNION ALL SELECT 'cvf', '2026-02-13'
    UNION ALL SELECT 'cvf', '2026-02-14'
    UNION ALL SELECT 'rav', '2026-02-16'
    UNION ALL SELECT 'mnt', '2026-02-17'
    UNION ALL SELECT 'alr', '2026-02-19'
    UNION ALL SELECT 'fil', '2026-02-19'
    UNION ALL SELECT 'mnt', '2026-02-19'
    UNION ALL SELECT 'cvf', '2026-02-20'
    UNION ALL SELECT 'cvf', '2026-02-21'
    UNION ALL SELECT 'rav', '2026-02-23'
    UNION ALL SELECT 'fil', '2026-02-23'
    UNION ALL SELECT 'mnt', '2026-02-24'
    UNION ALL SELECT 'cns', '2026-02-26'
    UNION ALL SELECT 'rav', '2026-02-26'
    UNION ALL SELECT 'alr', '2026-02-26'
    UNION ALL SELECT 'mnt', '2026-02-26'
    UNION ALL SELECT 'cvf', '2026-02-27'
    UNION ALL SELECT 'cvf', '2026-02-28'
) AS e
JOIN event_types t ON t.code = e.code;

INSERT INTO shift_notes (user_id, note_date, shift, content) VALUES
    (2, '2026-02-12', 'matin', 'Chaudière B relancée à 5,2 bars. Rien à signaler côté valves.'),
    (3, '2026-02-12', 'soir',  'Exercice d’alerte : 4 min pour rejoindre les abris. Trop lent, on refait jeudi.');

INSERT INTO chat_messages (user_id, content, created_at) VALUES
    (2, 'Chaudière B relancée. Pression stable.',                               '2026-02-12 08:14:00'),
    (3, '40 bobines de cuivre arrivées avec le convoi nord, catalogue à jour.', '2026-02-12 08:31:00'),
    (2, 'Parfait. Montez le stock, la demande grimpe.',                         '2026-02-12 08:33:00');

INSERT INTO app_settings (`key`, value) VALUES
    ('sulfur_alert_threshold',   '75'),
    ('sulfur_warning_threshold', '60'),
    ('price_view_bump_min_pct',  '1'),
    ('price_view_bump_max_pct',  '4'),
    ('price_purchase_bump_pct',  '4');

INSERT INTO toxicity_readings (sulfur_ppm, is_alert, recorded_at)
WITH RECURSIVE seq (i) AS (
    SELECT 1 UNION ALL SELECT i + 1 FROM seq WHERE i < 48
)
SELECT s.ppm, s.ppm > 75, NOW() - INTERVAL ((48 - s.i) * 5) MINUTE
FROM (
    SELECT i, ROUND(42 + SIN(i / 4.0) * 9 + (i % 5), 2) AS ppm FROM seq
) AS s;

INSERT INTO activity_logs (actor_label, message, kind, created_at) VALUES
    ('Oscar Rivet', 'A troqué 3 rations contre une lampe à huile.',  'info',  NOW() - INTERVAL 70 MINUTE),
    ('Moniteur',    'Pic de soufre à 81 ppm, résorbé en 4 minutes.', 'alert', NOW() - INTERVAL 45 MINUTE),
    ('Chaudière B', 'Redémarrage réussi après maintenance.',         'ok',    NOW() - INTERVAL 28 MINUTE),
    ('Convoi nord', 'Arrivée de 40 bobines de cuivre au dépôt 3.',   'info',  NOW() - INTERVAL 20 MINUTE);

COMMIT;
