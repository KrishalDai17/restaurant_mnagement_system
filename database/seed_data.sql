-- Sample Seed Data for Restaurant Management System
-- Run after database_schema.sql to populate demo data
-- Password for all demo users: "Password123!" (bcrypt hashed below)

-- =====================================================
-- BRANCH
-- =====================================================

INSERT INTO branches (id, name, location, phone_number, is_active)
VALUES (
    '11111111-1111-1111-1111-111111111111',
    'Kathmandu Durbar Branch',
    'Basantapur, Kathmandu, Nepal',
    '+977-1-4123456',
    true
);

-- =====================================================
-- USERS (password_hash is bcrypt of "Password123!")
-- =====================================================

-- Super Admin
INSERT INTO users (id, username, email, password_hash, first_name, last_name, role_id, is_active)
SELECT
    '22222222-2222-2222-2222-222222222221',
    'admin',
    'admin@restaurant.com',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/lewd0H/jdLZqQq8Vy',
    'Ram',
    'Sharma',
    id,
    true
FROM roles WHERE name = 'super_admin';

-- Manager
INSERT INTO users (id, username, email, password_hash, first_name, last_name, role_id, is_active)
SELECT
    '22222222-2222-2222-2222-222222222222',
    'manager1',
    'manager@restaurant.com',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/lewd0H/jdLZqQq8Vy',
    'Sita',
    'Gurung',
    id,
    true
FROM roles WHERE name = 'manager';

-- Waiters
INSERT INTO users (id, username, email, password_hash, first_name, last_name, role_id, is_active)
SELECT
    '22222222-2222-2222-2222-222222222223',
    'waiter1',
    'waiter1@restaurant.com',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/lewd0H/jdLZqQq8Vy',
    'Hari',
    'Tamang',
    id,
    true
FROM roles WHERE name = 'waiter';

INSERT INTO users (id, username, email, password_hash, first_name, last_name, role_id, is_active)
SELECT
    '22222222-2222-2222-2222-222222222224',
    'waiter2',
    'waiter2@restaurant.com',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/lewd0H/jdLZqQq8Vy',
    'Gita',
    'Rai',
    id,
    true
FROM roles WHERE name = 'waiter';

-- Kitchen Staff
INSERT INTO users (id, username, email, password_hash, first_name, last_name, role_id, is_active)
SELECT
    '22222222-2222-2222-2222-222222222225',
    'chef1',
    'chef1@restaurant.com',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/lewd0H/jdLZqQq8Vy',
    'Bikash',
    'Magar',
    id,
    true
FROM roles WHERE name = 'kitchen';

-- Cashier
INSERT INTO users (id, username, email, password_hash, first_name, last_name, role_id, is_active)
SELECT
    '22222222-2222-2222-2222-222222222226',
    'cashier1',
    'cashier1@restaurant.com',
    '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/lewd0H/jdLZqQq8Vy',
    'Anita',
    'Shrestha',
    id,
    true
FROM roles WHERE name = 'cashier';

-- =====================================================
-- TABLES
-- =====================================================

INSERT INTO tables (branch_id, table_number, capacity, status, assigned_waiter_id) VALUES
('11111111-1111-1111-1111-111111111111', 1, 2, 'available', '22222222-2222-2222-2222-222222222223'),
('11111111-1111-1111-1111-111111111111', 2, 4, 'available', '22222222-2222-2222-2222-222222222223'),
('11111111-1111-1111-1111-111111111111', 3, 4, 'available', '22222222-2222-2222-2222-222222222224'),
('11111111-1111-1111-1111-111111111111', 4, 6, 'available', '22222222-2222-2222-2222-222222222224'),
('11111111-1111-1111-1111-111111111111', 5, 2, 'available', '22222222-2222-2222-2222-222222222223'),
('11111111-1111-1111-1111-111111111111', 6, 8, 'available', '22222222-2222-2222-2222-222222222224'),
('11111111-1111-1111-1111-111111111111', 7, 4, 'reserved', NULL),
('11111111-1111-1111-1111-111111111111', 8, 2, 'available', '22222222-2222-2222-2222-222222222223');

-- =====================================================
-- MENU CATEGORIES
-- =====================================================

INSERT INTO menu_categories (id, name, description, display_order, is_active) VALUES
('33333333-3333-3333-3333-333333333331', 'Momo & Dumplings', 'Steamed and fried dumplings', 1, true),
('33333333-3333-3333-3333-333333333332', 'Noodles', 'Chowmein and noodle dishes', 2, true),
('33333333-3333-3333-3333-333333333333', 'Rice Dishes', 'Fried rice and biryani', 3, true),
('33333333-3333-3333-3333-333333333334', 'Beverages', 'Soft drinks, juices, tea', 4, true),
('33333333-3333-3333-3333-333333333335', 'Desserts', 'Sweet treats', 5, true);

