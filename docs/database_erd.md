# FedIPR 数据库 ER 图设计文档

## 概述

本文档描述了 FedIPR 联邦学习知识产权保护系统的数据库实体关系图（ERD）。数据库采用 PostgreSQL 13+，支持多租户架构和性能优化。

## 数据库架构图

```mermaid
erDiagram
    owners ||--o{ models : "拥有"
    owners ||--o{ watermarks : "创建"
    owners ||--o{ verifications : "执行"
    models ||--o{ watermarks : "嵌入水印"
    models ||--o{ verifications : "被验证"
    watermarks ||--o{ verifications : "关联验证"

    owners {
        uuid id PK
        varchar owner_id UK
        varchar owner_name
        text public_key
        varchar email
        varchar organization
        varchar tenant_id
        varchar env
    }

    models {
        uuid id PK
        varchar model_id UK
        varchar model_name
        varchar architecture
        varchar owner_id FK
        varchar model_hash
        varchar tenant_id
        varchar env
        jsonb metadata
    }

    watermarks {
        uuid id PK
        varchar watermark_id UK
        varchar owner_id FK
        varchar model_id FK
        jsonb passport_kwargs
        text digital_signature
        varchar tenant_id
        varchar env
        varchar version
    }

    verifications {
        uuid id PK
        varchar verification_id UK
        varchar model_id FK
        varchar owner_id FK
        varchar watermark_id FK
        varchar status
        decimal confidence
        jsonb details
        jsonb evidence
        varchar tenant_id
        varchar env
        timestamptz verification_timestamp
    }

    system_logs {
        uuid id PK
        varchar level
        text message
        varchar module
        varchar user_id
        varchar request_id
        varchar tenant_id
        varchar env
        timestamptz timestamp
    }
```

## 核心实体描述

### 1. owners (所有者表)
- **用途**: 存储知识产权所有者信息
- **关键字段**: 
  - `owner_id`: 业务唯一标识
  - `public_key`: 用于数字签名验证
  - `tenant_id/env`: 支持多租户和环境隔离

### 2. models (模型表)
- **用途**: 存储AI模型基本信息和元数据
- **关键字段**:
  - `model_hash`: 模型内容指纹，用于快速去重和完整性检查
  - `architecture`: 模型架构类型 (alexnet, resnet等)
  - `metadata`: 存储模型的详细参数和配置

### 3. watermarks (水印表)
- **用途**: 存储嵌入到模型中的数字水印信息
- **关键字段**:
  - `passport_kwargs`: 水印护照参数，以JSONB格式存储
  - `digital_signature`: 防篡改的数字签名
  - `version`: 水印算法版本

### 4. verifications (验证记录表)
- **用途**: 存储水印验证的历史记录和结果
- **关键字段**:
  - `confidence`: 验证置信度 (0.0000-1.0000)
  - `evidence`: 验证过程的证据材料
  - `watermark_id`: 软外键，支持 ON DELETE SET NULL

### 5. system_logs (系统日志表)
- **用途**: 记录系统运行日志和审计信息
- **特点**: 支持结构化日志存储，便于分析和监控

## 关系说明

### 主要外键关系
1. `models.owner_id → owners.owner_id`: 模型归属关系
2. `watermarks.owner_id → owners.owner_id`: 水印创建者
3. `watermarks.model_id → models.model_id`: 水印嵌入的模型
4. `verifications.model_id → models.model_id`: 被验证的模型
5. `verifications.owner_id → owners.owner_id`: 验证执行者
6. `verifications.watermark_id → watermarks.watermark_id`: 关联的水印 (可为空)

### 级联删除策略
- **ON DELETE SET NULL**: `verifications.watermark_id`
  - 当水印被删除时，相关验证记录的 `watermark_id` 置为 NULL
  - 保留验证历史，避免数据丢失

## 索引优化策略

### 核心业务索引
```sql
-- 业务主键索引
CREATE INDEX idx_owners_owner_id ON owners(owner_id);
CREATE INDEX idx_models_model_id ON models(model_id);
CREATE INDEX idx_watermarks_watermark_id ON watermarks(watermark_id);
CREATE INDEX idx_verifications_verification_id ON verifications(verification_id);

-- 性能优化索引
CREATE INDEX idx_models_model_hash ON models(model_hash);
CREATE INDEX idx_verifications_status_ts ON verifications(status, verification_timestamp);
```

### 多租户索引
```sql
-- 多租户查询优化
CREATE INDEX idx_owners_tenant_env ON owners(tenant_id, env);
CREATE INDEX idx_models_tenant_env ON models(tenant_id, env);
CREATE INDEX idx_watermarks_tenant_env ON watermarks(tenant_id, env);
CREATE INDEX idx_verifications_tenant_env ON verifications(tenant_id, env);
CREATE INDEX idx_system_logs_tenant_env ON system_logs(tenant_id, env);
```

### 时间序列索引
```sql
-- BRIN 索引用于大数据量时间序列查询
CREATE INDEX idx_verifications_timestamp_brin ON verifications USING brin(verification_timestamp);

-- 部分索引用于近期数据快速查询
CREATE INDEX idx_verifications_recent_30d ON verifications(verification_timestamp)
WHERE verification_timestamp >= now() - interval '30 days';
```

## 视图和存储过程

### 统计视图
- `verification_summary`: 验证结果的日统计汇总
- `owner_model_stats`: 所有者的模型、水印、验证统计

### 存储过程
- `get_verification_history()`: 获取特定所有者或模型的验证历史

## 数据完整性约束

### 检查约束
- `verifications.confidence`: 范围 0.0000 ~ 1.0000
- `status` 字段: 使用枚举值限制

### 触发器
- 自动更新 `updated_at` 时间戳
- 审计日志自动记录

## 性能考虑

### 查询优化
1. **模型查找**: 通过 `model_hash` 快速定位
2. **时间范围查询**: 使用 BRIN 索引和部分索引
3. **多租户隔离**: 复合索引支持高效过滤
4. **状态过滤**: 状态+时间戳复合索引

### 存储优化
1. **JSONB 类型**: 高效存储和查询 JSON 数据
2. **压缩存储**: 大文本字段使用 PostgreSQL 内置压缩
3. **分区表**: 考虑对大数据量表进行时间分区

## 扩展性设计

### 水平扩展
- 多租户字段支持 SaaS 模式
- 环境字段支持开发/测试/生产隔离

### 垂直扩展
- JSONB 元数据字段支持灵活的业务扩展
- 预留扩展字段和索引槽位

## 安全考虑

### 数据保护
1. 敏感字段加密存储
2. 访问控制和权限管理
3. 审计日志完整记录

### 隐私保护
1. IP地址脱敏处理
2. 用户代理信息限制
3. 符合数据保护法规要求