-- Restaurant Management System Database Schema
-- PostgreSQL 12+

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Enable CITEXT for case-insensitive emails
CREATE EXTENSION IF NOT EXISTS citext;

-- =====================================================
-- ENUMS
-- =====================================================

CREATE TYPE user_role AS ENUM ('super_admin', 'manager', 'waiter', 'kitchen', 'cashier');
CREATE TYPE table_status AS ENUM ('available', 'occupied', 'reserved', 'cleaning');
CREATE TYPE order_status AS ENUM ('pending', 'confirmed', 'preparing', 'ready', 'served', 'paid', 'cancelled');
CREATE TYPE payment_method AS ENUM ('cash', 'card', 'qr_payment', 'mobile_banking');
CREATE TYPE payment_status AS ENUM ('pending', 'completed', 'failed', 'refunded');
CREATE TYPE inventory_unit AS ENUM ('kg', 'g', 'l', 'ml', 'pcs', 'dozen');
CREATE TYPE audit_action AS ENUM ('login', 'logout', 'create', 'update', 'delete', 'view', 'payment');

-- =====================================================
-- ROLES AND PERMISSIONS
-- =====================================================

CREATE TABLE roles (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name user_role NOT NULL UNIQUE,
    display_name VARCHAR(100) NOT NULL,
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    CONSTRAINT valid_role_name CHECK (name != '')
);

CREATE TABLE permissions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    code VARCHAR(100) NOT NULL UNIQUE,
    name VARCHAR(150) NOT NULL,
    description TEXT,
    category VARCHAR(50),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    CONSTRAINT valid_permission_code CHECK (code != '')
);

CREATE TABLE role_permissions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    role_id UUID NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
    permission_id UUID NOT NULL REFERENCES permissions(id) ON DELETE CASCADE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE(role_id, permission_id)
);

-- =====================================================
-- USERS AND AUTHENTICATION
-- =====================================================

CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    username VARCHAR(50) NOT NULL UNIQUE,
    email CITEXT NOT NULL UNIQUE,
    phone_number VARCHAR(20),
    password_hash VARCHAR(255) NOT NULL,
    first_name VARCHAR(100),
    last_name VARCHAR(100),
    role_id UUID NOT NULL REFERENCES roles(id),
    is_active BOOLEAN DEFAULT TRUE,
    is_verified BOOLEAN DEFAULT FALSE,
    last_login TIMESTAMP WITH TIME ZONE,
    last_login_ip INET,
    login_attempts INT DEFAULT 0,
    locked_until TIMESTAMP WITH TIME ZONE,
    created_by UUID REFERENCES users(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    CONSTRAINT valid_email CHECK (email ~ '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}$'),
    CONSTRAINT valid_username CHECK (username ~ '^[a-zA-Z0-9_]{3,50}$')
);

CREATE TABLE user_sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    refresh_token VARCHAR(500) NOT NULL UNIQUE,
    device_info VARCHAR(255),
    ip_address INET,
    user_agent TEXT,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_user_sessions_user_id (user_id),
    INDEX idx_user_sessions_token (refresh_token)
);

-- =====================================================
-- BRANCHES AND ORGANIZATION
-- =====================================================

CREATE TABLE branches (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(150) NOT NULL,
    location VARCHAR(255),
    phone_number VARCHAR(20),
    manager_id UUID REFERENCES users(id) SET NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    CONSTRAINT valid_branch_name CHECK (name != '')
);

-- =====================================================
-- MENU AND ITEMS
-- =====================================================