-- =====================================================
-- MENU ITEMS
-- =====================================================

INSERT INTO menu_items (id, branch_id, category_id, name, description, price, cost_price, is_available, preparation_time_minutes, created_by) VALUES
('44444444-4444-4444-4444-444444444441', '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333331', 'Chicken Momo', 'Steamed dumplings with chicken filling', 180.00, 80.00, true, 15, '22222222-2222-2222-2222-222222222221'),
('44444444-4444-4444-4444-444444444442', '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333331', 'Veg Momo', 'Steamed dumplings with vegetable filling', 150.00, 60.00, true, 12, '22222222-2222-2222-2222-222222222221'),
('44444444-4444-4444-4444-444444444443', '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333331', 'Fried Momo', 'Crispy fried chicken momo', 200.00, 90.00, true, 18, '22222222-2222-2222-2222-222222222221'),
('44444444-4444-4444-4444-444444444444', '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333332', 'Chowmein', 'Stir-fried noodles with vegetables', 200.00, 85.00, true, 12, '22222222-2222-2222-2222-222222222221'),
('44444444-4444-4444-4444-444444444445', '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333332', 'Thukpa', 'Tibetan noodle soup', 220.00, 95.00, true, 15, '22222222-2222-2222-2222-222222222221'),
('44444444-4444-4444-4444-444444444446', '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333333', 'Chicken Fried Rice', 'Fried rice with chicken', 220.00, 95.00, true, 14, '22222222-2222-2222-2222-222222222221'),
('44444444-4444-4444-4444-444444444447', '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333334', 'Coke', 'Coca-Cola 300ml', 80.00, 35.00, true, 2, '22222222-2222-2222-2222-222222222221'),
('44444444-4444-4444-4444-444444444448', '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333334', 'Masala Tea', 'Traditional Nepali spiced tea', 50.00, 15.00, true, 5, '22222222-2222-2222-2222-222222222221'),
('44444444-4444-4444-4444-444444444449', '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333335', 'Kheer', 'Rice pudding dessert', 120.00, 50.00, true, 10, '22222222-2222-2222-2222-222222222221');

-- =====================================================
-- INGREDIENTS
-- =====================================================

INSERT INTO ingredients (id, branch_id, name, unit, minimum_quantity, reorder_quantity) VALUES
('55555555-5555-5555-5555-555555555551', '11111111-1111-1111-1111-111111111111', 'Chicken', 'kg', 5.0, 20.0),
('55555555-5555-5555-5555-555555555552', '11111111-1111-1111-1111-111111111111', 'Flour', 'kg', 10.0, 50.0),
('55555555-5555-5555-5555-555555555553', '11111111-1111-1111-1111-111111111111', 'Cooking Oil', 'l', 5.0, 30.0),
('55555555-5555-5555-5555-555555555554', '11111111-1111-1111-1111-111111111111', 'Rice', 'kg', 10.0, 50.0),
('55555555-5555-5555-5555-555555555555', '11111111-1111-1111-1111-111111111111', 'Cabbage', 'kg', 2.0, 10.0),
('55555555-5555-5555-5555-555555555556', '11111111-1111-1111-1111-111111111111', 'Onion', 'kg', 3.0, 15.0),
('55555555-5555-5555-5555-555555555557', '11111111-1111-1111-1111-111111111111', 'Noodles', 'kg', 5.0, 25.0),
('55555555-5555-5555-5555-555555555558', '11111111-1111-1111-1111-111111111111', 'Milk', 'l', 3.0, 15.0);

-- =====================================================
-- INVENTORY (current stock levels - some intentionally low for demo)
-- =====================================================

INSERT INTO inventory (ingredient_id, branch_id, current_quantity) VALUES
('55555555-5555-5555-5555-555555555551', '11111111-1111-1111-1111-111111111111', 4.2),   -- LOW STOCK (below min 5kg)
('55555555-5555-5555-5555-555555555552', '11111111-1111-1111-1111-111111111111', 35.0),
('55555555-5555-5555-5555-555555555553', '11111111-1111-1111-1111-111111111111', 18.5),
('55555555-5555-5555-5555-555555555554', '11111111-1111-1111-1111-111111111111', 42.0),
('55555555-5555-5555-5555-555555555555', '11111111-1111-1111-1111-111111111111', 1.5),   -- LOW STOCK (below min 2kg)
('55555555-5555-5555-5555-555555555556', '11111111-1111-1111-1111-111111111111', 8.0),
('55555555-5555-5555-5555-555555555557', '11111111-1111-1111-1111-111111111111', 15.0),
('55555555-5555-5555-5555-555555555558', '11111111-1111-1111-1111-111111111111', 10.0);

-- =====================================================
-- RECIPES (ingredient mapping per menu item)
-- =====================================================

