-- ============================================================================
-- Программная система «Сборка компьютеров» (RU.TUSUR.2442009-01)
-- Основные SQL-запросы PostgreSQL для ключевых бизнес-операций (ТЗ п. 5.2.1.2)
-- ============================================================================

-- 1. Аутентификация сотрудника с определением роли (Администратор / Мастер-сборщик)
SELECT e.id_employee, e.last_name, e.first_name, e.middle_name,
       e.specialization, e.email, r.name AS role_name
FROM employee e
JOIN role_employee r ON r.id_role = e.role_id
WHERE LOWER(e.email) = LOWER('admin@pcbuilder.ru')
  AND e.password = '240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9';

-- 2. Получение каталога комплектующих по категории с производителем и остатками
SELECT c.id_component, c.article, c.name, m.name AS manufacturer,
       cat.name AS category, c.price, c.stock_quantity, c.characteristics
FROM component c
JOIN manufacturer m ON m.id_manufacturer = c.id_manufacturer
JOIN component_category cc ON cc.component_id = c.id_component
JOIN category cat ON cat.id_category = cc.category_id
WHERE cat.name = 'Материнская плата'
  AND c.stock_quantity > 0
ORDER BY c.price ASC;

-- 3. Проверка совместимости материнских плат с выбранным сокетом процессора (например, Socket AM5)
SELECT c.id_component, c.name, c.price, c.characteristics
FROM component c
JOIN component_category cc ON cc.component_id = c.id_component
JOIN category cat ON cat.id_category = cc.category_id
WHERE cat.name = 'Материнская плата'
  AND c.characteristics ILIKE '%Socket AM5%'
  AND c.stock_quantity > 0;

-- 4. Транзакционное оформление заказа на сборку ПК со списанием остатков
BEGIN;
    INSERT INTO "order" (order_number, date, amount, customer_id, order_status_id)
    VALUES ('PC-2026-0006', CURRENT_DATE, 100920, 1, 1);

    -- Пример добавления позиции и списания остатка со склада
    INSERT INTO order_position (quantity, price, component_id, order_id)
    SELECT 1, price, id_component, (SELECT id_order FROM "order" WHERE order_number = 'PC-2026-0006')
    FROM component WHERE id_component = 1;

    UPDATE component
    SET stock_quantity = stock_quantity - 1
    WHERE id_component = 1 AND stock_quantity >= 1;
COMMIT;

-- 5. Просмотр заказов, назначенных конкретному мастеру-сборщику
SELECT o.order_number, o.date, os.name AS status_name, o.amount,
       cu.last_name || ' ' || cu.first_name AS customer_name,
       o.started_at, o.finished_at, o.master_comment
FROM "order" o
JOIN order_status os ON os.id_order_status = o.order_status_id
JOIN customer cu ON cu.id_customer = o.customer_id
WHERE o.employee_id = 2
ORDER BY o.date DESC;

-- 6. Аналитический отчёт № 1: Отчёт по продажам по статусам заказов
SELECT os.name AS order_status,
       COUNT(o.id_order) AS orders_count,
       COALESCE(SUM(o.amount), 0) AS total_revenue,
       COALESCE(ROUND(AVG(o.amount)), 0) AS avg_check
FROM order_status os
LEFT JOIN "order" o ON o.order_status_id = os.id_order_status
GROUP BY os.id_order_status, os.name
ORDER BY os.id_order_status;

-- 7. Аналитический отчёт № 2: Популярные комплектующие в конфигурациях
SELECT c.article, c.name AS component_name, cat.name AS category_name,
       SUM(op.quantity) AS total_used,
       SUM(op.quantity * op.price) AS total_sales
FROM order_position op
JOIN component c ON c.id_component = op.component_id
JOIN component_category cc ON cc.component_id = c.id_component
JOIN category cat ON cat.id_category = cc.category_id
GROUP BY c.id_component, c.article, c.name, cat.name
ORDER BY total_used DESC, total_sales DESC;

-- 8. Аналитический отчёт № 3: Загрузка мастеров-сборщиков
SELECT e.last_name || ' ' || e.first_name AS master_name,
       e.specialization,
       COUNT(o.id_order) AS assigned_orders,
       COUNT(o.id_order) FILTER (WHERE os.name IN ('Готов', 'Выдан')) AS completed_orders,
       COUNT(o.id_order) FILTER (WHERE os.name IN ('В сборке', 'Тестирование')) AS in_progress_orders,
       COALESCE(SUM(o.amount), 0) AS total_orders_sum
FROM employee e
JOIN role_employee r ON r.id_role = e.role_id
LEFT JOIN "order" o ON o.employee_id = e.id_employee
LEFT JOIN order_status os ON os.id_order_status = o.order_status_id
WHERE r.name = 'Мастер-сборщик'
GROUP BY e.id_employee, e.last_name, e.first_name, e.specialization
ORDER BY assigned_orders DESC;
