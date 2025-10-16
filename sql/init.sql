-- FedIPR数据库初始化脚本
-- 支持客户端和服务器两种角色的联邦学习系统

-- 创建数据库（如果不存在）
-- CREATE DATABASE fedipr;

-- 使用数据库
-- \c fedipr;

-- 创建扩展
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 删除现有表（如果存在）以确保干净的重建
DROP TABLE IF EXISTS user_audit_log CASCADE;
DROP TABLE IF EXISTS user_sessions CASCADE;
DROP TABLE IF EXISTS users CASCADE;
DROP VIEW IF EXISTS pending_server_users CASCADE;
DROP TABLE IF EXISTS verification_records CASCADE;
DROP TABLE IF EXISTS verifications CASCADE;
DROP TABLE IF EXISTS watermarks CASCADE;
DROP TABLE IF EXISTS models CASCADE;
DROP TABLE IF EXISTS owners CASCADE;
DROP TABLE IF EXISTS participants CASCADE;
DROP TABLE IF EXISTS fl_tasks CASCADE;
DROP TABLE IF EXISTS blockchain_transactions CASCADE;
DROP TABLE IF EXISTS system_config CASCADE;
DROP TABLE IF EXISTS system_logs CASCADE;

-- 用户表（用于登录认证）
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    username VARCHAR(20) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('client', 'server')),
    organization VARCHAR(100),
    status VARCHAR(20) DEFAULT 'active' CHECK (status IN ('active', 'inactive', 'suspended', 'pending')),
    
    -- 服务器注册额外字段
    contact VARCHAR(50),
    purpose TEXT,
    
    -- 时间戳字段
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP WITH TIME ZONE,
    login_attempts INTEGER DEFAULT 0,
    locked_until TIMESTAMP WITH TIME ZONE
);

-- 会话表（用于管理用户会话）
CREATE TABLE user_sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash VARCHAR(255) NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    last_accessed TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    ip_address INET,
    user_agent TEXT
);

-- 用户审核记录表（用于跟踪审核流程）
CREATE TABLE user_audit_log (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    action VARCHAR(50) NOT NULL, -- 'created', 'approved', 'rejected', 'suspended'
    old_status VARCHAR(20),
    new_status VARCHAR(20),
    admin_id UUID REFERENCES users(id),
    reason TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 所有者表
CREATE TABLE owners (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    owner_id VARCHAR(255) UNIQUE NOT NULL,
    owner_name VARCHAR(255) NOT NULL,
    public_key TEXT NOT NULL,
    email VARCHAR(255),
    organization VARCHAR(255),
    registration_time TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP WITH TIME ZONE,
    status VARCHAR(50) DEFAULT 'active',
    metadata JSONB DEFAULT '{}'
);

-- 模型表
CREATE TABLE models (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    model_id VARCHAR(255) UNIQUE NOT NULL,
    owner_id VARCHAR(255) NOT NULL REFERENCES owners(owner_id),
    model_name VARCHAR(255) NOT NULL,
    architecture VARCHAR(100) NOT NULL,
    framework VARCHAR(100),
    version VARCHAR(50),
    description TEXT,
    file_path VARCHAR(500),
    file_hash VARCHAR(64),
    file_size BIGINT,
    upload_time TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    last_modified TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(50) DEFAULT 'active',
    metadata JSONB DEFAULT '{}',
    tags TEXT[]
);

-- 水印表
CREATE TABLE watermarks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    watermark_id VARCHAR(255) UNIQUE NOT NULL,
    model_id VARCHAR(255) NOT NULL REFERENCES models(model_id),
    owner_id VARCHAR(255) NOT NULL REFERENCES owners(owner_id),
    watermark_type VARCHAR(100) NOT NULL,
    signature_data BYTEA NOT NULL,
    config JSONB NOT NULL,
    creation_time TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    expiry_time TIMESTAMP WITH TIME ZONE,
    status VARCHAR(50) DEFAULT 'active',
    metadata JSONB DEFAULT '{}'
);

