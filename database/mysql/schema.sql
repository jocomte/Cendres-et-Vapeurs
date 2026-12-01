
CREATE DATABASE IF NOT EXISTS cendres_et_vapeurs
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE cendres_et_vapeurs;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

DROP VIEW IF EXISTS v_orders_summary, v_calendar_days, v_products_ranked;
DROP TABLE IF EXISTS
    contact_messages, activity_logs, app_settings, toxicity_readings,
    chat_messages, shift_notes, calendar_events, event_types,
    invoices, payments, order_items, orders, order_number_seq, promo_codes,
    price_history, product_likes, products, categories,
    access_logs, auth_sessions, auth_otp_codes, users, roles;
DROP PROCEDURE IF EXISTS enforce_min_role;

SET FOREIGN_KEY_CHECKS = 1;

-- ---------------------------------------------------------------------
--  Rôles et utilisateurs
-- ---------------------------------------------------------------------
CREATE TABLE roles (
    id     SMALLINT    PRIMARY KEY,
    code   VARCHAR(20) NOT NULL UNIQUE CHECK (code IN ('invite', 'user', 'editor', 'admin')),
    label  VARCHAR(50) NOT NULL,
    level  SMALLINT    NOT NULL UNIQUE CHECK (level BETWEEN 0 AND 3)
) ENGINE=InnoDB;

CREATE TABLE users (
    id                 BIGINT       AUTO_INCREMENT PRIMARY KEY,
    display_name       VARCHAR(100) NOT NULL CHECK (CHAR_LENGTH(TRIM(display_name)) > 0),
    email              VARCHAR(255) NOT NULL UNIQUE CHECK (LOCATE('@', email) > 1),
    password_hash      VARCHAR(255) NOT NULL,
    role_id            SMALLINT     NOT NULL DEFAULT 2,
    two_factor_enabled BOOLEAN      NOT NULL DEFAULT TRUE,
    is_active          BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_login_at      DATETIME     NULL,
    INDEX users_role_idx (role_id),
    FOREIGN KEY (role_id) REFERENCES roles(id)
) ENGINE=InnoDB;

DELIMITER $$
CREATE PROCEDURE enforce_min_role(IN p_user_id BIGINT, IN p_required SMALLINT, IN p_table VARCHAR(64))
BEGIN
    DECLARE user_level SMALLINT DEFAULT NULL;
    DECLARE msg VARCHAR(255);

    SELECT r.level INTO user_level
    FROM users u JOIN roles r ON r.id = u.role_id
    WHERE u.id = p_user_id AND u.is_active;

    IF user_level IS NULL OR user_level < p_required THEN
        SET msg = CONCAT('Accès refusé : niveau ', p_required, ' requis pour écrire dans ', p_table);
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = msg;
    END IF;
END$$
DELIMITER ;