CREATE TABLE menu_categories (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    display_order INT,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE menu_items (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    branch_id UUID NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    category_id UUID NOT NULL REFERENCES menu_categories(id),
    name VARCHAR(150) NOT NULL,
    description TEXT,
    price DECIMAL(10, 2) NOT NULL,
    cost_price DECIMAL(10, 2),
    image_url VARCHAR(500),
    is_available BOOLEAN DEFAULT TRUE,
    preparation_time_minutes INT,
    display_order INT,
    created_by UUID NOT NULL REFERENCES users(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    CONSTRAINT valid_price CHECK (price > 0),
    CONSTRAINT valid_item_name CHECK (name != ''),
    INDEX idx_menu_items_branch_id (branch_id),
    INDEX idx_menu_items_category_id (category_id)
);

-- =====================================================
-- RECIPES AND INGREDIENTS
-- =====================================================

CREATE TABLE ingredients (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    branch_id UUID NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    name VARCHAR(150) NOT NULL,
    description TEXT,
    unit inventory_unit NOT NULL,
    minimum_quantity DECIMAL(10, 2),
    reorder_quantity DECIMAL(10, 2),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE(branch_id, name),
    INDEX idx_ingredients_branch_id (branch_id)
);

CREATE TABLE recipes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    menu_item_id UUID NOT NULL REFERENCES menu_items(id) ON DELETE CASCADE,
    ingredient_id UUID NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
    quantity DECIMAL(10, 2) NOT NULL,
    notes TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE(menu_item_id, ingredient_id),
    INDEX idx_recipes_menu_item_id (menu_item_id),
    INDEX idx_recipes_ingredient_id (ingredient_id)
);

-- =====================================================
-- INVENTORY
-- =====================================================

CREATE TABLE inventory (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    ingredient_id UUID NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
    branch_id UUID NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    current_quantity DECIMAL(10, 2) NOT NULL DEFAULT 0,
    last_updated TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    last_updated_by UUID REFERENCES users(id) SET NULL,
    
    UNIQUE(ingredient_id, branch_id),
    INDEX idx_inventory_ingredient_id (ingredient_id),
    INDEX idx_inventory_branch_id (branch_id)
);

CREATE TABLE inventory_transactions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    branch_id UUID NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    ingredient_id UUID NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
    transaction_type VARCHAR(50) NOT NULL, -- 'add', 'remove', 'consume'
    quantity DECIMAL(10, 2) NOT NULL,
    reference_type VARCHAR(50), -- 'order', 'manual', 'adjustment'
    reference_id UUID,
    notes TEXT,
    created_by UUID NOT NULL REFERENCES users(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_inventory_trans_branch (branch_id),
    INDEX idx_inventory_trans_ingredient (ingredient_id),
    INDEX idx_inventory_trans_created (created_at DESC)
);

-- =====================================================
-- TABLES
-- =====================================================

CREATE TABLE tables (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    branch_id UUID NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    table_number INT NOT NULL,
    capacity INT NOT NULL,
    status table_status DEFAULT 'available',
    assigned_waiter_id UUID REFERENCES users(id) SET NULL,
    current_order_id UUID,
    notes TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE(branch_id, table_number),
    CONSTRAINT valid_capacity CHECK (capacity > 0),
    INDEX idx_tables_branch_id (branch_id),
    INDEX idx_tables_status (status)
);

-- =====================================================
-- ORDERS
-- =====================================================

CREATE TABLE orders (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    branch_id UUID NOT NULL REFERENCES branches(id) ON DELETE CASCADE,
    table_id UUID NOT NULL REFERENCES tables(id) ON DELETE RESTRICT,
    waiter_id UUID REFERENCES users(id) SET NULL,
    order_number VARCHAR(50) NOT NULL UNIQUE,
    status order_status DEFAULT 'pending',
    guest_count INT,
    subtotal DECIMAL(10, 2) DEFAULT 0,
    tax_amount DECIMAL(10, 2) DEFAULT 0,
    discount_amount DECIMAL(10, 2) DEFAULT 0,
    total_amount DECIMAL(10, 2) DEFAULT 0,
    notes TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP WITH TIME ZONE,
    
    INDEX idx_orders_branch_id (branch_id),
    INDEX idx_orders_table_id (table_id),
    INDEX idx_orders_status (status),
    INDEX idx_orders_created (created_at DESC)
);

CREATE TABLE order_items (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    order_id UUID NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    menu_item_id UUID NOT NULL REFERENCES menu_items(id),
    quantity INT NOT NULL,
    unit_price DECIMAL(10, 2) NOT NULL,
    total_price DECIMAL(10, 2) NOT NULL,
    remarks TEXT,
    special_instructions TEXT,
    status VARCHAR(50) DEFAULT 'pending', -- 'pending', 'preparing', 'ready', 'served'
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP WITH TIME ZONE,
    
    CONSTRAINT valid_quantity CHECK (quantity > 0),
    INDEX idx_order_items_order_id (order_id),
    INDEX idx_order_items_menu_item_id (menu_item_id)
);

-- =====================================================
-- PAYMENTS
-- =====================================================

CREATE TABLE payments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    order_id UUID NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
    amount DECIMAL(10, 2) NOT NULL,
    payment_method payment_method NOT NULL,
    status payment_status DEFAULT 'pending',
    transaction_id VARCHAR(255),
    reference_number VARCHAR(100),
    notes TEXT,
    processed_by UUID NOT NULL REFERENCES users(id),
    processed_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    CONSTRAINT valid_amount CHECK (amount > 0),
    INDEX idx_payments_order_id (order_id),
    INDEX idx_payments_status (status)
);