-- 验证记录表
CREATE TABLE verification_records (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    verification_id VARCHAR(255) UNIQUE NOT NULL,
    model_id VARCHAR(255) NOT NULL REFERENCES models(model_id),
    watermark_id VARCHAR(255) NOT NULL REFERENCES watermarks(watermark_id),
    requester_id VARCHAR(255) NOT NULL,
    verification_time TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    result VARCHAR(50) NOT NULL,
    confidence_score DECIMAL(5,4),
    verification_data JSONB,
    notes TEXT,
    metadata JSONB DEFAULT '{}'
);

-- 联邦学习任务表
CREATE TABLE fl_tasks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    task_id VARCHAR(255) UNIQUE NOT NULL,
    task_name VARCHAR(255) NOT NULL,
    description TEXT,
    creator_id VARCHAR(255) NOT NULL REFERENCES owners(owner_id),
    status VARCHAR(50) DEFAULT 'created',
    task_type VARCHAR(100) NOT NULL,
    config JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    started_at TIMESTAMP WITH TIME ZONE,
    completed_at TIMESTAMP WITH TIME ZONE,
    metadata JSONB DEFAULT '{}'
);

-- 参与者表
CREATE TABLE participants (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    task_id VARCHAR(255) NOT NULL REFERENCES fl_tasks(task_id),
    participant_id VARCHAR(255) NOT NULL REFERENCES owners(owner_id),
    role VARCHAR(50) NOT NULL,
    status VARCHAR(50) DEFAULT 'invited',
    joined_at TIMESTAMP WITH TIME ZONE,
    last_activity TIMESTAMP WITH TIME ZONE,
    contribution_score DECIMAL(5,4),
    metadata JSONB DEFAULT '{}'
);

-- 区块链交易表
CREATE TABLE blockchain_transactions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    transaction_hash VARCHAR(66) UNIQUE NOT NULL,
    block_number BIGINT,
    transaction_type VARCHAR(100) NOT NULL,
    from_address VARCHAR(42),
    to_address VARCHAR(42),
    gas_used BIGINT,
    gas_price BIGINT,
    transaction_data JSONB,
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(50) DEFAULT 'pending',
    metadata JSONB DEFAULT '{}'
);

