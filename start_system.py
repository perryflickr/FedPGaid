"""
FedIPR 系统启动脚本
启动前端Web应用和后端API服务
"""

import os
import sys
import subprocess
import time
import signal
import threading
import webbrowser
import socket
from pathlib import Path

# 获取项目根目录
BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"
APP_DIR = BASE_DIR / "app"

def print_banner():
    """打印启动横幅"""
    banner = """
    ╔══════════════════════════════════════════════════════════════╗
    ║                      FedIPR 系统启动                        ║
    ║          基于水印的联邦学习模型所有权验证系统                ║
    ╚══════════════════════════════════════════════════════════════╝
    """
    print(banner)

def check_dependencies():
    """检查依赖是否安装"""
    print("🔍 检查系统依赖...")
    
    # 检查Python版本
    python_version = sys.version_info
    if python_version.major < 3 or python_version.minor < 8:
        print("❌ 需要Python 3.8或更高版本")
        return False
    print(f"✅ Python版本: {python_version.major}.{python_version.minor}.{python_version.micro}")
    
    # 检查必要的包
    try:
        import torch
        import fastapi
        import uvicorn
        import jinja2
        print("✅ 核心依赖检查通过")
        return True
    except ImportError as e:
        print(f"❌ 缺少依赖: {e}")
        print("请运行: pip install -r requirements.txt")
        return False


def setup_environment():
    """设置环境变量"""
    print("⚙️ 设置环境变量...")
    
    # 设置Python路径
    os.environ["PYTHONPATH"] = str(BASE_DIR)
    
    # 设置日志级别
    if "LOG_LEVEL" not in os.environ:
        os.environ["LOG_LEVEL"] = "INFO"
    
    print("✅ 环境变量设置完成")


def wait_for_server(host="localhost", port=8001, timeout=60):
    """等待服务器启动"""
    print(f"⏳ 等待服务器启动 ({host}:{port})...")
    
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            with socket.create_connection((host, port), timeout=2):
                # 额外等待一点时间确保服务完全就绪
                time.sleep(1)
                print("✅ 服务器已启动")
                return True
        except (ConnectionRefusedError, OSError):
            time.sleep(2)  # 增加等待间隔
    
    print("❌ 服务器启动超时")
    return False


def open_browser():
    """打开浏览器"""
    port = int(os.environ.get("PORT", "8001"))
    url = f"http://localhost:{port}"
    print(f"🌐 打开浏览器: {url}")
    
    try:
        webbrowser.open(url)
        print("✅ 浏览器已打开")
    except Exception as e:
        print(f"⚠️ 无法自动打开浏览器: {e}")
        print(f"请手动访问: {url}")


def show_startup_info():
    """显示启动信息"""
    port = os.environ.get("PORT", "8001")
    info = f"""
    🎉 FedIPR 系统启动成功！
    
    📍 访问地址:
    ├─ 🖥️  主应用界面: http://localhost:{port}
    ├─ 📚 API文档:     http://localhost:{port}/docs
    ├─ 🔧 API接口:     http://localhost:{port}/api/v1
    └─ ❤️  健康检查:   http://localhost:{port}/api/v1/health
    
    � 使用提示:
    ├─ 使用Web界面进行水印管理和模型验证
    ├─ 查看API文档了解接口详情
    ├─ 按 Ctrl+C 停止服务
    └─ 查看终端输出了解系统状态
    
    �🚀 开始使用FedIPR吧！
    """
    print(info)


def start_system():
    """启动系统"""
    try:
        # 打印横幅
        print_banner()
        
        # 检查依赖
        if not check_dependencies():
            return False
        
        # 设置环境
        setup_environment()
        
        # 启动FastAPI服务
        print("🚀 启动API服务...")
        
        # 使用Popen以便可以在后台运行并监控
        port = os.environ.get("PORT", "8001")
        cmd = [
            sys.executable, "-m", "uvicorn",
            "app.main:app",
            "--host", "0.0.0.0",
            "--port", port,
            "--reload",
            "--reload-dir", str(APP_DIR),
            "--reload-dir", str(FRONTEND_DIR)
        ]
        
        print(f"执行命令: {' '.join(cmd)}")
        
        # 启动服务器进程
        process = subprocess.Popen(
            cmd,
            cwd=BASE_DIR,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            bufsize=1
        )
        
        # 等待服务器启动
        if wait_for_server(port=int(port)):
            show_startup_info()
            
            # 延迟打开浏览器
            time.sleep(2)
            open_browser()
            
            # 监控服务器输出
            try:
                for line in iter(process.stdout.readline, ''):
                    if line:
                        print(f"[SERVER] {line.strip()}")
            except KeyboardInterrupt:
                print("\n🛑 正在停止服务...")
                process.terminate()
                process.wait()
                print("✅ 服务已停止")
        else:
            print("❌ 服务器启动失败")
            process.terminate()
            return False
            
    except KeyboardInterrupt:
        print("\n🛑 系统已停止")
    except Exception as e:
        print(f"❌ 启动失败: {e}")
        return False
    
    return True


def check_system_status():
    """检查系统状态"""
    try:
        # 使用socket检查连接而不是requests
        port = int(os.environ.get("PORT", "8001"))
        with socket.create_connection(("localhost", port), timeout=5):
            print("✅ 系统运行正常")
            return True
    except (ConnectionRefusedError, OSError):
        print("❌ 系统未运行")
        return False


def main():
    """主函数"""
    if len(sys.argv) > 1 and sys.argv[1] == "status":
        # 检查系统状态
        check_system_status()
    else:
        # 启动系统
        start_system()


if __name__ == "__main__":
    main()

