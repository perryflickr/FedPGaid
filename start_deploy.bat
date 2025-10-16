@echo off
REM 设置控制台编码为UTF-8
chcp 65001 >nul

REM 设置控制台字体（如果需要）
reg add "HKEY_CURRENT_USER\Console" /v FaceName /t REG_SZ /d "Consolas" /f >nul 2>&1

echo.
echo 选择部署方式：
echo 1. 标准部署 (使用原始配置)
echo 2. 中国网络优化部署 (推荐，使用镜像加速)
echo 3. 修复版部署 (解决编码问题)
echo.
set /p choice="请选择 (1-3): "

if "%choice%"=="1" (
    echo 使用标准部署...
    call deploy.bat
) else if "%choice%"=="2" (
    echo 使用中国网络优化部署...
    call deploy_china.bat
) else if "%choice%"=="3" (
    echo 使用修复版部署...
    call deploy_fixed.bat
) else (
    echo 默认使用中国网络优化部署...
    call deploy_china.bat
)

pause