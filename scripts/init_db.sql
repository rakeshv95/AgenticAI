-- init_db.sql — eComBot seed schema
-- Runs automatically on first Postgres container start.
-- Idempotent: all statements use IF NOT EXISTS / ON CONFLICT DO NOTHING.

-- ── Orders ────────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS orders (
    order_id        VARCHAR(20)   PRIMARY KEY,
    customer_name   VARCHAR(100)  NOT NULL,
    customer_email  VARCHAR(200)  NOT NULL,
    status          VARCHAR(20)   NOT NULL DEFAULT 'Confirmed',
    carrier         VARCHAR(50)   NOT NULL,
    eta             VARCHAR(50)   NOT NULL,
    total_inr       NUMERIC(12,2) NOT NULL,
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT now()
);

-- ── Order items ───────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS order_items (
    id          BIGSERIAL    PRIMARY KEY,
    order_id    VARCHAR(20)  NOT NULL REFERENCES orders(order_id),
    product_id  VARCHAR(20)  NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    quantity    INTEGER      NOT NULL DEFAULT 1,
    price_inr   NUMERIC(12,2) NOT NULL
);

-- ── Products ──────────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS products (
    product_id   VARCHAR(20)   PRIMARY KEY,
    name         VARCHAR(200)  NOT NULL,
    category     VARCHAR(50)   NOT NULL,
    price_inr    NUMERIC(12,2) NOT NULL,
    specs        TEXT          NOT NULL,
    warranty     VARCHAR(100)  NOT NULL,
    in_stock     BOOLEAN       NOT NULL DEFAULT TRUE,
    stock_qty    INTEGER       NOT NULL DEFAULT 0
);

-- ── Durable conversation history ──────────────────────────────────────────
CREATE TABLE IF NOT EXISTS session_history (
    id          BIGSERIAL    PRIMARY KEY,
    session_id  VARCHAR(100) NOT NULL,
    user_id     VARCHAR(100) NOT NULL,
    role        VARCHAR(20)  NOT NULL,   -- 'user' | 'model'
    content     TEXT         NOT NULL,
    tool_calls  JSONB,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_sh_session ON session_history (session_id, created_at);

-- ── Order seed data ───────────────────────────────────────────────────────
INSERT INTO orders (order_id, customer_name, customer_email, status, carrier, eta, total_inr)
VALUES
    ('ORD-001', 'Priya Sharma',  'priya@example.com',  'Shipped',    'BlueDart',  '8 Jul 2026',           32999.00),
    ('ORD-002', 'Ravi Patel',    'ravi@example.com',   'Processing', 'DTDC',      '10 Jul 2026',          18999.00),
    ('ORD-003', 'Aisha Mehta',   'aisha@example.com',  'Delivered',  'FedEx',     'Already delivered',    42499.00),
    ('ORD-004', 'James Liu',     'james@example.com',  'Confirmed',  'Delhivery', '12 Jul 2026',           1299.00),
    ('ORD-005', 'Maria Santos',  'maria@example.com',  'Cancelled',  'BlueDart',  'Cancelled',             5499.00)
ON CONFLICT (order_id) DO NOTHING;

INSERT INTO order_items (order_id, product_id, product_name, quantity, price_inr)
VALUES
    ('ORD-001', 'PROD-001', 'Samsung Galaxy A55 (6GB/128GB)',    1, 32999.00),
    ('ORD-002', 'PROD-002', 'Xiaomi Redmi Note 13 (8GB/256GB)',  1, 18999.00),
    ('ORD-003', 'PROD-004', 'Sony Bravia 43" 4K TV',             1, 38999.00),
    ('ORD-003', 'PROD-007', 'HDMI Cable 2m',                     1,  3500.00),
    ('ORD-004', 'PROD-006', 'boAt Rockerz 450 Headphones',       1,  1299.00),
    ('ORD-005', 'PROD-005', 'Skyworth 32" HD Decoder',           1,  5499.00)
ON CONFLICT DO NOTHING;

-- ── Product seed data ─────────────────────────────────────────────────────
INSERT INTO products (product_id, name, category, price_inr, specs, warranty, in_stock, stock_qty)
VALUES
    ('PROD-001', 'Samsung Galaxy A55',        'smartphone',  32999.00,
     '6.6-inch Super AMOLED, 6GB/128GB, Exynos 1480, 50MP OIS camera, 5000mAh, IP67',
     '1 year manufacturer warranty', TRUE,  45),

    ('PROD-002', 'Xiaomi Redmi Note 13',      'smartphone',  18999.00,
     '6.67-inch AMOLED 120Hz, 8GB/256GB, Snapdragon 685, 108MP camera, 5000mAh',
     '1 year manufacturer warranty', TRUE,  78),

    ('PROD-003', 'OnePlus Nord CE 3 Lite',    'smartphone',  16999.00,
     '6.72-inch IPS LCD 120Hz, 8GB/128GB, Snapdragon 695, 108MP camera, 5000mAh',
     '1 year manufacturer warranty', TRUE,  32),

    ('PROD-004', 'Sony Bravia 43" 4K TV',     'television',  38999.00,
     '43-inch 4K UHD, Android TV 11, X1 processor, Dolby Audio, HDMI ARC, Wi-Fi',
     '2 years manufacturer warranty', TRUE,  12),

    ('PROD-005', 'Skyworth 32" HD Decoder',   'decoder',      5499.00,
     'HD satellite decoder, USB PVR, HDMI output, EPG, multi-language',
     '1 year manufacturer warranty', FALSE,   0),

    ('PROD-006', 'boAt Rockerz 450',          'accessories',  1299.00,
     'Over-ear Bluetooth 5.0, 15hr battery, 40mm drivers, foldable, AUX input',
     '1 year manufacturer warranty', TRUE, 120),

    ('PROD-007', 'HDMI Cable 2m (4K)',        'accessories',   499.00,
     'HDMI 2.0, 4K@60Hz, gold-plated connectors, braided nylon, 2m',
     '6 months warranty', TRUE, 250),

    ('PROD-008', 'Samsung 45W USB-C Charger', 'accessories',  1899.00,
     '45W Super Fast Charging, USB-C PD, compatible with Galaxy S/A series',
     '1 year manufacturer warranty', TRUE,  60)
ON CONFLICT (product_id) DO NOTHING;
