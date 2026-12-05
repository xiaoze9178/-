-- Generated from shop/models.py. Create and select your own utf8mb4 database first.

-- This script creates tables only; it does not drop or clear any data.


CREATE TABLE products (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(100) NOT NULL, 
	subtitle VARCHAR(160) NOT NULL, 
	description TEXT NOT NULL, 
	category VARCHAR(30) NOT NULL, 
	price_cents INTEGER NOT NULL, 
	stock INTEGER NOT NULL, 
	image VARCHAR(120) NOT NULL, 
	tag VARCHAR(20) NOT NULL, 
	active BOOL NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	PRIMARY KEY (id)
)

;


CREATE TABLE users (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	email VARCHAR(190) NOT NULL, 
	name VARCHAR(40) NOT NULL, 
	password_hash VARCHAR(256) NOT NULL, 
	`role` VARCHAR(16) NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (email)
)

;


CREATE TABLE cart_items (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id, product_id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
)

;

CREATE INDEX ix_cart_items_user_id ON cart_items (user_id);


CREATE TABLE orders (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	number VARCHAR(40) NOT NULL, 
	user_id INTEGER NOT NULL, 
	request_key VARCHAR(80) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	total_cents INTEGER NOT NULL, 
	recipient VARCHAR(40) NOT NULL, 
	phone VARCHAR(24) NOT NULL, 
	address VARCHAR(300) NOT NULL, 
	email VARCHAR(190) NOT NULL, 
	tracking VARCHAR(100) NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	paid_at VARCHAR(24), 
	shipped_at VARCHAR(24), 
	PRIMARY KEY (id), 
	UNIQUE (user_id, request_key), 
	UNIQUE (number), 
	FOREIGN KEY(user_id) REFERENCES users (id)
)

;

CREATE INDEX ix_orders_user_id ON orders (user_id);


CREATE TABLE notifications (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	kind VARCHAR(20) NOT NULL, 
	recipient VARCHAR(190) NOT NULL, 
	subject VARCHAR(160) NOT NULL, 
	body TEXT NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	error VARCHAR(300) NOT NULL, 
	created_at VARCHAR(24) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (order_id, kind), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
)

;

CREATE INDEX ix_notifications_user_id ON notifications (user_id);

CREATE INDEX ix_notifications_order_id ON notifications (order_id);


CREATE TABLE order_items (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	order_id INTEGER NOT NULL, 
	product_id INTEGER NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	price_cents INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	image VARCHAR(120) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(order_id) REFERENCES orders (id), 
	FOREIGN KEY(product_id) REFERENCES products (id)
)

;

CREATE INDEX ix_order_items_order_id ON order_items (order_id);
