# FedIPR - 基于水印的联邦学习模型所有权验证系统

## 🎯 系统概述

FedIPR是一个基于水印技术的联邦学习模型所有权验证系统，旨在保护联邦学习模型的知识产权，提供可靠的所有权验证机制。现已集成**完整的Web前端界面**，提供直观易用的用户体验。

### 核心优势

- **🖥️ 用户友好**: 现代化Web界面，无需命令行操作
- **🔒 安全可靠**: 多重安全协议，数字签名，加密保护
- **📈 可扩展性**: 模块化设计，支持多种验证方式
- **📊 审计追踪**: 完整的证据链和审计日志
- **🚀 标准化架构**: 采用分层架构，符合企业级应用标准

## 🏗️ 系统架构

```
┌─────────────────────────────────────┐
│    🆕 前端应用层 (Frontend Layer)     │  ← Web界面和用户交互
├─────────────────────────────────────┤
│          API层 (API Layer)           │  ← RESTful接口
├─────────────────────────────────────┤
│        服务层 (Service Layer)        │  ← 业务逻辑
├─────────────────────────────────────┤
│       核心引擎 (Core Engine)         │  ← 核心算法
├─────────────────────────────────────┤
│        数据层 (Database)            │  ← 数据存储
└─────────────────────────────────────┘
```

### 项目结构
```
FedIPR/
├── frontend/                # 🆕 前端Web应用
│   ├── templates/          # HTML模板
│   └── static/             # 静态资源 (CSS, JS)
├── app/                    # 后端应用
│   ├── core/              # 核心验证引擎
│   ├── services/          # 服务层
│   ├── api/               # API接口层
│   └── main.py           # 应用入口
├── models/                # 模型架构
├── experiments/           # 实验代码
└── configs/              # 配置文件
```

## 🚀 快速开始

### 环境要求

- Python 3.9+
- PyTorch 1.9+
- FastAPI 0.68+
- PostgreSQL 13+ (可选)
- Redis 6+ (可选)

### 🎯 一键启动（推荐）

```bash
# 1. 克隆项目
git clone <repository-url>
cd FedIPR

# 2. 安装依赖
pip install -r requirements.txt

# 3. 启动系统（自动打开浏览器）
python start_system.py
```

**启动后访问**: http://localhost:8001

### 📦 Docker部署

```bash
# 使用优化的部署脚本
start_deploy.bat

# 或者手动Docker部署
docker-compose up -d
```

### 传统启动方式

```bash
# 1. 直接运行API服务
uvicorn app.main:app --host 0.0.0.0 --port 8001

# 2. 使用Docker
docker-compose up -d
```

## 🖥️ Web界面功能

### 🎛️ 控制台 (Dashboard)
- 系统状态实时监控
- 关键指标统计图表
- 快速功能导航
- 系统通知和告警

### 🔏 水印管理
- **创建水印**: 可视化配置水印参数
- **水印列表**: 查看和管理所有水印
- **参数配置**: 支持多种模型架构和水印类型

### ✅ 模型验证
- **文件上传**: 拖拽或点击上传模型文件
- **验证类型**: 所有权/完整性/综合验证
- **结果展示**: 详细的验证报告和置信度

### 📊 验证历史
- **历史记录**: 完整的验证操作历史
- **详细信息**: 每次验证的详细结果
- **数据导出**: 支持审计数据导出

### ⚙️ 系统设置
- **API配置**: 连接设置和超时配置
- **系统工具**: 连接测试、缓存清理
- **系统信息**: 版本信息和运行状态

## 📋 API接口

### 🌐 访问地址
- **主应用**: http://localhost:8001
- **API文档**: http://localhost:8001/docs
- **API端点**: http://localhost:8001/api/v1/*

### 核心接口

#### 1. 创建水印
```http
POST /api/v1/watermark/create
Content-Type: application/json

{
    "owner_id": "owner_001",
    "model_id": "model_001",
    "model_architecture": "alexnet",
    "config": {
        "num_bits": 20,
        "weight_type": "gamma",
        "loss_type": "sign",
        "loss_alpha": 0.2
    }
}
```

#### 2. 验证所有权
```http
POST /api/v1/verification/verify
Content-Type: application/json

{
    "model_path": "/path/to/model.pth",
    "watermark_data": {
        "watermark_id": "wm_001",
        "passport_kwargs": {...},
        "digital_signature": "..."
    },
    "owner_credentials": {
        "owner_id": "owner_001",
        "public_key": "..."
    }
}
```

#### 3. 健康检查
```http
GET /api/v1/health
```

### 完整API文档

访问 `http://localhost:8001/docs` 查看完整的API文档。

## 🔧 技术实现

### 水印技术

系统基于原有的FedIPR水印技术，实现了：

1. **Passport层水印**: 在模型层中嵌入数字签名
2. **多重验证**: 结合特征相似度和数字签名验证
3. **证据链**: 提供完整的验证证据链

### 验证流程

1. **特征提取**: 从模型中提取水印特征
2. **签名验证**: 验证数字签名的有效性
3. **相似度计算**: 计算提取特征与原始水印的相似度
4. **综合判断**: 基于多个因素做出验证决策

## 📊 监控和日志

### 监控面板

- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3000 (admin/admin)

### 日志

系统提供结构化日志，支持：
- 请求追踪
- 错误监控
- 性能分析

## 🔒 安全特性

- **数字签名**: 使用RSA/ECDSA签名算法
- **加密传输**: HTTPS/TLS加密
- **访问控制**: JWT令牌认证
- **审计日志**: 完整的操作记录

## 🧪 测试

```bash
# 运行测试
pytest tests/

# 运行特定测试
pytest tests/test_verification.py
```

## 📈 部署

### Docker部署

```bash
# 构建镜像
docker build -t fedipr:latest .

# 运行容器
docker run -p 8001:8001 fedipr:latest
```

### Kubernetes部署

```bash
# 应用Kubernetes配置
kubectl apply -f k8s/
```

## 🤝 贡献指南

1. Fork项目
2. 创建特性分支
3. 提交更改
4. 推送到分支
5. 创建Pull Request

## 📄 许可证

本项目采用MIT许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

## 📞 联系我们

- 项目主页: https://github.com/your-org/fedipr
- 问题反馈: https://github.com/your-org/fedipr/issues
- 邮箱: contact@fedipr.com

## 🙏 致谢

感谢所有为FedIPR项目做出贡献的开发者和研究人员。

---

**注意**: 这是一个基于原有FedIPR代码重构的企业级系统，专注于模型所有权验证的可行性和实用性。