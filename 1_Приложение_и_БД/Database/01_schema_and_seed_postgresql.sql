-- ============================================================================
-- Программная система «Сборка компьютеров» (RU.TUSUR.2442009-01)
-- Скрипт создания схемы БД PostgreSQL (12 таблиц, 3НФ) и начального заполнения
-- Студент: Кириченко Д.Ю., гр. 424-1, каф. АОИ ТУСУР
-- ============================================================================

DROP TABLE IF EXISTS report CASCADE;
DROP TABLE IF EXISTS report_type CASCADE;
DROP TABLE IF EXISTS order_position CASCADE;
DROP TABLE IF EXISTS "order" CASCADE;
DROP TABLE IF EXISTS order_status CASCADE;
DROP TABLE IF EXISTS employee CASCADE;
DROP TABLE IF EXISTS role_employee CASCADE;
DROP TABLE IF EXISTS customer CASCADE;
DROP TABLE IF EXISTS component_category CASCADE;
DROP TABLE IF EXISTS component CASCADE;
DROP TABLE IF EXISTS manufacturer CASCADE;
DROP TABLE IF EXISTS category CASCADE;

-- 1. Категории комплектующих (справочник)
CREATE TABLE category (
    id_category SERIAL PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE,
    description TEXT
);

-- 2. Производители комплектующих (справочник)
CREATE TABLE manufacturer (
    id_manufacturer SERIAL PRIMARY KEY,
    name            TEXT NOT NULL UNIQUE,
    description     TEXT
);

