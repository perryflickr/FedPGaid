@echo off
chcp 65001 >nul 2>&1
setlocal enabledelayedexpansion

REM FedIPR系统部署脚本 - 中国网络优化版本

echo.
echo 🚀 FedIPR系统部署脚本 ^(中国网络优化版^)
echo ===================================
echo.

REM 检查Docker是否安装
docker --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Docker未安装，请先安装Docker Desktop
    echo.
    echo 请访问 https://www.docker.com/products/docker-desktop 下载安装
    pause
    exit /b 1
)

REM 检查Docker Desktop是否运行
docker info >nul 2>&1
if errorlevel 1 (
    echo ❌ Docker Desktop未运行，请先启动Docker Desktop
    echo.
    echo 请启动Docker Desktop应用程序，然后重新运行此脚本
    pause
    exit /b 1
)

echo ✅ Docker环境检查通过
echo.

REM 创建必要的目录
echo 📁 正在创建必要的目录...
if not exist "data" mkdir data
if not exist "logs" mkdir logs
if not exist "monitoring\grafana\dashboards" mkdir monitoring\grafana\dashboards
if not exist "monitoring\grafana\datasources" mkdir monitoring\grafana\datasources
echo ✅ 目录创建完成
echo.

REM 检查网络连接
echo 🌐 检查网络连接...
ping -n 1 registry.cn-hangzhou.aliyuncs.com >nul 2>&1
if errorlevel 1 (
    echo ⚠️ 无法连接到阿里云镜像仓库，将使用官方镜像
    set USE_CHINA_MIRROR=false
) else (
    echo ✅ 网络连接正常，将使用阿里云镜像加速
    set USE_CHINA_MIRROR=true
)
echo.

REM 选择合适的配置文件
if "!USE_CHINA_MIRROR!"=="true" (
    echo 🏗️ 使用中国镜像源进行构建...
    set COMPOSE_FILE=docker-compose.china.yml
) else (
    echo 🏗️ 使用官方镜像进行构建...
    set COMPOSE_FILE=docker-compose.yml
)

echo.
echo 正在停止现有服务...
docker-compose -f !COMPOSE_FILE! down --remove-orphans >nul 2>&1

echo 正在构建镜像...
docker-compose -f !COMPOSE_FILE! build --no-cache
if errorlevel 1 (
    echo.
    echo ❌ 构建失败！
    echo.
    echo 💡 可能的解决方案：
    echo   1. 网络问题 - 请检查网络连接或使用VPN
    echo   2. 镜像源问题 - 请尝试配置Docker镜像加速器
    echo   3. 磁盘空间不足 - 请清理磁盘空间
    echo.
    echo 🔧 镜像加速器配置（推荐）：
    echo   - 阿里云: https://help.aliyun.com/document_detail/60750.html
    echo   - 腾讯云: https://cloud.tencent.com/document/product/1141/50332
    echo   - 网易云: http://hub-mirror.c.163.com
    echo.
    pause
    exit /b 1
)

echo 正在启动服务...
docker-compose -f !COMPOSE_FILE! up -d
if errorlevel 1 (
    echo ❌ 启动失败，请检查Docker配置
    pause
    exit /b 1
)

echo ✅ 服务启动完成
echo.

REM 等待服务启动
echo ⏳ 等待服务启动...
timeout /t 30 /nobreak >nul

REM 检查服务状态
echo 🔍 检查服务状态...
docker-compose -f !COMPOSE_FILE! ps

REM 检查API健康状态
echo.
echo 🏥 检查API健康状态...
set "api_ready=false"
for /l %%i in (1,1,12) do (
    echo ⏳ 等待API服务启动... ^(%%i/12^)
    timeout /t 15 /nobreak >nul
    curl -f http://localhost:8001/api/v1/health >nul 2>&1
    if not errorlevel 1 (
        echo ✅ API服务运行正常
        set "api_ready=true"
        goto :health_ok
    )
)

if "!api_ready!"=="false" (
    echo ⚠️ API服务启动超时，请检查日志
    echo.
    echo 🔍 查看日志命令：
    echo   docker-compose -f !COMPOSE_FILE! logs fedipr-api
    echo.
)

:health_ok

REM 显示服务信息
echo.
echo 🎉 部署完成！
echo ========================
echo 📊 服务访问地址：
echo   - API服务: http://localhost:8001
echo   - API文档: http://localhost:8001/docs
echo   - Prometheus: http://localhost:9090
echo   - Grafana: http://localhost:3000 ^(admin/admin^)
echo.
echo 🔧 管理命令：
echo   - 查看日志: docker-compose -f !COMPOSE_FILE! logs -f
echo   - 停止服务: docker-compose -f !COMPOSE_FILE! down
echo   - 重启服务: docker-compose -f !COMPOSE_FILE! restart
echo.
echo 📋 测试命令：
echo   - 运行测试: python test_system.py
echo   - 健康检查: curl http://localhost:8001/api/v1/health
echo.

REM 运行基本测试
echo 🧪 运行基本测试...
python --version >nul 2>&1
if not errorlevel 1 (
    python test_system.py
) else (
    echo ⚠️ Python未安装，跳过测试
)

echo.
echo ✅ 部署脚本执行完成！
echo.
echo 💡 提示：如果服务启动失败，请检查：
echo   1. Docker Desktop是否正常运行
echo   2. 端口8001、5432、6379、9090、3000是否被占用
echo   3. 网络连接是否正常
echo.
pause