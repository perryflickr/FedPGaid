# FedIPR 部署问题解决方案

## 🐛 问题诊断

根据您遇到的错误，主要有以下几个问题：

### 1. 编码问题
- **现象**：中文字符显示为乱码或被误认为外部命令
- **原因**：Windows命令行默认使用GBK编码，无法正确处理UTF-8中文字符

### 2. 网络连接问题  
- **现象**：`failed to fetch anonymous token` 错误
- **原因**：无法连接到Docker Hub拉取镜像，可能是网络连接问题

## 🔧 解决方案

### 方案一：快速修复（推荐）

使用我们提供的修复版部署脚本：

```cmd
# 运行修复版启动脚本
start_deploy.bat
```

然后选择选项2（中国网络优化部署）。

### 方案二：手动配置Docker镜像加速

1. **配置Docker镜像加速器**
   
   打开Docker Desktop设置 → Docker Engine，添加以下配置：
   
   ```json
   {
     "registry-mirrors": [
       "https://mirror.ccs.tencentyun.com",
       "https://registry.cn-hangzhou.aliyuncs.com",
       "https://hub-mirror.c.163.com"
     ]
   }
   ```

2. **重启Docker Desktop**

3. **使用标准部署脚本**
   ```cmd
   deploy_fixed.bat
   ```

### 方案三：逐步手动部署

如果自动脚本仍有问题，可以逐步手动执行：

```cmd
# 1. 设置编码
chcp 65001

# 2. 检查Docker状态
docker --version
docker info

# 3. 停止现有服务
docker-compose down --remove-orphans

# 4. 构建镜像（使用中国镜像源）
docker-compose -f docker-compose.china.yml build --no-cache

# 5. 启动服务
docker-compose -f docker-compose.china.yml up -d

# 6. 检查服务状态
docker-compose -f docker-compose.china.yml ps

# 7. 查看日志
docker-compose -f docker-compose.china.yml logs -f
```

## 📁 新增文件说明

| 文件名 | 说明 |
|--------|------|
| `deploy_fixed.bat` | 修复编码问题的部署脚本 |
| `deploy_china.bat` | 针对中国网络环境优化的部署脚本 |
| `docker-compose.china.yml` | 使用中国镜像源的Docker配置 |
| `Dockerfile.china` | 使用中国镜像源的Dockerfile |

## 🚀 推荐使用方法

1. **首次部署**：
   ```cmd
   start_deploy.bat
   # 选择选项2：中国网络优化部署
   ```

2. **如果网络良好**：
   ```cmd
   deploy_fixed.bat
   ```

3. **如果需要调试**：
   ```cmd
   # 查看详细日志
   docker-compose logs -f fedipr-api
   ```

## 🔍 常见问题排查

### 问题1：仍然出现编码问题
**解决方法**：
- 确保使用支持UTF-8的终端（如Windows Terminal）
- 手动运行 `chcp 65001` 设置编码

### 问题2：Docker连接失败
**解决方法**：
- 确保Docker Desktop正在运行
- 检查Windows服务中的Docker服务是否启动
- 重启Docker Desktop

### 问题3：端口被占用
**解决方法**：
```cmd
# 检查端口占用
netstat -ano | findstr :8001
netstat -ano | findstr :5432

# 终止占用进程（替换PID）
taskkill /F /PID <PID>
```

### 问题4：镜像拉取仍然失败
**解决方法**：
- 使用VPN或企业网络
- 手动拉取镜像：
  ```cmd
  docker pull registry.cn-hangzhou.aliyuncs.com/library/python:3.9-slim
  docker tag registry.cn-hangzhou.aliyuncs.com/library/python:3.9-slim python:3.9-slim
  ```

## 📞 技术支持

如果问题仍然存在，请提供以下信息：

1. Windows版本
2. Docker Desktop版本
3. 错误日志完整输出
4. 网络环境（公司网络/家庭网络等）

## ✅ 成功部署确认

部署成功后，您应该能够访问：

- API服务：http://localhost:8001
- API文档：http://localhost:8001/docs
- Prometheus：http://localhost:9090
- Grafana：http://localhost:3000 (admin/admin)