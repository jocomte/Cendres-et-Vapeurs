
CREATE DATABASE IF NOT EXISTS cendres_et_vapeurs
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE cendres_et_vapeurs;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS
    survivor_journal_logs, shadow_telegraph_messages, shift_notes, colony_events,
    barter_transactions, order_items, orders, discounts, price_history,
    product_likes, products, access_logs, two_factor_sessions, users, roles;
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
--  Double authentification et journal d'accès
-- ---------------------------------------------------------------------
CREATE TABLE two_factor_sessions (
    id           BIGINT       AUTO_INCREMENT PRIMARY KEY,
    user_id      BIGINT       NOT NULL,
    code_hash    VARCHAR(255) NOT NULL,
    channel      VARCHAR(20)  NOT NULL DEFAULT 'email' CHECK (channel IN ('email', 'third_party')),
    attempts     SMALLINT     NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 5),
    ip_address   VARCHAR(45)  NULL,
    created_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at   DATETIME     NOT NULL,
    validated_at DATETIME     NULL,
    CHECK (expires_at > created_at),
    INDEX two_factor_user_idx (user_id, created_at DESC),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE access_logs (
    id          BIGINT       AUTO_INCREMENT PRIMARY KEY,
    user_id     BIGINT       NULL,
    ip_address  VARCHAR(45)  NULL,
    method      VARCHAR(10)  NOT NULL CHECK (method IN ('GET','POST','PUT','PATCH','DELETE','OPTIONS','HEAD')),
    path        VARCHAR(500) NOT NULL,
    status_code SMALLINT     NOT NULL CHECK (status_code BETWEEN 100 AND 599),
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX access_logs_created_idx (created_at DESC),
    INDEX access_logs_user_idx (user_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
--  E-commerce
-- ---------------------------------------------------------------------
CREATE TABLE products (
    id             BIGINT        AUTO_INCREMENT PRIMARY KEY,
    name           VARCHAR(150)  NOT NULL UNIQUE,
    category       VARCHAR(50)   NOT NULL,
    description    TEXT          NOT NULL DEFAULT (''),
    base_price     DECIMAL(10,2) NOT NULL CHECK (base_price > 0),
    price          DECIMAL(10,2) NOT NULL CHECK (price >= 0),
    previous_price DECIMAL(10,2) NOT NULL CHECK (previous_price >= 0),
    stock          INT           NOT NULL DEFAULT 0 CHECK (stock >= 0),
    is_active      BOOLEAN       NOT NULL DEFAULT TRUE,
    created_by     BIGINT        NULL,
    created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX products_category_idx (category),
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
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

CREATE TABLE discounts (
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

CREATE TABLE orders (
    id              BIGINT        AUTO_INCREMENT PRIMARY KEY,
    number          VARCHAR(20)   NULL UNIQUE,
    user_id         BIGINT        NOT NULL,
    discount_id     BIGINT        NULL,
    subtotal        DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (subtotal >= 0),
    discount_amount DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    total           DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (total >= 0),
    status          VARCHAR(20)   NOT NULL DEFAULT 'cart'
                    CHECK (status IN ('cart', 'pending', 'paid', 'delivered', 'cancelled')),
    payment_method  VARCHAR(20)   NULL CHECK (payment_method IN ('card_simulated', 'barter')),
    created_at      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    paid_at         DATETIME      NULL,
    delivered_at    DATETIME      NULL,
    CHECK (discount_amount <= subtotal),
    CHECK (total = subtotal - discount_amount),
    INDEX orders_user_idx (user_id),
    INDEX orders_status_idx (status),
    FOREIGN KEY (user_id)     REFERENCES users(id)     ON DELETE RESTRICT,
    FOREIGN KEY (discount_id) REFERENCES discounts(id) ON DELETE SET NULL
) ENGINE=InnoDB;

DELIMITER $$
CREATE TRIGGER orders_before_insert BEFORE INSERT ON orders
FOR EACH ROW
BEGIN
    CALL enforce_min_role(NEW.user_id, 1, 'orders');
    IF NEW.status <> 'cart' AND NEW.number IS NULL THEN
        SET NEW.number = CONCAT('FAC-', YEAR(NOW()), '-', LPAD((
            SELECT COALESCE(MAX(CAST(SUBSTRING_INDEX(number, '-', -1) AS UNSIGNED)), 0) + 1
            FROM orders WHERE number LIKE CONCAT('FAC-', YEAR(NOW()), '-%')
        ), 4, '0'));
    END IF;
END$$

CREATE TRIGGER orders_before_update BEFORE UPDATE ON orders
FOR EACH ROW
BEGIN
    IF NEW.status <> 'cart' AND NEW.number IS NULL THEN
        SET NEW.number = CONCAT('FAC-', YEAR(NOW()), '-', LPAD((
            SELECT COALESCE(MAX(CAST(SUBSTRING_INDEX(number, '-', -1) AS UNSIGNED)), 0) + 1
            FROM orders WHERE number LIKE CONCAT('FAC-', YEAR(NOW()), '-%')
        ), 4, '0'));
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

-- ---------------------------------------------------------------------
--  Troc
-- ---------------------------------------------------------------------
CREATE TABLE barter_transactions (
    id               BIGINT        AUTO_INCREMENT PRIMARY KEY,
    user_id          BIGINT        NOT NULL,
    product_id       BIGINT        NULL,
    order_id         BIGINT        NULL,
    offered_item     VARCHAR(255)  NOT NULL CHECK (CHAR_LENGTH(TRIM(offered_item)) > 0),
    offered_quantity INT           NOT NULL DEFAULT 1 CHECK (offered_quantity > 0),
    estimated_value  DECIMAL(10,2) NOT NULL CHECK (estimated_value >= 0),
    status           VARCHAR(20)   NOT NULL DEFAULT 'proposed'
                     CHECK (status IN ('proposed', 'accepted', 'refused')),
    created_at       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    decided_at       DATETIME      NULL,
    INDEX barter_user_idx (user_id),
    INDEX barter_status_idx (status),
    FOREIGN KEY (user_id)    REFERENCES users(id)    ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL,
    FOREIGN KEY (order_id)   REFERENCES orders(id)   ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TRIGGER barter_transactions_min_role BEFORE INSERT ON barter_transactions
    FOR EACH ROW CALL enforce_min_role(NEW.user_id, 1, 'barter_transactions');

-- ---------------------------------------------------------------------
--  Planning
-- ---------------------------------------------------------------------

CREATE TABLE colony_events (
    id          BIGINT       AUTO_INCREMENT PRIMARY KEY,
    event_type  VARCHAR(20)  NOT NULL CHECK (event_type IN
                ('ravitaillement', 'maintenance', 'couvre_feu', 'conseil', 'alerte', 'filtres')),
    title       VARCHAR(255) NOT NULL,
    event_date  DATE         NOT NULL,
    event_time  TIME         NOT NULL,
    created_by  BIGINT       NULL,
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX colony_events_date_idx (event_date),
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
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
--  Communication et journal
-- ---------------------------------------------------------------------

CREATE TABLE shadow_telegraph_messages (
    id         BIGINT   AUTO_INCREMENT PRIMARY KEY,
    user_id    BIGINT   NULL,
    content    TEXT     NOT NULL CHECK (CHAR_LENGTH(content) BETWEEN 1 AND 2000),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX telegraph_created_idx (created_at DESC),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TRIGGER shadow_telegraph_min_role BEFORE INSERT ON shadow_telegraph_messages
    FOR EACH ROW CALL enforce_min_role(NEW.user_id, 2, 'shadow_telegraph_messages');

CREATE TABLE survivor_journal_logs (
    id          BIGINT       AUTO_INCREMENT PRIMARY KEY,
    user_id     BIGINT       NULL,
    actor_label VARCHAR(100) NOT NULL,
    message     TEXT         NOT NULL,
    kind        VARCHAR(10)  NOT NULL DEFAULT 'info' CHECK (kind IN ('info', 'ok', 'alert')),
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX journal_created_idx (created_at DESC),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;