-- 系统配置表
CREATE TABLE system_config (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    config_key VARCHAR(255) UNIQUE NOT NULL,
    config_value TEXT NOT NULL,
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 创建索引以提高查询性能
-- 用户表索引
CREATE INDEX idx_users_username ON users(username);
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_role ON users(role);
CREATE INDEX idx_users_status ON users(status);
CREATE INDEX idx_users_organization ON users(organization);
CREATE INDEX idx_users_created_at ON users(created_at);

-- 会话表索引
CREATE INDEX idx_user_sessions_user_id ON user_sessions(user_id);
CREATE INDEX idx_user_sessions_token_hash ON user_sessions(token_hash);
CREATE INDEX idx_user_sessions_expires_at ON user_sessions(expires_at);

-- 审核日志表索引
CREATE INDEX idx_audit_log_user_id ON user_audit_log(user_id);
CREATE INDEX idx_audit_log_action ON user_audit_log(action);
CREATE INDEX idx_audit_log_created_at ON user_audit_log(created_at);

-- 所有者表索引
CREATE INDEX idx_owners_owner_id ON owners(owner_id);
CREATE INDEX idx_owners_email ON owners(email);
CREATE INDEX idx_owners_status ON owners(status);

-- 模型表索引
CREATE INDEX idx_models_model_id ON models(model_id);
CREATE INDEX idx_models_owner_id ON models(owner_id);
CREATE INDEX idx_models_architecture ON models(architecture);
CREATE INDEX idx_models_status ON models(status);
CREATE INDEX idx_models_upload_time ON models(upload_time);

-- 水印表索引
CREATE INDEX idx_watermarks_watermark_id ON watermarks(watermark_id);
CREATE INDEX idx_watermarks_model_id ON watermarks(model_id);
CREATE INDEX idx_watermarks_owner_id ON watermarks(owner_id);
CREATE INDEX idx_watermarks_status ON watermarks(status);

-- 验证记录表索引
CREATE INDEX idx_verification_records_model_id ON verification_records(model_id);
CREATE INDEX idx_verification_records_watermark_id ON verification_records(watermark_id);
CREATE INDEX idx_verification_records_requester_id ON verification_records(requester_id);
CREATE INDEX idx_verification_records_verification_time ON verification_records(verification_time);

-- 联邦学习任务表索引
CREATE INDEX idx_fl_tasks_task_id ON fl_tasks(task_id);
CREATE INDEX idx_fl_tasks_creator_id ON fl_tasks(creator_id);
CREATE INDEX idx_fl_tasks_status ON fl_tasks(status);
CREATE INDEX idx_fl_tasks_created_at ON fl_tasks(created_at);

-- 参与者表索引
CREATE INDEX idx_participants_task_id ON participants(task_id);
CREATE INDEX idx_participants_participant_id ON participants(participant_id);
CREATE INDEX idx_participants_role ON participants(role);
CREATE INDEX idx_participants_status ON participants(status);

-- 区块链交易表索引
CREATE INDEX idx_blockchain_transactions_hash ON blockchain_transactions(transaction_hash);
CREATE INDEX idx_blockchain_transactions_block_number ON blockchain_transactions(block_number);
CREATE INDEX idx_blockchain_transactions_type ON blockchain_transactions(transaction_type);
CREATE INDEX idx_blockchain_transactions_timestamp ON blockchain_transactions(timestamp);

-- 系统配置表索引
CREATE INDEX idx_system_config_key ON system_config(config_key);

-- 创建更新时间戳触发器函数
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- 为需要的表添加更新时间戳触发器
CREATE TRIGGER update_users_updated_at 
    BEFORE UPDATE ON users 
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_models_updated_at 
    BEFORE UPDATE ON models 
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_system_config_updated_at 
    BEFORE UPDATE ON system_config 
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- 创建用于查看待审核服务器用户的视图
CREATE VIEW pending_server_users AS
SELECT 
    id,
    username,
    email,
    role,
    organization,
    contact,
    purpose,
    created_at
FROM users 
WHERE status = 'pending' AND role = 'server'
ORDER BY created_at ASC;

-- 插入初始系统配置（分多条插入，避免语法错误）
INSERT INTO system_config (config_key, config_value, description) VALUES
('system_version', '1.0.0', 'FedIPR System Version');
INSERT INTO system_config (config_key, config_value, description) VALUES
('max_file_size', '104857600', 'Maximum file upload size in bytes');
INSERT INTO system_config (config_key, config_value, description) VALUES
('session_timeout', '86400', 'Session timeout in seconds');
INSERT INTO system_config (config_key, config_value, description) VALUES
('watermark_default_expiry', '31536000', 'Default watermark expiry time in seconds');
INSERT INTO system_config (config_key, config_value, description) VALUES
('blockchain_enabled', 'true', 'Whether blockchain functionality is enabled');
INSERT INTO system_config (config_key, config_value, description) VALUES
('email_notifications', 'true', 'Whether email notifications are enabled');

-- 插入测试用户（仅client/server，无admin）
INSERT INTO users (username, email, password_hash, role, organization, status, contact, purpose) VALUES
('test_client', 'client@test.com', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewlhLUP.H7bK5B6W', 'client', 'Test Organization', 'active', NULL, NULL);
INSERT INTO users (username, email, password_hash, role, organization, status, contact, purpose) VALUES
('test_server', 'server@test.com', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewlhLUP.H7bK5B6W', 'server', 'Server Test Organization', 'pending', '13800138000', 'Server account for system testing and development');

-- 设置权限
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO fedipr;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO fedipr;
GRANT ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA public TO fedipr;
GRANT USAGE ON SCHEMA public TO fedipr;

-- 会话表（用于管理用户会话）
CREATE TABLE IF NOT EXISTS user_sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash VARCHAR(255) NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    last_accessed TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    ip_address INET,
    user_agent TEXT
);

-- 所有者表
CREATE TABLE IF NOT EXISTS owners (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    owner_id VARCHAR(255) UNIQUE NOT NULL,
    owner_name VARCHAR(255) NOT NULL,
    public_key TEXT NOT NULL,
    email VARCHAR(255),
    organization VARCHAR(255),
    registration_time TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP WITH TIME ZONE,
    status VARCHAR(50) DEFAULT 'active',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 模型表
CREATE TABLE IF NOT EXISTS models (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    model_id VARCHAR(255) UNIQUE NOT NULL,
    model_name VARCHAR(255) NOT NULL,
    architecture VARCHAR(100) NOT NULL,
    owner_id VARCHAR(255) NOT NULL REFERENCES owners(owner_id),
    file_path VARCHAR(500),
    file_size BIGINT,
    model_hash VARCHAR(64),
    creation_time TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    last_modified TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(50) DEFAULT 'active',
    metadata JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 水印表
CREATE TABLE IF NOT EXISTS watermarks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    watermark_id VARCHAR(255) UNIQUE NOT NULL,
    owner_id VARCHAR(255) NOT NULL REFERENCES owners(owner_id),
    model_id VARCHAR(255) NOT NULL REFERENCES models(model_id),
    passport_kwargs JSONB NOT NULL,
    digital_signature TEXT NOT NULL,
    creation_timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    version VARCHAR(50) DEFAULT '1.0',
    status VARCHAR(50) DEFAULT 'active',
    metadata JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 验证记录表
CREATE TABLE IF NOT EXISTS verifications (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    verification_id VARCHAR(255) UNIQUE NOT NULL,
    model_id VARCHAR(255) NOT NULL REFERENCES models(model_id),
    owner_id VARCHAR(255) NOT NULL REFERENCES owners(owner_id),
    watermark_id VARCHAR(255) REFERENCES watermarks(watermark_id),
    status VARCHAR(50) NOT NULL,
    confidence DECIMAL(5,4) NOT NULL,
    details JSONB,
    evidence JSONB,
    verification_timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    ip_address INET,
    user_agent TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 系统日志表
CREATE TABLE IF NOT EXISTS system_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    level VARCHAR(20) NOT NULL,
    message TEXT NOT NULL,
    module VARCHAR(100),
    function_name VARCHAR(100),
    line_number INTEGER,
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    user_id VARCHAR(255),
    request_id VARCHAR(255),
    metadata JSONB
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_owners_owner_id ON owners(owner_id);
CREATE INDEX IF NOT EXISTS idx_owners_email ON owners(email);
CREATE INDEX IF NOT EXISTS idx_owners_status ON owners(status);

CREATE INDEX IF NOT EXISTS idx_models_model_id ON models(model_id);
CREATE INDEX IF NOT EXISTS idx_models_owner_id ON models(owner_id);
CREATE INDEX IF NOT EXISTS idx_models_architecture ON models(architecture);
CREATE INDEX IF NOT EXISTS idx_models_status ON models(status);

CREATE INDEX IF NOT EXISTS idx_watermarks_watermark_id ON watermarks(watermark_id);
CREATE INDEX IF NOT EXISTS idx_watermarks_owner_id ON watermarks(owner_id);
CREATE INDEX IF NOT EXISTS idx_watermarks_model_id ON watermarks(model_id);
CREATE INDEX IF NOT EXISTS idx_watermarks_status ON watermarks(status);

CREATE INDEX IF NOT EXISTS idx_verifications_verification_id ON verifications(verification_id);
CREATE INDEX IF NOT EXISTS idx_verifications_model_id ON verifications(model_id);
CREATE INDEX IF NOT EXISTS idx_verifications_owner_id ON verifications(owner_id);
CREATE INDEX IF NOT EXISTS idx_verifications_status ON verifications(status);
CREATE INDEX IF NOT EXISTS idx_verifications_timestamp ON verifications(verification_timestamp);

CREATE INDEX IF NOT EXISTS idx_system_logs_level ON system_logs(level);
CREATE INDEX IF NOT EXISTS idx_system_logs_timestamp ON system_logs(timestamp);
CREATE INDEX IF NOT EXISTS idx_system_logs_user_id ON system_logs(user_id);

-- 创建更新时间触发器函数
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- 为相关表创建更新时间触发器
-- 触发器多次执行需要幂等处理：先删除再创建
DROP TRIGGER IF EXISTS update_owners_updated_at ON owners;
CREATE TRIGGER update_owners_updated_at BEFORE UPDATE ON owners
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_models_updated_at ON models;
CREATE TRIGGER update_models_updated_at BEFORE UPDATE ON models
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_watermarks_updated_at ON watermarks;
CREATE TRIGGER update_watermarks_updated_at BEFORE UPDATE ON watermarks
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- 插入示例数据
INSERT INTO owners (owner_id, owner_name, public_key, email, organization) VALUES
('owner_001', 'Research Lab A', 'pub_key_001', 'lab_a@example.com', 'University A'),
('owner_002', 'Company B', 'pub_key_002', 'company_b@example.com', 'Tech Corp B')
ON CONFLICT (owner_id) DO NOTHING;

-- 修正models表插入，字段为file_hash
INSERT INTO models (model_id, model_name, architecture, owner_id, file_path, file_hash) VALUES
('model_001', 'AlexNet_CIFAR10', 'alexnet', 'owner_001', '/models/alexnet_cifar10.pth', 'hash_001'),
('model_002', 'ResNet18_CIFAR100', 'resnet', 'owner_002', '/models/resnet18_cifar100.pth', 'hash_002')
ON CONFLICT (model_id) DO NOTHING;

-- 创建视图
CREATE OR REPLACE VIEW verification_summary AS
SELECT 
    v.status,
    COUNT(*) as count,
    AVG(v.confidence) as avg_confidence,
    DATE_TRUNC('day', v.verification_timestamp) as date
FROM verifications v
GROUP BY v.status, DATE_TRUNC('day', v.verification_timestamp)
ORDER BY date DESC;

CREATE OR REPLACE VIEW owner_model_stats AS
SELECT 
    o.owner_id,
    o.owner_name,
    COUNT(m.id) as model_count,
    COUNT(w.id) as watermark_count,
    COUNT(v.id) as verification_count
FROM owners o
LEFT JOIN models m ON o.owner_id = m.owner_id
LEFT JOIN watermarks w ON o.owner_id = w.owner_id
LEFT JOIN verifications v ON o.owner_id = v.owner_id
GROUP BY o.owner_id, o.owner_name;

-- 创建存储过程
CREATE OR REPLACE FUNCTION get_verification_history(
    p_owner_id VARCHAR(255) DEFAULT NULL,
    p_model_id VARCHAR(255) DEFAULT NULL,
    p_limit INTEGER DEFAULT 100
)
RETURNS TABLE (
    verification_id VARCHAR(255),
    model_id VARCHAR(255),
    owner_id VARCHAR(255),
    status VARCHAR(50),
    confidence DECIMAL(5,4),
    verification_timestamp TIMESTAMP WITH TIME ZONE
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        v.verification_id,
        v.model_id,
        v.owner_id,
        v.status,
        v.confidence,
        v.verification_timestamp
    FROM verifications v
    WHERE 
        (p_owner_id IS NULL OR v.owner_id = p_owner_id)
        AND (p_model_id IS NULL OR v.model_id = p_model_id)
    ORDER BY v.verification_timestamp DESC
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql;

-- ===== Schema optimizations (2025-10-14) =====
-- Optional multi-tenant and environment isolation fields
ALTER TABLE owners ADD COLUMN IF NOT EXISTS tenant_id VARCHAR(64);
ALTER TABLE owners ADD COLUMN IF NOT EXISTS env VARCHAR(32);
ALTER TABLE models ADD COLUMN IF NOT EXISTS tenant_id VARCHAR(64);
ALTER TABLE models ADD COLUMN IF NOT EXISTS env VARCHAR(32);
ALTER TABLE watermarks ADD COLUMN IF NOT EXISTS tenant_id VARCHAR(64);
ALTER TABLE watermarks ADD COLUMN IF NOT EXISTS env VARCHAR(32);
ALTER TABLE verifications ADD COLUMN IF NOT EXISTS tenant_id VARCHAR(64);
ALTER TABLE verifications ADD COLUMN IF NOT EXISTS env VARCHAR(32);
ALTER TABLE system_logs ADD COLUMN IF NOT EXISTS tenant_id VARCHAR(64);
ALTER TABLE system_logs ADD COLUMN IF NOT EXISTS env VARCHAR(32);

-- Indexes for new fields and performance improvements
CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_status ON users(status);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);
CREATE INDEX IF NOT EXISTS idx_user_sessions_user_id ON user_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_user_sessions_token_hash ON user_sessions(token_hash);
CREATE INDEX IF NOT EXISTS idx_user_sessions_expires_at ON user_sessions(expires_at);
CREATE INDEX IF NOT EXISTS idx_owners_tenant_env ON owners(tenant_id, env);
CREATE INDEX IF NOT EXISTS idx_models_file_hash ON models(file_hash);
CREATE INDEX IF NOT EXISTS idx_models_tenant_env ON models(tenant_id, env);
CREATE INDEX IF NOT EXISTS idx_watermarks_tenant_env ON watermarks(tenant_id, env);
CREATE INDEX IF NOT EXISTS idx_verifications_tenant_env ON verifications(tenant_id, env);
CREATE INDEX IF NOT EXISTS idx_verifications_status_ts ON verifications(status, verification_timestamp);
CREATE INDEX IF NOT EXISTS idx_system_logs_tenant_env ON system_logs(tenant_id, env);

-- Time-series optimizations on verifications.verification_timestamp

-- ===== 用户表相关触发器 =====
-- 创建更新时间戳的触发器函数
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 为用户表添加更新时间戳触发器
DROP TRIGGER IF EXISTS update_users_updated_at ON users;
CREATE TRIGGER update_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- 清理过期会话的函数
CREATE OR REPLACE FUNCTION cleanup_expired_sessions()
RETURNS INTEGER AS $$
DECLARE
    deleted_count INTEGER;
BEGIN
    DELETE FROM user_sessions 
    WHERE expires_at < CURRENT_TIMESTAMP;
    GET DIAGNOSTICS deleted_count = ROW_COUNT;
    RETURN deleted_count;
END;
$$ LANGUAGE plpgsql;

-- 已移除admin用户插入，users表仅支持client/server角色
-- INSERT INTO users (username, email, password_hash, role, organization, status)
-- SELECT 'admin', 'admin@fedipr.com', '$2b$12$LQv3c1yqBWVHxkd0LQ1Gv.xv2KgQYmJ5G1q5K0YXQ4X7E2X8Y5Z1W', 'admin', 'FedIPR System', 'active'
-- WHERE NOT EXISTS (SELECT 1 FROM users WHERE username = 'admin');
DO $$ BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_indexes WHERE schemaname = 'public' AND indexname = 'idx_verifications_timestamp_brin'
    ) THEN
        EXECUTE 'CREATE INDEX idx_verifications_timestamp_brin ON verifications USING brin(verification_timestamp)';
    END IF;
END $$;



-- Ensure watermark_id FK uses ON DELETE SET NULL to avoid orphan verification failures
DO $$ DECLARE
    v_constraint TEXT;
BEGIN
    SELECT tc.constraint_name INTO v_constraint
    FROM information_schema.table_constraints tc
    JOIN information_schema.key_column_usage kcu 
      ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
    WHERE tc.table_schema = 'public' AND tc.table_name = 'verifications' AND tc.constraint_type = 'FOREIGN KEY' AND kcu.column_name = 'watermark_id'
    LIMIT 1;

    IF v_constraint IS NOT NULL THEN
        EXECUTE format('ALTER TABLE public.verifications DROP CONSTRAINT %I', v_constraint);
    END IF;

    EXECUTE 'ALTER TABLE public.verifications ADD CONSTRAINT verifications_watermark_id_fkey FOREIGN KEY (watermark_id) REFERENCES public.watermarks(watermark_id) ON DELETE SET NULL';
END $$;

-- 授予用户权限
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO fedipr;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO fedipr;
GRANT USAGE ON SCHEMA public TO fedipr;
