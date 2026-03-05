BEGIN TRANSACTION;
CREATE TABLE IF NOT EXISTS "cart" (
	"id"	INTEGER NOT NULL,
	"user_id"	INTEGER NOT NULL,
	"total_price"	FLOAT NOT NULL,
	"item_count"	INTEGER NOT NULL,
	PRIMARY KEY("id"),
	UNIQUE("user_id"),
	FOREIGN KEY("user_id") REFERENCES "user"("id")
);
CREATE TABLE IF NOT EXISTS "cartitem" (
	"id"	INTEGER NOT NULL,
	"cart_id"	INTEGER NOT NULL,
	"item_type"	VARCHAR NOT NULL,
	"item_id"	INTEGER NOT NULL,
	"quantity"	INTEGER NOT NULL,
	"price"	FLOAT NOT NULL,
	PRIMARY KEY("id"),
	FOREIGN KEY("cart_id") REFERENCES "cart"("id")
);
CREATE TABLE IF NOT EXISTS "computer" (
	"id"	INTEGER NOT NULL,
	"name"	VARCHAR NOT NULL,
	"description"	VARCHAR NOT NULL,
	"motherboard_id"	INTEGER,
	"processor_id"	INTEGER,
	"graphics_card_id"	INTEGER,
	"ram_size"	INTEGER NOT NULL,
	"storage_size"	INTEGER NOT NULL,
	"power_supply"	INTEGER NOT NULL,
	"case"	VARCHAR NOT NULL,
	"price"	FLOAT NOT NULL,
	"in_stock"	BOOLEAN NOT NULL,
	"stock_quantity"	INTEGER NOT NULL,
	"specifications"	VARCHAR NOT NULL,
	"image_url"	VARCHAR NOT NULL,
	PRIMARY KEY("id"),
	FOREIGN KEY("graphics_card_id") REFERENCES "graphicscard"("id"),
	FOREIGN KEY("motherboard_id") REFERENCES "motherboard"("id"),
	FOREIGN KEY("processor_id") REFERENCES "processor"("id")
);
CREATE TABLE IF NOT EXISTS "graphicscard" (
	"id"	INTEGER NOT NULL,
	"name"	VARCHAR NOT NULL,
	"brand"	VARCHAR NOT NULL,
	"memory_size"	INTEGER NOT NULL,
	"memory_type"	VARCHAR NOT NULL,
	"core_clock"	INTEGER NOT NULL,
	"boost_clock"	INTEGER NOT NULL,
	"power_consumption"	INTEGER NOT NULL,
	"length"	FLOAT NOT NULL,
	"price"	FLOAT NOT NULL,
	"in_stock"	BOOLEAN NOT NULL,
	"stock_quantity"	INTEGER NOT NULL,
	"specifications"	VARCHAR NOT NULL,
	"image_url"	VARCHAR NOT NULL,
	PRIMARY KEY("id")
);
CREATE TABLE IF NOT EXISTS "motherboard" (
	"id"	INTEGER NOT NULL,
	"name"	VARCHAR NOT NULL,
	"brand"	VARCHAR NOT NULL,
	"chipset"	VARCHAR NOT NULL,
	"socket"	VARCHAR NOT NULL,
	"form_factor"	VARCHAR NOT NULL,
	"memory_slots"	INTEGER NOT NULL,
	"max_memory"	INTEGER NOT NULL,
	"price"	FLOAT NOT NULL,
	"in_stock"	BOOLEAN NOT NULL,
	"stock_quantity"	INTEGER NOT NULL,
	"specifications"	VARCHAR NOT NULL,
	"image_url"	VARCHAR NOT NULL,
	PRIMARY KEY("id")
);
CREATE TABLE IF NOT EXISTS "processor" (
	"id"	INTEGER NOT NULL,
	"name"	VARCHAR NOT NULL,
	"brand"	VARCHAR NOT NULL,
	"socket"	VARCHAR NOT NULL,
	"cores"	INTEGER NOT NULL,
	"threads"	INTEGER NOT NULL,
	"base_clock"	FLOAT NOT NULL,
	"boost_clock"	FLOAT NOT NULL,
	"cache"	INTEGER NOT NULL,
	"tdp"	INTEGER NOT NULL,
	"price"	FLOAT NOT NULL,
	"in_stock"	BOOLEAN NOT NULL,
	"stock_quantity"	INTEGER NOT NULL,
	"specifications"	VARCHAR NOT NULL,
	"image_url"	VARCHAR NOT NULL,
	PRIMARY KEY("id")
);
CREATE TABLE IF NOT EXISTS "user" (
	"id"	INTEGER NOT NULL,
	"email"	VARCHAR NOT NULL,
	"username"	VARCHAR NOT NULL,
	"full_name"	VARCHAR NOT NULL,
	"password"	VARCHAR NOT NULL,
	"is_active"	BOOLEAN NOT NULL,
	"is_admin"	BOOLEAN NOT NULL,
	PRIMARY KEY("id")
);
INSERT INTO "cart" VALUES (1,1,0.0,0);
INSERT INTO "cart" VALUES (2,3,16000.0,2);
INSERT INTO "cartitem" VALUES (2,2,'processor',1,2,16000.0);
INSERT INTO "graphicscard" VALUES (1,'string','string',0,'string',0,0,0,0.0,0.0,1,0,'{"additionalProp1": {}}','string');
INSERT INTO "motherboard" VALUES (1,'string','string','string','string','string',0,0,0.0,1,0,'{"additionalProp1": {}}','string');
INSERT INTO "processor" VALUES (1,'Ryzen 5 3600','AMD','AM4',4,8,0.0,0.0,3,60,8000.0,1,3,'{"Architecture": "Zen 2"}','https://static.nix.ru/images/amd-ryzen-5-3600-4271593159.jpg?good_id=427159&width=draft&height=draft&view_id=3159');
INSERT INTO "user" VALUES (1,'catgamer@inbox.ru','ruslan','islamov','pass',1,0);
INSERT INTO "user" VALUES (2,'ruuslazxc@gmail.com','JustLunatich','Руслан Исламов','pass123',1,0);
INSERT INTO "user" VALUES (3,'kto-to@inbox.ru','newnew','Вася-сася','Pa$$w0rd',1,0);
CREATE INDEX IF NOT EXISTS "ix_computer_name" ON "computer" (
	"name"
);
CREATE INDEX IF NOT EXISTS "ix_graphicscard_name" ON "graphicscard" (
	"name"
);
CREATE INDEX IF NOT EXISTS "ix_motherboard_name" ON "motherboard" (
	"name"
);
CREATE INDEX IF NOT EXISTS "ix_processor_name" ON "processor" (
	"name"
);
CREATE UNIQUE INDEX IF NOT EXISTS "ix_user_email" ON "user" (
	"email"
);
COMMIT;