-- 3. Комплектующие
CREATE TABLE component (
    id_component    SERIAL PRIMARY KEY,
    name            TEXT NOT NULL,
    article         TEXT NOT NULL UNIQUE,
    price           INTEGER NOT NULL CHECK (price >= 0),
    stock_quantity  INTEGER NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    characteristics TEXT,
    id_manufacturer INTEGER NOT NULL REFERENCES manufacturer(id_manufacturer)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

-- 4. Связь комплектующих и категорий (M:N)
CREATE TABLE component_category (
    component_id INTEGER NOT NULL REFERENCES component(id_component)
        ON UPDATE CASCADE ON DELETE CASCADE,
    category_id  INTEGER NOT NULL REFERENCES category(id_category)
        ON UPDATE CASCADE ON DELETE CASCADE,
    PRIMARY KEY (component_id, category_id)
);

-- 5. Клиенты
CREATE TABLE customer (
    id_customer SERIAL PRIMARY KEY,
    last_name   TEXT NOT NULL,
    first_name  TEXT NOT NULL,
    middle_name TEXT,
    birth_date  DATE NOT NULL,
    phone       VARCHAR(20) NOT NULL,
    email       TEXT NOT NULL UNIQUE,
    password    TEXT NOT NULL
);

-- 6. Роли сотрудников
CREATE TABLE role_employee (
    id_role SERIAL PRIMARY KEY,
    name    TEXT NOT NULL UNIQUE
);

-- 7. Сотрудники (администраторы и мастера-сборщики)
CREATE TABLE employee (
    id_employee    SERIAL PRIMARY KEY,
    last_name      TEXT NOT NULL,
    first_name     TEXT NOT NULL,
    middle_name    TEXT,
    specialization TEXT,
    phone          VARCHAR(20) NOT NULL,
    email          TEXT NOT NULL UNIQUE,
    password       TEXT NOT NULL,
    role_id        INTEGER NOT NULL REFERENCES role_employee(id_role)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

-- 8. Статусы заказов на сборку
CREATE TABLE order_status (
    id_order_status SERIAL PRIMARY KEY,
    name            TEXT NOT NULL UNIQUE
);

-- 9. Заказы на сборку ПК
CREATE TABLE "order" (
    id_order        SERIAL PRIMARY KEY,
    order_number    TEXT NOT NULL UNIQUE,
    date            DATE NOT NULL DEFAULT CURRENT_DATE,
    ready_date      DATE,
    amount          INTEGER NOT NULL DEFAULT 0 CHECK (amount >= 0),
    customer_id     INTEGER NOT NULL REFERENCES customer(id_customer)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    employee_id     INTEGER REFERENCES employee(id_employee)
        ON UPDATE CASCADE ON DELETE SET NULL,
    order_status_id INTEGER NOT NULL REFERENCES order_status(id_order_status)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    started_at      TIMESTAMP,
    finished_at     TIMESTAMP,
    master_comment  TEXT
);

-- 10. Позиции заказа (состав сборки)
CREATE TABLE order_position (
    id_position  SERIAL PRIMARY KEY,
    quantity     INTEGER NOT NULL CHECK (quantity > 0),
    price        INTEGER NOT NULL CHECK (price >= 0),
    component_id INTEGER NOT NULL REFERENCES component(id_component)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    order_id     INTEGER NOT NULL REFERENCES "order"(id_order)
        ON UPDATE CASCADE ON DELETE CASCADE
);

-- 11. Типы отчётов
CREATE TABLE report_type (
    id_report_type SERIAL PRIMARY KEY,
    name           TEXT NOT NULL UNIQUE
);

-- 12. Сформированные отчёты
CREATE TABLE report (
    id_report      SERIAL PRIMARY KEY,
    report_type_id INTEGER NOT NULL REFERENCES report_type(id_report_type)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    creation_date  DATE NOT NULL DEFAULT CURRENT_DATE,
    employee_id    INTEGER NOT NULL REFERENCES employee(id_employee)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

-- Индексы для ускорения выборок и поиска
CREATE INDEX idx_component_manufacturer ON component(id_manufacturer);
CREATE INDEX idx_component_article ON component(article);
CREATE INDEX idx_order_customer ON "order"(customer_id);
CREATE INDEX idx_order_employee ON "order"(employee_id);
CREATE INDEX idx_order_status ON "order"(order_status_id);
CREATE INDEX idx_order_date ON "order"(date);
CREATE INDEX idx_order_position_order ON order_position(order_id);
CREATE INDEX idx_order_position_component ON order_position(component_id);
CREATE INDEX idx_report_employee ON report(employee_id);

-- ============================================================================
-- НАЧАЛЬНОЕ ЗАПОЛНЕНИЕ СПРАВОЧНИКОВ И ТЕСТОВЫХ ДАННЫХ
-- ============================================================================

-- 8 базовых категорий комплектующих (ТЗ п. 5.2.1.2 б.1)
INSERT INTO category (id_category, name, description) VALUES
(1, 'Процессор', 'Центральные процессоры для настольных ПК (Socket AM5, LGA1700)'),
(2, 'Материнская плата', 'Системные платы различных форм-факторов и сокетов'),
(3, 'Видеокарта', 'Дискретные графические ускорители для игр и рабочих станций'),
(4, 'ОЗУ', 'Модули оперативной памяти DDR4 / DDR5'),
(5, 'Накопитель', 'Твердотельные накопители NVMe M.2 и SATA SSD'),
(6, 'Блок питания', 'Источники питания стандарта ATX с сертификацией 80 PLUS'),
(7, 'Корпус', 'Системные корпуса Mid-Tower / Full-Tower с вентиляцией'),
(8, 'Охлаждение', 'Башенные воздушные кулеры и системы жидкостного охлаждения');

-- Производители
INSERT INTO manufacturer (id_manufacturer, name, description) VALUES
(1, 'AMD', 'Производитель процессоров Ryzen и видеокарт Radeon'),
(2, 'Intel', 'Производитель процессоров Core и чипсетов'),
(3, 'ASUS', 'Производитель материнских плат, видеокарт и систем охлаждения'),
(4, 'MSI', 'Производитель материнских плат, видеокарт и блоков питания'),
(5, 'Gigabyte', 'Производитель материнских плат и графических карт'),
(6, 'Kingston', 'Производитель модулей оперативной памяти FURY и SSD'),
(7, 'Samsung', 'Производитель высокоскоростных NVMe SSD накопителей'),
(8, 'be quiet!', 'Производитель тихих блоков питания, корпусов и кулеров'),
(9, 'DeepCool', 'Производитель систем охлаждения, корпусов и БП');

-- Комплектующие (18 позиций, охватывающих все 8 категорий и 2 сокета AM5 / LGA1700)
INSERT INTO component (id_component, name, article, price, stock_quantity, characteristics, id_manufacturer) VALUES
(1,  'AMD Ryzen 5 7500F',                'CPU-AM5-7500F',  16990, 12, 'Socket AM5 | 6 ядер / 12 потоков | 3.7-5.0 ГГц | TDP 65 Вт', 1),
(2,  'AMD Ryzen 7 7700X',                'CPU-AM5-7700X',  28990,  8, 'Socket AM5 | 8 ядер / 16 потоков | 4.5-5.4 ГГц | TDP 105 Вт', 1),
(3,  'Intel Core i5-14400F',             'CPU-1700-14400', 18490, 10, 'Socket LGA1700 | 10 ядер / 16 потоков | 2.5-4.7 ГГц | TDP 65 Вт', 2),
(4,  'Intel Core i7-14700K',             'CPU-1700-14700', 38990,  6, 'Socket LGA1700 | 20 ядер / 28 потоков | 3.4-5.6 ГГц | TDP 125 Вт', 2),
(5,  'ASUS TUF GAMING B650-PLUS WIFI',   'MB-AM5-B650',    21490,  9, 'Socket AM5 | ATX | Чипсет B650 | DDR5 | 3x M.2', 3),
(6,  'MSI PRO B650M-P',                  'MB-AM5-B650M',   13990, 11, 'Socket AM5 | Micro-ATX | Чипсет B650 | DDR5 | 2x M.2', 4),
(7,  'MSI PRO B760M-A WIFI DDR5',        'MB-1700-B760',   16990,  9, 'Socket LGA1700 | Micro-ATX | Чипсет B760 | DDR5 | 2x M.2', 4),
(8,  'Gigabyte Z790 AORUS ELITE AX',     'MB-1700-Z790',   25990,  5, 'Socket LGA1700 | ATX | Чипсет Z790 | DDR5 | 4x M.2', 5),
(9,  'ASUS Dual GeForce RTX 4060 8GB',   'GPU-RTX4060',    35990, 14, '8 ГБ GDDR6 | 128 бит | PCI-E 4.0 | Рекомендуемый БП 550 Вт', 3),
(10, 'Gigabyte GeForce RTX 4070 SUPER',  'GPU-RTX4070S',   69990,  7, '12 ГБ GDDR6X | 192 бит | PCI-E 4.0 | Рекомендуемый БП 700 Вт', 5),
(11, 'Kingston FURY Beast 32GB DDR5',    'RAM-DDR5-32G',   11990, 20, '2x16 ГБ DDR5 | 6000 МГц | CL36 | XMP / EXPO', 6),
(12, 'Kingston FURY Renegade 64GB DDR5', 'RAM-DDR5-64G',   23490,  8, '2x32 ГБ DDR5 | 6400 МГц | CL32 | XMP / EXPO', 6),
(13, 'Samsung 980 PRO 1TB NVMe M.2',     'SSD-980PRO-1T',  10490, 18, '1 ТБ | M.2 2280 | PCI-E 4.0 x4 | Чтение 7000 МБ/с', 7),
(14, 'Samsung 990 PRO 2TB NVMe M.2',     'SSD-990PRO-2T',  18990, 10, '2 ТБ | M.2 2280 | PCI-E 4.0 x4 | Чтение 7450 МБ/с', 7),
(15, 'be quiet! System Power 10 750W',   'PSU-BQ-750W',     8990, 15, '750 Вт | 80 PLUS Bronze | ATX | Активный PFC', 8),
(16, 'MSI MAG A850GL PCIE5 850W',        'PSU-MSI-850W',   13490, 10, '850 Вт | 80 PLUS Gold | Модульный | ATX 3.0 / PCIe 5.0', 4),
(17, 'DeepCool CC560 Mesh Black',        'CASE-DC-CC560',   6490, 14, 'Mid-Tower | ATX / mATX | 4 вентилятора 120 мм | Закалённое стекло', 9),
(18, 'DeepCool AK620 Dual Tower',        'COOL-DC-AK620',   5990, 16, 'Socket AM5 / LGA1700 | TDP до 260 Вт | 2x120 мм | 6 тепловых трубок', 9);

-- Привязка комплектующих к категориям
INSERT INTO component_category (component_id, category_id) VALUES
(1, 1), (2, 1), (3, 1), (4, 1),
(5, 2), (6, 2), (7, 2), (8, 2),
(9, 3), (10, 3),
(11, 4), (12, 4),
(13, 5), (14, 5),
(15, 6), (16, 6),
(17, 7),
(18, 8);

-- Роли сотрудников
INSERT INTO role_employee (id_role, name) VALUES
(1, 'Администратор'),
(2, 'Мастер-сборщик');

-- Сотрудники (пароли хранятся в хеше SHA-256; в комментариях указаны тестовые пароли)
-- admin123 -> 240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9
-- master123 -> c17830639923d13c3737523057489662d13d95055f06e6781f020b4f26646159
INSERT INTO employee (id_employee, last_name, first_name, middle_name, specialization, phone, email, password, role_id) VALUES
(1, 'Кириченко', 'Дмитрий',  'Юрьевич',     'Администрирование и контроль заказов', '+7-913-801-10-01', 'admin@pcbuilder.ru',   '240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9', 1),
(2, 'Соколов',   'Артём',    'Викторович',  'Игровые сборки и СЖО',               '+7-913-802-20-02', 'master1@pcbuilder.ru', 'c17830639923d13c3737523057489662d13d95055f06e6781f020b4f26646159', 2),
(3, 'Волков',    'Максим',   'Сергеевич',   'Рабочие станции и стресс-тестирование','+7-913-803-30-03', 'master2@pcbuilder.ru', 'c17830639923d13c3737523057489662d13d95055f06e6781f020b4f26646159', 2),
(4, 'Морозов',   'Илья',     'Андреевич',   'Офисные и компактные сборки mATX',   '+7-913-804-40-04', 'master3@pcbuilder.ru', 'c17830639923d13c3737523057489662d13d95055f06e6781f020b4f26646159', 2);

-- Клиенты (пароль client123 -> 186474c1f2c2f735a54c2cf82ee8e87f2a5cd30940e280029363fecedfc5328c)
INSERT INTO customer (id_customer, last_name, first_name, middle_name, birth_date, phone, email, password) VALUES
(1, 'Громов',  'Егор',      'Андреевич',   '1998-05-14', '+7-923-410-11-22', 'client@pcbuilder.ru', '186474c1f2c2f735a54c2cf82ee8e87f2a5cd30940e280029363fecedfc5328c'),
(2, 'Белова',  'Дарья',     'Сергеевна',   '2001-09-23', '+7-923-420-33-44', 'belova@mail.ru',      '186474c1f2c2f735a54c2cf82ee8e87f2a5cd30940e280029363fecedfc5328c'),
(3, 'Орлов',   'Денис',     'Максимович',  '1995-11-02', '+7-923-430-55-66', 'orlov.d@yandex.ru',   '186474c1f2c2f735a54c2cf82ee8e87f2a5cd30940e280029363fecedfc5328c'),
(4, 'Зайцев',  'Владислав', 'Игоревич',    '2003-02-19', '+7-923-440-77-88', 'zaytsev@gmail.com',   '186474c1f2c2f735a54c2cf82ee8e87f2a5cd30940e280029363fecedfc5328c');

-- 5 статусов заказов (строго по ТЗ п. 5.2.1.2 б.3)
INSERT INTO order_status (id_order_status, name) VALUES
(1, 'Принят'),
(2, 'В сборке'),
(3, 'Тестирование'),
(4, 'Готов'),
(5, 'Выдан');

-- Заказы на сборку ПК
INSERT INTO "order" (id_order, order_number, date, ready_date, amount, customer_id, employee_id, order_status_id, started_at, finished_at, master_comment) VALUES
(1, 'PC-2026-0001', '2026-12-01', '2026-12-03', 100920, 1, 2, 5, '2026-12-01 11:00:00', '2026-12-02 16:30:00', 'Сборка и стресс-тест OCCT (2 часа) пройдены успешно. Кабель-менеджмент выполнен.'),
(2, 'PC-2026-0002', '2026-12-05', '2026-12-07', 173920, 2, 3, 4, '2026-12-05 14:00:00', '2026-12-07 12:15:00', 'Установлен профиль XMP 6000 МГц, температуры CPU под нагрузкой до 74 C.'),
(3, 'PC-2026-0003', '2026-12-10', NULL,         105420, 3, 2, 3, '2026-12-11 09:30:00', NULL,                  'Идёт тестирование видеокарты в FurMark и проверка памяти MemTest86.'),
(4, 'PC-2026-0004', '2026-12-13', NULL,         197420, 4, 3, 2, '2026-12-14 10:00:00', NULL,                  'Выполняется установка материнской платы Z790 и системы охлаждения AK620.'),
(5, 'PC-2026-0005', '2026-12-15', NULL,         116920, 1, NULL, 1, NULL, NULL, 'Ожидает назначения мастера-сборщика.');

-- Состав заказов (order_position)
INSERT INTO order_position (quantity, price, component_id, order_id) VALUES
-- Заказ 1 (AM5 база: Ryzen 5 7500F + MSI B650M + RTX 4060 + 32GB + 1TB + 750W + CC560 + AK620 = 100920)
(1, 16990, 1, 1), (1, 13990, 6, 1), (1, 35990, 9, 1), (1, 11990, 11, 1),
(1, 10490, 13, 1), (1, 8990, 15, 1), (1, 6490, 17, 1), (1, 5990, 18, 1),
-- Заказ 2 (AM5 ТОП: Ryzen 7 7700X + ASUS B650 + RTX 4070S + 32GB + 2TB + 850W + CC560 + AK620 = 173920)
(1, 28990, 2, 2), (1, 21490, 5, 2), (1, 69990, 10, 2), (1, 11990, 11, 2),
(1, 18990, 14, 2), (1, 13490, 16, 2), (1, 6490, 17, 2), (1, 5990, 18, 2),
-- Заказ 3 (LGA1700 база: i5-14400F + MSI B760 + RTX 4060 + 32GB + 1TB + 750W + CC560 + AK620 = 105420)
(1, 18490, 3, 3), (1, 16990, 7, 3), (1, 35990, 9, 3), (1, 11990, 11, 3),
(1, 10490, 13, 3), (1, 8990, 15, 3), (1, 6490, 17, 3), (1, 5990, 18, 3),
-- Заказ 4 (LGA1700 рабочая станция: i7-14700K + Z790 + RTX 4070S + 64GB + 2TB + 850W + CC560 + AK620 = 197420)
(1, 38990, 4, 4), (1, 25990, 8, 4), (1, 69990, 10, 4), (1, 23490, 12, 4),
(1, 18990, 14, 4), (1, 13490, 16, 4), (1, 6490, 17, 4), (1, 5990, 18, 4),
-- Заказ 5 (AM5 средний: Ryzen 5 7500F + ASUS B650 + RTX 4060 + 32GB + 2TB + 750W + CC560 + AK620 = 116920)
(1, 16990, 1, 5), (1, 21490, 5, 5), (1, 35990, 9, 5), (1, 11990, 11, 5),
(1, 18990, 14, 5), (1, 8990, 15, 5), (1, 6490, 17, 5), (1, 5990, 18, 5);

-- Типы отчётов (ТЗ п. 5.2.1.2 в.3)
INSERT INTO report_type (id_report_type, name) VALUES
(1, 'Отчёт по продажам'),
(2, 'Отчёт по популярным конфигурациям'),
(3, 'Отчёт по загрузке мастеров');

-- Журнал сформированных отчётов
INSERT INTO report (id_report, report_type_id, creation_date, employee_id) VALUES
(1, 1, '2026-12-08', 1),
(2, 2, '2026-12-10', 1),
(3, 3, '2026-12-14', 1);

-- Синхронизация последовательностей SERIAL после ручной вставки идентификаторов
SELECT setval(pg_get_serial_sequence('category', 'id_category'), COALESCE(MAX(id_category), 1)) FROM category;
SELECT setval(pg_get_serial_sequence('manufacturer', 'id_manufacturer'), COALESCE(MAX(id_manufacturer), 1)) FROM manufacturer;
SELECT setval(pg_get_serial_sequence('component', 'id_component'), COALESCE(MAX(id_component), 1)) FROM component;
SELECT setval(pg_get_serial_sequence('customer', 'id_customer'), COALESCE(MAX(id_customer), 1)) FROM customer;
SELECT setval(pg_get_serial_sequence('role_employee', 'id_role'), COALESCE(MAX(id_role), 1)) FROM role_employee;
SELECT setval(pg_get_serial_sequence('employee', 'id_employee'), COALESCE(MAX(id_employee), 1)) FROM employee;
SELECT setval(pg_get_serial_sequence('order_status', 'id_order_status'), COALESCE(MAX(id_order_status), 1)) FROM order_status;
SELECT setval(pg_get_serial_sequence('"order"', 'id_order'), COALESCE(MAX(id_order), 1)) FROM "order";
SELECT setval(pg_get_serial_sequence('order_position', 'id_position'), COALESCE(MAX(id_position), 1)) FROM order_position;
SELECT setval(pg_get_serial_sequence('report_type', 'id_report_type'), COALESCE(MAX(id_report_type), 1)) FROM report_type;
SELECT setval(pg_get_serial_sequence('report', 'id_report'), COALESCE(MAX(id_report), 1)) FROM report;
