# 在 Windows 上将 FedIPR 作为服务常驻运行

本指南提供两种方式在 Windows 上让 FedIPR 后端常驻运行：

- 使用 PM2（推荐，跨平台，适合开发/测试/小规模部署）
- 使用 Windows 服务（NSSM 或 sc.exe，适合生产环境）

## 方式一：使用 PM2 常驻

前提：已安装 Node.js 和 PM2

1) 安装 PM2（仅需一次）
- 以管理员 PowerShell 或 CMD 执行：
  npm install -g pm2

2) 在项目根目录使用提供的 PM2 配置启动
- 执行：
  pm2 start ecosystem.config.js

3) 查看状态与日志
- pm2 status
- pm2 logs fedipr-api

4) 开机自启（可选）
- pm2 save
- pm2 startup
  按提示复制并执行生成的命令，然后再执行 pm2 save

默认端口已配置为 8001，如需变更：编辑 ecosystem.config.js 的 env.PORT。

## 方式二：注册为 Windows 服务

推荐使用 NSSM（Non-Sucking Service Manager）注册 Python 脚本为服务。

1) 下载 NSSM（https://nssm.cc/download）并解压，例如到 C:\tools\nssm

2) 以管理员身份打开 CMD，执行以下命令创建服务：

nssm install FedIPR

在弹出的窗口中设置：
- Application path: 指向你的 Python 可执行文件，例如 C:\Python39\python.exe
- Startup directory: 指向项目根目录，例如 C:\code-space\FedIPR-master\FedIPR-system
- Arguments: start_system.py

切换到“Environment”标签，添加：
- PORT=8001
- PYTHONPATH=%StartupDirectory%
- LOG_LEVEL=info

点击“Install service”。

3) 启动/停止服务：
- nssm start FedIPR
- nssm stop FedIPR

4) 查看日志：
可在服务属性中设置 stdout/stderr 日志路径，或使用系统事件查看器。

### 使用内置 sc.exe 注册（备选）

注意：sc.exe 直接运行 Python 脚本较繁琐，建议优先 NSSM。若需使用 sc.exe，可将 Python 与脚本包装为一个 bat 文件：

创建 run_fedipr_service.bat（示例请置于项目根目录）：

@echo off
set PORT=8001
set LOG_LEVEL=info
set PYTHONPATH=%~dp0
"%~dp0venv\Scripts\python.exe" "%~dp0start_system.py"

然后以管理员执行：

sc create FedIPR binPath= "cmd.exe /c C:\code-space\FedIPR-master\FedIPR-system\run_fedipr_service.bat" start= auto
sc start FedIPR

如需删除：
- sc stop FedIPR
- sc delete FedIPR

---

问题排查：
- 端口冲突：确认 8001 未被占用，或在配置中改为其他端口并同步更新 docker/前端配置。
- 权限问题：以管理员权限注册或启动服务。
- Python 环境：确保使用与项目依赖匹配的 Python 解释器（虚拟环境或系统 Python）。
