@echo off
chcp 65001 >nul
echo ========================================
echo FedIPR 联邦学习系统启动器
echo ========================================
echo.

echo 正在检查Python环境...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo 错误：未找到Python环境，请先安装Python
    pause
    exit /b 1
)

echo 正在检查依赖包...
pip show fastapi >nul 2>&1
if %errorlevel% neq 0 (
    echo 正在安装依赖包...
    pip install -r requirements.txt
    if %errorlevel% neq 0 (
        echo 错误：依赖包安装失败
        pause
        exit /b 1
    )
)

echo 正在检查PostgreSQL环境...
where psql >nul 2>&1
if %errorlevel% neq 0 (
    echo 警告：未检测到PostgreSQL命令行工具
    echo 请确保PostgreSQL已安装并正在运行
    echo.
)

echo 设置环境变量...
set DB_HOST=localhost
set DB_PORT=5432
set DB_NAME=fedipr
set DB_USER=postgres
set DB_PASSWORD=password

echo.
echo ========================================
echo 启动FedIPR系统
echo ========================================
echo 数据库地址: %DB_HOST%:%DB_PORT%
echo 数据库名称: %DB_NAME%
echo Web地址: http://localhost:8001
echo ========================================
echo.

echo 启动系统中...
python start_system_with_db.py

echo.
echo 系统已退出
pause