-- Chicken Momo: Chicken=200g, Flour=150g, Oil=20ml
INSERT INTO recipes (menu_item_id, ingredient_id, quantity) VALUES
('44444444-4444-4444-4444-444444444441', '55555555-5555-5555-5555-555555555551', 0.200),
('44444444-4444-4444-4444-444444444441', '55555555-5555-5555-5555-555555555552', 0.150),
('44444444-4444-4444-4444-444444444441', '55555555-5555-5555-5555-555555555553', 0.020);

-- Chowmein: Noodles=150g, Cabbage=50g, Onion=30g, Oil=15ml
INSERT INTO recipes (menu_item_id, ingredient_id, quantity) VALUES
('44444444-4444-4444-4444-444444444444', '55555555-5555-5555-5555-555555555557', 0.150),
('44444444-4444-4444-4444-444444444444', '55555555-5555-5555-5555-555555555555', 0.050),
('44444444-4444-4444-4444-444444444444', '55555555-5555-5555-5555-555555555556', 0.030),
('44444444-4444-4444-4444-444444444444', '55555555-5555-5555-5555-555555555553', 0.015);

-- Chicken Fried Rice: Rice=200g, Chicken=100g, Onion=20g, Oil=20ml
INSERT INTO recipes (menu_item_id, ingredient_id, quantity) VALUES
('44444444-4444-4444-4444-444444444446', '55555555-5555-5555-5555-555555555554', 0.200),
('44444444-4444-4444-4444-444444444446', '55555555-5555-5555-5555-555555555551', 0.100),
('44444444-4444-4444-4444-444444444446', '55555555-5555-5555-5555-555555555556', 0.020),
('44444444-4444-4444-4444-444444444446', '55555555-5555-5555-5555-555555555553', 0.020);

-- Kheer: Rice=50g, Milk=200ml
INSERT INTO recipes (menu_item_id, ingredient_id, quantity) VALUES
('44444444-4444-4444-4444-444444444449', '55555555-5555-5555-5555-555555555554', 0.050),
('44444444-4444-4444-4444-444444444449', '55555555-5555-5555-5555-555555555558', 0.200);

-- =====================================================
-- SAMPLE ORDER (demonstrating the PRD example: Table 5)
-- =====================================================

INSERT INTO orders (
    id, branch_id, table_id, waiter_id, order_number, status,
    guest_count, subtotal, tax_amount, total_amount, notes
)
SELECT
    '66666666-6666-6666-6666-666666666661',
    '11111111-1111-1111-1111-111111111111',
    t.id,
    '22222222-2222-2222-2222-222222222223',
    'ORD-20260620-DEMO01',
    'preparing',
    2,
    800.00,
    104.00,
    904.00,
    'Birthday celebration'
FROM tables t
WHERE t.branch_id = '11111111-1111-1111-1111-111111111111' AND t.table_number = 5;

-- Mark table 5 as occupied
UPDATE tables SET status = 'occupied', current_order_id = '66666666-6666-6666-6666-666666666661'
WHERE branch_id = '11111111-1111-1111-1111-111111111111' AND table_number = 5;

-- Order items: Chicken Momo x2, Chowmein x1, Coke x3
INSERT INTO order_items (order_id, menu_item_id, quantity, unit_price, total_price, remarks, special_instructions, status) VALUES
('66666666-6666-6666-6666-666666666661', '44444444-4444-4444-4444-444444444441', 2, 180.00, 360.00, 'Less spicy', 'No onion', 'preparing'),
('66666666-6666-6666-6666-666666666661', '44444444-4444-4444-4444-444444444444', 1, 200.00, 200.00, NULL, NULL, 'pending'),
('66666666-6666-6666-6666-666666666661', '44444444-4444-4444-4444-444444444447', 3, 80.00, 240.00, NULL, NULL, 'pending');

-- =====================================================
-- SAMPLE NOTIFICATIONS
-- =====================================================

INSERT INTO notifications (user_id, title, message, notification_type, is_read) VALUES
('22222222-2222-2222-2222-222222222221', 'Low Stock Alert', 'Chicken stock is below minimum level (4.2kg remaining, min: 5kg)', 'alert', false),
('22222222-2222-2222-2222-222222222221', 'Low Stock Alert', 'Cabbage stock is below minimum level (1.5kg remaining, min: 2kg)', 'alert', false),
('22222222-2222-2222-2222-222222222223', 'Order Confirmed', 'Your order ORD-20260620-DEMO01 has been received', 'order', true);

-- =====================================================
-- DEMO LOGIN CREDENTIALS (for documentation)
-- =====================================================

-- All passwords: Password123!
--
-- Super Admin : admin / Password123!
-- Manager     : manager1 / Password123!
-- Waiter      : waiter1 / Password123!
-- Waiter      : waiter2 / Password123!
-- Kitchen     : chef1 / Password123!
-- Cashier     : cashier1 / Password123!