-- =====================================================
-- NOTIFICATIONS
-- =====================================================

CREATE TABLE notifications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    notification_type VARCHAR(50), -- 'order', 'inventory', 'system', 'alert'
    reference_type VARCHAR(50),
    reference_id UUID,
    is_read BOOLEAN DEFAULT FALSE,
    read_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_notifications_user_id (user_id),
    INDEX idx_notifications_is_read (is_read),
    INDEX idx_notifications_created (created_at DESC)
);

-- =====================================================
-- AUDIT LOGS
-- =====================================================

CREATE TABLE audit_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id),
    action audit_action NOT NULL,
    entity_type VARCHAR(100),
    entity_id UUID,
    old_values JSONB,
    new_values JSONB,
    ip_address INET,
    user_agent TEXT,
    status VARCHAR(50), -- 'success', 'failure'
    error_message TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_audit_logs_user_id (user_id),
    INDEX idx_audit_logs_action (action),
    INDEX idx_audit_logs_entity (entity_type, entity_id),
    INDEX idx_audit_logs_created (created_at DESC)
);

-- =====================================================
-- INDEXES FOR PERFORMANCE
-- =====================================================

CREATE INDEX idx_users_role_id ON users(role_id);
CREATE INDEX idx_users_is_active ON users(is_active);
CREATE INDEX idx_role_permissions_role_id ON role_permissions(role_id);
CREATE INDEX idx_tables_assigned_waiter ON tables(assigned_waiter_id);
CREATE INDEX idx_menu_items_is_available ON menu_items(is_available);
CREATE INDEX idx_orders_waiter_id ON orders(waiter_id);
CREATE INDEX idx_order_items_status ON order_items(status);

-- =====================================================
-- FUNCTIONS AND TRIGGERS
-- =====================================================

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Triggers for updated_at
CREATE TRIGGER users_updated_at_trigger
BEFORE UPDATE ON users
FOR EACH ROW
EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER branches_updated_at_trigger
BEFORE UPDATE ON branches
FOR EACH ROW
EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER menu_items_updated_at_trigger
BEFORE UPDATE ON menu_items
FOR EACH ROW
EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER ingredients_updated_at_trigger
BEFORE UPDATE ON ingredients
FOR EACH ROW
EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER recipes_updated_at_trigger
BEFORE UPDATE ON recipes
FOR EACH ROW
EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER tables_updated_at_trigger
BEFORE UPDATE ON tables
FOR EACH ROW
EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER orders_updated_at_trigger
BEFORE UPDATE ON orders
FOR EACH ROW
EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER order_items_updated_at_trigger
BEFORE UPDATE ON order_items
FOR EACH ROW
EXECUTE FUNCTION update_updated_at_column();

-- =====================================================
-- SEED DATA
-- =====================================================

