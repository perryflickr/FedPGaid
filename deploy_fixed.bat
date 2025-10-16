@echo off
chcp 65001 >nul 2>&1
setlocal enabledelayedexpansion

REM FedIPR系统部署脚本 (Windows版本)

echo.
echo 🚀 FedIPR系统部署脚本
echo ========================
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

REM 检查Docker Compose是否安装
docker-compose --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Docker Compose未安装，请先安装Docker Compose
    echo.
    echo Docker Compose通常随Docker Desktop一起安装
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

REM 构建和启动服务
echo 🏗️ 正在构建和启动服务...
echo.
echo 正在停止现有服务...
docker-compose down --remove-orphans >nul 2>&1

echo 正在构建镜像...
docker-compose build --no-cache
if errorlevel 1 (
    echo.
    echo ❌ 构建失败，可能的原因：
    echo   1. 网络连接问题，无法拉取基础镜像
    echo   2. Dockerfile配置错误
    echo   3. 磁盘空间不足
    echo.
    echo 💡 解决建议：
    echo   - 检查网络连接
    echo   - 配置Docker镜像源（如阿里云、腾讯云等）
    echo   - 检查磁盘空间
    echo.
    pause
    exit /b 1
)

echo 正在启动服务...
docker-compose up -d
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
docker-compose ps

REM 检查API健康状态
echo.
echo 🏥 检查API健康状态...
set "api_ready=false"
for /l %%i in (1,1,10) do (
    echo ⏳ 等待API服务启动... ^(%%i/10^)
    timeout /t 10 /nobreak >nul
    curl -f http://localhost:8001/api/v1/health >nul 2>&1
    if not errorlevel 1 (
        echo ✅ API服务运行正常
        set "api_ready=true"
        goto :health_ok
    )
)

if "!api_ready!"=="false" (
    echo ⚠️ API服务启动超时，请检查日志
    echo 可以运行: docker-compose logs 查看详细日志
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
echo   - 查看日志: docker-compose logs -f
echo   - 停止服务: docker-compose down
echo   - 重启服务: docker-compose restart
echo   - 更新服务: docker-compose pull ^&^& docker-compose up -d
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
pause