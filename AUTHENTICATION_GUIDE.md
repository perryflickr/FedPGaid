# FedIPR 联邦学习系统 - 用户认证指南

## 系统概述

FedIPR 系统现已集成完整的用户认证和管理功能，支持联邦学习客户端的安全访问。

## 快速启动

### 方法一：使用批处理脚本（推荐 - Windows）
```bash
# 双击运行或在命令行执行
start_fedipr.bat
```

### 方法二：手动启动
```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 设置环境变量（可选）
set DB_HOST=localhost
set DB_PORT=5432
set DB_NAME=fedipr
set DB_USER=postgres
set DB_PASSWORD=password

# 3. 启动系统
python start_system_with_db.py
```

### 方法三：仅启动Web服务（需要手动初始化数据库）
```bash
python start_system.py
```

## 数据库配置

系统使用PostgreSQL数据库，默认配置：
- 主机：localhost
- 端口：5432
- 数据库名：fedipr
- 用户名：postgres
- 密码：password

可通过环境变量自定义：
```bash
DB_HOST=your_host
DB_PORT=your_port
DB_NAME=your_database
DB_USER=your_username
DB_PASSWORD=your_password
```

## 默认用户账户

系统启动时会自动创建以下默认用户：

| 用户名 | 密码 | 角色 | 说明 |
|--------|------|------|------|
| admin | admin123 | 管理员 | 系统管理员 |
| client1 | client123 | 客户端 | 联邦学习客户端 |
| server1 | server123 | 服务器 | 联邦学习服务器 |

## 系统访问

启动后可通过以下地址访问：

- **主页面**: http://localhost:8001
- **登录页面**: http://localhost:8001/login.html  
- **API文档**: http://localhost:8001/docs
- **系统健康检查**: http://localhost:8001/api/v1/health

## 用户角色权限

### 管理员 (admin)
- 访问所有系统功能
- 管理用户账户
- 查看系统统计信息
- 水印管理和模型验证

### 客户端 (client)
- 参与联邦学习训练
- 提交训练任务
- 查看训练进度
- 基本的水印功能

### 服务器 (server)
- 协调联邦学习过程
- 管理训练任务
- 聚合模型参数
- 高级水印和验证功能

## 联邦学习功能

登录后，客户端用户可以访问联邦学习功能：

1. **训练任务管理**
   - 创建新的训练任务
   - 查看任务状态
   - 上传本地模型参数

2. **模型协作**
   - 参与联邦训练
   - 接收全局模型更新
   - 本地模型评估

3. **进度监控**
   - 实时训练进度
   - 性能指标展示
   - 训练历史记录

## API 认证

所有API调用都需要JWT令牌认证：

1. **获取令牌**：
```javascript
// 登录获取令牌
const response = await fetch('/api/v1/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
        username: 'your_username',
        password: 'your_password'
    })
});
const data = await response.json();
const token = data.token;
```

2. **使用令牌**：
```javascript
// 在后续请求中包含令牌
const response = await fetch('/api/v1/some-endpoint', {
    headers: {
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json'
    }
});
```

## 安全特性

- 密码使用bcrypt哈希存储
- JWT令牌自动过期（24小时）
- 会话管理和验证
- 登录失败锁定机制（5次失败锁定30分钟）
- IP地址和用户代理跟踪

## 故障排除

### 数据库连接失败
1. 确保PostgreSQL服务正在运行
2. 检查数据库配置参数
3. 验证用户权限

### 登录问题
1. 检查用户名和密码
2. 确认账户未被锁定
3. 验证数据库中用户数据

### 系统启动失败
1. 检查Python环境和依赖包
2. 验证数据库连接
3. 查看错误日志

## 开发和自定义

### 添加新用户角色
在 `app/api/models.py` 中的 `UserRole` 枚举添加新角色。

### 修改认证逻辑
主要认证逻辑在 `app/services/user_service.py` 中实现。

### 自定义前端页面
前端模板位于 `frontend/templates/` 目录下。

## 日志和监控

系统日志包含：
- 用户登录/登出记录
- API调用日志
- 错误和异常信息
- 数据库操作记录

日志文件位置：`logs/` 目录（如果配置了文件日志）

---

**注意**: 在生产环境中，请务必修改默认密码和JWT密钥，并配置适当的安全措施。