-- Insert roles
INSERT INTO roles (name, display_name, description) VALUES
('super_admin', 'Super Admin', 'Full system access'),
('manager', 'Manager', 'Branch and inventory management'),
('waiter', 'Waiter', 'Take orders and manage tables'),
('kitchen', 'Kitchen', 'Prepare orders'),
('cashier', 'Cashier', 'Process payments')
ON CONFLICT (name) DO NOTHING;

-- Insert base permissions
INSERT INTO permissions (code, name, category) VALUES
-- User Management
('user.create', 'Create User', 'user_management'),
('user.edit', 'Edit User', 'user_management'),
('user.delete', 'Delete User', 'user_management'),
('user.view', 'View Users', 'user_management'),
('user.list', 'List Users', 'user_management'),

-- Menu Management
('menu.create', 'Create Menu Item', 'menu_management'),
('menu.edit', 'Edit Menu Item', 'menu_management'),
('menu.delete', 'Delete Menu Item', 'menu_management'),
('menu.view', 'View Menu', 'menu_management'),

-- Order Management
('order.create', 'Create Order', 'order_management'),
('order.edit', 'Edit Order', 'order_management'),
('order.view', 'View Order', 'order_management'),
('order.delete', 'Delete Order', 'order_management'),

-- Kitchen Operations
('kitchen.view', 'View Kitchen Orders', 'kitchen'),
('kitchen.update_status', 'Update Order Status', 'kitchen'),

-- Cashier Operations
('cashier.process_payment', 'Process Payment', 'cashier'),
('cashier.view_bills', 'View Bills', 'cashier'),

-- Inventory
('inventory.view', 'View Inventory', 'inventory'),
('inventory.edit', 'Edit Inventory', 'inventory'),
('inventory.create_transaction', 'Create Transaction', 'inventory'),

-- Reports
('reports.view', 'View Reports', 'reports'),
('reports.export', 'Export Reports', 'reports'),

-- Audit
('audit.view', 'View Audit Logs', 'audit')
ON CONFLICT (code) DO NOTHING;

-- =====================================================
-- VIEWS FOR COMMON QUERIES
-- =====================================================

-- View for low stock items
CREATE VIEW low_stock_items AS
SELECT 
    i.id,
    i.name,
    i.unit,
    inv.current_quantity,
    i.minimum_quantity,
    inv.branch_id
FROM inventory inv
JOIN ingredients i ON inv.ingredient_id = i.id
WHERE inv.current_quantity <= COALESCE(i.minimum_quantity, 0)
OR inv.current_quantity <= 0;

-- View for daily sales
CREATE VIEW daily_sales AS
SELECT 
    DATE(o.created_at) as sale_date,
    o.branch_id,
    COUNT(DISTINCT o.id) as total_orders,
    COUNT(DISTINCT o.table_id) as tables_used,
    SUM(CASE WHEN o.status = 'paid' THEN o.total_amount ELSE 0 END) as revenue,
    AVG(CASE WHEN o.status = 'paid' THEN o.total_amount ELSE NULL END) as avg_order_value
FROM orders o
GROUP BY DATE(o.created_at), o.branch_id;

-- View for most ordered items
CREATE VIEW most_ordered_items AS
SELECT 
    m.id,
    m.name,
    m.category_id,
    COUNT(oi.id) as order_count,
    SUM(oi.quantity) as total_quantity,
    AVG(oi.unit_price) as avg_price
FROM order_items oi
JOIN menu_items m ON oi.menu_item_id = m.id
GROUP BY m.id, m.name, m.category_id
ORDER BY order_count DESC;

-- =====================================================
-- COMMENTS
-- =====================================================

COMMENT ON TABLE users IS 'Core user table storing authentication and profile information';
COMMENT ON TABLE orders IS 'Order master table with aggregated amounts';
COMMENT ON TABLE order_items IS 'Line items for each order';
COMMENT ON TABLE audit_logs IS 'Complete audit trail of all system actions';
COMMENT ON TABLE inventory_transactions IS 'Detailed transaction history for inventory changes';
