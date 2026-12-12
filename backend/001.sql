CREATE TABLE users (
 id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
 mfa_enabled BOOLEAN NOT NULL DEFAULT FALSE
);
CREATE TABLE user_contacts (
 user_id TEXT REFERENCES users, kind TEXT CHECK(kind IN ('email','phone')),
 encrypted_value BYTEA NOT NULL, lookup_hash TEXT UNIQUE NOT NULL, verified_at TIMESTAMPTZ,
 PRIMARY KEY(user_id,kind)
);
CREATE TABLE user_roles (
 user_id TEXT REFERENCES users, role TEXT CHECK(role IN ('buyer','seller','moderator','admin','superadmin')),
 PRIMARY KEY(user_id,role)
);
CREATE TABLE seller_verifications (
 user_id TEXT PRIMARY KEY REFERENCES users, status TEXT NOT NULL CHECK(status IN ('pending','verified','rejected')),
 provider_reference TEXT UNIQUE
);
CREATE TABLE sessions (
 digest TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users, expires BIGINT NOT NULL
);
CREATE TABLE stores (id TEXT PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES users, name TEXT UNIQUE NOT NULL);
CREATE INDEX stores_owner ON stores(owner_id);
CREATE TABLE store_members (
 store_id TEXT REFERENCES stores, user_id TEXT REFERENCES users,
 role TEXT NOT NULL CHECK(role IN ('viewer','manager')), PRIMARY KEY(store_id,user_id)
);
CREATE TABLE categories (
 id TEXT PRIMARY KEY, name TEXT NOT NULL, parent_id TEXT REFERENCES categories, CHECK(parent_id <> id)
);
CREATE TABLE products (
 id TEXT PRIMARY KEY, category_id TEXT NOT NULL REFERENCES categories, title TEXT NOT NULL,
 details TEXT NOT NULL, barcode TEXT UNIQUE, illustration TEXT
);
CREATE INDEX products_category ON products(category_id);
CREATE TABLE offers (
 id TEXT PRIMARY KEY, product_id TEXT NOT NULL REFERENCES products, store_id TEXT NOT NULL REFERENCES stores,
 sku TEXT NOT NULL, price BIGINT NOT NULL CHECK(price>0), currency CHAR(3) NOT NULL DEFAULT 'TJS',
 active BOOLEAN NOT NULL DEFAULT FALSE, UNIQUE(store_id,sku), UNIQUE(store_id,id)
);
CREATE INDEX offers_product ON offers(product_id,active,price);
CREATE TABLE warehouses (
 id TEXT PRIMARY KEY, store_id TEXT NOT NULL REFERENCES stores, name TEXT NOT NULL,
 UNIQUE(store_id,id), UNIQUE(store_id,name)
);
CREATE TABLE stock_levels (
 store_id TEXT NOT NULL, warehouse_id TEXT NOT NULL, offer_id TEXT NOT NULL,
 on_hand INTEGER NOT NULL CHECK(on_hand>=0), reserved INTEGER NOT NULL DEFAULT 0 CHECK(reserved BETWEEN 0 AND on_hand),
 PRIMARY KEY(warehouse_id,offer_id),
 FOREIGN KEY(store_id,warehouse_id) REFERENCES warehouses(store_id,id),
 FOREIGN KEY(store_id,offer_id) REFERENCES offers(store_id,id)
);
CREATE INDEX stock_offer ON stock_levels(offer_id);
CREATE TABLE reservations (
 id TEXT PRIMARY KEY, buyer_id TEXT NOT NULL REFERENCES users, request_key TEXT NOT NULL,
 warehouse_id TEXT NOT NULL, offer_id TEXT NOT NULL, quantity INTEGER NOT NULL CHECK(quantity>0),
 unit_price BIGINT NOT NULL CHECK(unit_price>0), currency CHAR(3) NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('held','released','expired')),
 expires BIGINT NOT NULL, UNIQUE(buyer_id,request_key),
 FOREIGN KEY(warehouse_id,offer_id) REFERENCES stock_levels(warehouse_id,offer_id)
);
CREATE INDEX reservations_expiry ON reservations(status,expires);
CREATE TABLE stock_movements (
 id TEXT PRIMARY KEY, actor TEXT NOT NULL REFERENCES users, warehouse_id TEXT NOT NULL, offer_id TEXT NOT NULL,
 delta INTEGER NOT NULL CHECK(delta<>0), created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(warehouse_id,offer_id) REFERENCES stock_levels(warehouse_id,offer_id)
);
CREATE TABLE audit_events (
 id TEXT PRIMARY KEY, actor TEXT REFERENCES users, action TEXT NOT NULL, subject TEXT NOT NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