-- ---------------------------------------------------------------------
--  Authentification
-- ---------------------------------------------------------------------
CREATE TABLE auth_otp_codes (
    id          BIGINT       AUTO_INCREMENT PRIMARY KEY,
    user_id     BIGINT       NOT NULL,
    code_hash   VARCHAR(255) NOT NULL,
    channel     VARCHAR(20)  NOT NULL DEFAULT 'email' CHECK (channel IN ('email', 'third_party')),
    attempts    SMALLINT     NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 5),
    ip_address  VARCHAR(45)  NULL,
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at  DATETIME     NOT NULL,
    consumed_at DATETIME     NULL,
    CHECK (expires_at > created_at),
    INDEX auth_otp_user_idx (user_id, created_at DESC),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE auth_sessions (
    id                  CHAR(36)     PRIMARY KEY DEFAULT (UUID()),
    user_id             BIGINT       NOT NULL,
    token_hash          VARCHAR(255) NOT NULL UNIQUE,
    two_factor_verified BOOLEAN      NOT NULL DEFAULT FALSE,
    ip_address          VARCHAR(45)  NULL,
    user_agent          TEXT         NULL,
    created_at          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at          DATETIME     NOT NULL,
    revoked_at          DATETIME     NULL,
    CHECK (expires_at > created_at),
    INDEX auth_sessions_user_idx (user_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE access_logs (
    id          BIGINT       AUTO_INCREMENT PRIMARY KEY,
    user_id     BIGINT       NULL,
    session_id  CHAR(36)     NULL,
    ip_address  VARCHAR(45)  NULL,
    method      VARCHAR(10)  NOT NULL CHECK (method IN ('GET','POST','PUT','PATCH','DELETE','OPTIONS','HEAD')),
    path        VARCHAR(500) NOT NULL,
    status_code SMALLINT     NOT NULL CHECK (status_code BETWEEN 100 AND 599),
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX access_logs_created_idx (created_at DESC),
    INDEX access_logs_user_idx (user_id),
    FOREIGN KEY (user_id)    REFERENCES users(id)         ON DELETE SET NULL,
    FOREIGN KEY (session_id) REFERENCES auth_sessions(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
--  Boutique
-- ---------------------------------------------------------------------
CREATE TABLE categories (
    id    SMALLINT     AUTO_INCREMENT PRIMARY KEY,
    name  VARCHAR(100) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE products (
    id             BIGINT        AUTO_INCREMENT PRIMARY KEY,
    category_id    SMALLINT      NOT NULL,
    name           VARCHAR(150)  NOT NULL UNIQUE,
    description    TEXT          NOT NULL DEFAULT (''),
    base_price     DECIMAL(10,2) NOT NULL CHECK (base_price > 0),
    price          DECIMAL(10,2) NOT NULL CHECK (price >= 0),
    previous_price DECIMAL(10,2) NOT NULL CHECK (previous_price >= 0),
    stock          INT           NOT NULL DEFAULT 0 CHECK (stock >= 0),
    is_active      BOOLEAN       NOT NULL DEFAULT TRUE,
    created_by     BIGINT        NULL,
    created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX products_category_idx (category_id),
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT,
    FOREIGN KEY (created_by)  REFERENCES users(id)      ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE product_likes (
    user_id    BIGINT   NOT NULL,
    product_id BIGINT   NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, product_id),
    INDEX product_likes_product_idx (product_id),
    FOREIGN KEY (user_id)    REFERENCES users(id)    ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TRIGGER product_likes_min_role BEFORE INSERT ON product_likes
    FOR EACH ROW CALL enforce_min_role(NEW.user_id, 1, 'product_likes');

CREATE TABLE price_history (
    id         BIGINT        AUTO_INCREMENT PRIMARY KEY,
    product_id BIGINT        NOT NULL,
    old_price  DECIMAL(10,2) NOT NULL CHECK (old_price >= 0),
    new_price  DECIMAL(10,2) NOT NULL CHECK (new_price >= 0),
    reason     VARCHAR(20)   NOT NULL CHECK (reason IN ('init', 'view', 'purchase', 'manual')),
    created_at DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX price_history_product_idx (product_id, created_at DESC),
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE promo_codes (
    id            BIGINT        AUTO_INCREMENT PRIMARY KEY,
    code          VARCHAR(50)   NOT NULL UNIQUE CHECK (CAST(code AS BINARY) = CAST(UPPER(code) AS BINARY)),
    discount_type VARCHAR(10)   NOT NULL CHECK (discount_type IN ('percent', 'fixed')),
    value         DECIMAL(10,2) NOT NULL CHECK (value > 0),
    is_active     BOOLEAN       NOT NULL DEFAULT TRUE,
    valid_from    DATETIME      NULL,
    valid_until   DATETIME      NULL,
    max_uses      INT           NULL CHECK (max_uses IS NULL OR max_uses > 0),
    used_count    INT           NOT NULL DEFAULT 0 CHECK (used_count >= 0),
    created_at    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (discount_type <> 'percent' OR value <= 100),
    CHECK (valid_until IS NULL OR valid_from IS NULL OR valid_until > valid_from)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
--  Commandes
-- ---------------------------------------------------------------------
CREATE TABLE order_number_seq (
    id    TINYINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    value INT     NOT NULL
) ENGINE=InnoDB;
INSERT INTO order_number_seq (id, value) VALUES (1, 0);

CREATE TABLE orders (
    id              BIGINT        AUTO_INCREMENT PRIMARY KEY,
    number          VARCHAR(20)   NOT NULL DEFAULT '' UNIQUE,
    user_id         BIGINT        NOT NULL,
    promo_code_id   BIGINT        NULL,
    subtotal        DECIMAL(10,2) NOT NULL CHECK (subtotal >= 0),
    discount_amount DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    total           DECIMAL(10,2) NOT NULL CHECK (total >= 0),
    status          VARCHAR(20)   NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'paid', 'delivered', 'cancelled')),
    created_at      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    paid_at         DATETIME      NULL,
    delivered_at    DATETIME      NULL,
    CHECK (discount_amount <= subtotal),
    CHECK (total = subtotal - discount_amount),
    INDEX orders_user_idx (user_id),
    INDEX orders_status_idx (status),
    FOREIGN KEY (user_id)       REFERENCES users(id)       ON DELETE RESTRICT,
    FOREIGN KEY (promo_code_id) REFERENCES promo_codes(id) ON DELETE SET NULL
) ENGINE=InnoDB;

DELIMITER $$
CREATE TRIGGER orders_before_insert BEFORE INSERT ON orders
FOR EACH ROW
BEGIN
    CALL enforce_min_role(NEW.user_id, 1, 'orders');
    IF NEW.number IS NULL OR NEW.number = '' THEN
        UPDATE order_number_seq SET value = LAST_INSERT_ID(value + 1) WHERE id = 1;
        SET NEW.number = CONCAT('FAC-', YEAR(NOW()), '-', LPAD(LAST_INSERT_ID(), 4, '0'));
    END IF;
END$$
DELIMITER ;

CREATE TABLE order_items (
    id         BIGINT        AUTO_INCREMENT PRIMARY KEY,
    order_id   BIGINT        NOT NULL,
    product_id BIGINT        NOT NULL,
    quantity   INT           NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(10,2) NOT NULL CHECK (unit_price >= 0),
    UNIQUE (order_id, product_id),
    INDEX order_items_product_idx (product_id),
    FOREIGN KEY (order_id)   REFERENCES orders(id)   ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE payments (
    id         BIGINT        AUTO_INCREMENT PRIMARY KEY,
    order_id   BIGINT        NOT NULL,
    method     VARCHAR(20)   NOT NULL DEFAULT 'card_simulated' CHECK (method IN ('card_simulated', 'barter')),
    status     VARCHAR(20)   NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'succeeded', 'failed')),
    amount     DECIMAL(10,2) NOT NULL CHECK (amount >= 0),
    card_last4 CHAR(4)       NULL CHECK (card_last4 REGEXP '^[0-9]{4}$'),
    created_at DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX payments_order_idx (order_id),
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE invoices (
    id           BIGINT   AUTO_INCREMENT PRIMARY KEY,
    order_id     BIGINT   NOT NULL UNIQUE,
    issued_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    html_content MEDIUMTEXT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
--  Planning
-- ---------------------------------------------------------------------
CREATE TABLE event_types (
    id           SMALLINT     AUTO_INCREMENT PRIMARY KEY,
    code         VARCHAR(20)  NOT NULL UNIQUE,
    label        VARCHAR(150) NOT NULL,
    short_label  VARCHAR(50)  NOT NULL,
    color        CHAR(7)      NOT NULL CHECK (color REGEXP '^#[0-9A-Fa-f]{6}$'),
    default_time TIME         NOT NULL
) ENGINE=InnoDB;

CREATE TABLE calendar_events (
    id            BIGINT       AUTO_INCREMENT PRIMARY KEY,
    event_type_id SMALLINT     NOT NULL,
    title         VARCHAR(255) NOT NULL,
    event_date    DATE         NOT NULL,
    event_time    TIME         NOT NULL,
    created_by    BIGINT       NULL,
    created_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX calendar_events_date_idx (event_date),
    FOREIGN KEY (event_type_id) REFERENCES event_types(id) ON DELETE RESTRICT,
    FOREIGN KEY (created_by)    REFERENCES users(id)       ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE shift_notes (
    id         BIGINT      AUTO_INCREMENT PRIMARY KEY,
    user_id    BIGINT      NOT NULL,
    note_date  DATE        NOT NULL,
    shift      VARCHAR(10) NOT NULL CHECK (shift IN ('matin', 'soir')),
    content    TEXT        NOT NULL CHECK (CHAR_LENGTH(TRIM(content)) > 0),
    created_at DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE (user_id, note_date, shift),
    INDEX shift_notes_date_idx (note_date),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TRIGGER shift_notes_min_role BEFORE INSERT ON shift_notes
    FOR EACH ROW CALL enforce_min_role(NEW.user_id, 1, 'shift_notes');

-- ---------------------------------------------------------------------
--  Communication, monitoring, réglages, journaux
-- ---------------------------------------------------------------------
CREATE TABLE chat_messages (
    id         BIGINT   AUTO_INCREMENT PRIMARY KEY,
    user_id    BIGINT   NULL,
    content    TEXT     NOT NULL CHECK (CHAR_LENGTH(content) BETWEEN 1 AND 2000),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX chat_messages_created_idx (created_at DESC),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TRIGGER chat_messages_min_role BEFORE INSERT ON chat_messages
    FOR EACH ROW CALL enforce_min_role(NEW.user_id, 2, 'chat_messages');

CREATE TABLE toxicity_readings (
    id          BIGINT       AUTO_INCREMENT PRIMARY KEY,
    sulfur_ppm  DECIMAL(6,2) NOT NULL CHECK (sulfur_ppm >= 0),
    is_alert    BOOLEAN      NOT NULL DEFAULT FALSE,
    recorded_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX toxicity_recorded_idx (recorded_at DESC)
) ENGINE=InnoDB;

CREATE TABLE app_settings (
    `key`      VARCHAR(100) PRIMARY KEY,
    value      TEXT         NOT NULL,
    updated_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE activity_logs (
    id          BIGINT       AUTO_INCREMENT PRIMARY KEY,
    user_id     BIGINT       NULL,
    actor_label VARCHAR(100) NOT NULL,
    message     TEXT         NOT NULL,
    kind        VARCHAR(10)  NOT NULL DEFAULT 'info' CHECK (kind IN ('info', 'ok', 'alert')),
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX activity_logs_created_idx (created_at DESC),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE contact_messages (
    id           BIGINT       AUTO_INCREMENT PRIMARY KEY,
    user_id      BIGINT       NULL,
    sender_name  VARCHAR(100) NOT NULL,
    sender_email VARCHAR(255) NOT NULL CHECK (LOCATE('@', sender_email) > 1),
    subject      VARCHAR(255) NOT NULL,
    message      TEXT         NOT NULL CHECK (CHAR_LENGTH(TRIM(message)) > 0),
    mail_status  VARCHAR(10)  NOT NULL DEFAULT 'pending' CHECK (mail_status IN ('pending', 'sent', 'failed')),
    mail_error   TEXT         NULL,
    created_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sent_at      DATETIME     NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
--  Vues
-- ---------------------------------------------------------------------
CREATE VIEW v_products_ranked AS
SELECT  p.id, p.name, p.description, c.name AS category,
        p.base_price, p.price, p.previous_price,
        CASE WHEN p.price > p.previous_price THEN 'up'
             WHEN p.price < p.previous_price THEN 'down'
             ELSE 'flat' END                         AS trend,
        p.stock,
        COUNT(l.user_id)                             AS likes
FROM products p
JOIN categories c         ON c.id = p.category_id
LEFT JOIN product_likes l ON l.product_id = p.id
WHERE p.is_active
GROUP BY p.id, c.name
ORDER BY likes DESC, p.name;

CREATE VIEW v_calendar_days AS
SELECT  event_date,
        COUNT(*) AS events_count,
        CASE WHEN COUNT(*) >= 3 THEN 'haute_pression'
             WHEN COUNT(*) = 2  THEN 'journee_chargee'
             ELSE 'activite_normale' END AS pressure_level
FROM calendar_events
GROUP BY event_date;

CREATE VIEW v_orders_summary AS
SELECT  o.id, o.number, o.created_at, o.status, o.total,
        u.display_name AS client,
        COALESCE(SUM(oi.quantity), 0) AS items_count
FROM orders o
JOIN users u ON u.id = o.user_id
LEFT JOIN order_items oi ON oi.order_id = o.id
GROUP BY o.id, u.display_name
ORDER BY o.created_at DESC;
