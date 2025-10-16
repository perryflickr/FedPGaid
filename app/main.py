"""
主应用程序入口
"""
from fastapi import FastAPI, HTTPException, Request, Depends, Cookie
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import logging
import uvicorn
from contextlib import asynccontextmanager
import os
from pathlib import Path
from typing import Optional

from .api.endpoints import router
from .api.models import ErrorResponse
from .services.user_service import UserDatabaseService

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用程序生命周期管理
    """
    # 启动时执行
    logger.info("FedIPR系统启动中...")
    yield
    # 关闭时执行
    logger.info("FedIPR系统关闭中...")


# 获取项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

# 创建FastAPI应用
app = FastAPI(
    title="FedIPR - 基于水印的联邦学习模型所有权验证系统",
    description="""
    ## 系统概述
    
    基于水印的联邦学习模型所有权验证系统，提供以下核心功能：
    
    ### 🎯 核心功能
    - **水印生成**: 为模型生成唯一的水印标识
    - **水印嵌入**: 将水印嵌入到模型参数中
    - **所有权验证**: 验证模型的所有权归属
    - **证据链管理**: 提供完整的验证证据链
    
    ### 🔧 技术特性
    - **标准化API**: RESTful接口，OpenAPI 3.0规范
    - **安全可靠**: 数字签名，加密保护
    - **可扩展性**: 模块化设计，支持多种验证方式
    - **审计追踪**: 完整的证据链和审计日志
    
    ### 📋 使用场景
    - 联邦学习模型知识产权保护
    - 模型所有权争议解决
    - 模型分发和授权管理
    - 学术研究和商业应用中的模型保护
    """,
    version="1.0.0",
    contact={
        "name": "FedIPR Team",
        "email": "contact@fedipr.com",
    },
    license_info={
        "name": "MIT License",
        "url": "https://opensource.org/licenses/MIT",
    },
    lifespan=lifespan
)

# 配置静态文件服务
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR / "static")), name="static")
    templates = Jinja2Templates(directory=str(FRONTEND_DIR / "templates"))
else:
    logger.warning(f"前端目录不存在: {FRONTEND_DIR}")
    templates = None

# 初始化用户数据库服务
user_db_service = UserDatabaseService()

# 身份验证依赖项
async def get_current_user(fedipr_session: Optional[str] = Cookie(None)):
    """
    从Cookie中验证用户会话
    """
    if not fedipr_session:
        return None
    
    try:
        session_user = await user_db_service.validate_session(fedipr_session)
        return session_user
    except Exception as e:
        logger.error(f"验证会话失败: {str(e)}")
        return None

# 添加CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境中应该限制具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(router, prefix="/api/v1", tags=["FedIPR API"])


@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """
    全局HTTP异常处理器
    """
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=exc.detail,
            timestamp=exc.detail
        ).dict()
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """
    全局异常处理器
    """
    logger.error(f"未处理的异常: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content=ErrorResponse(
            error="内部服务器错误",
            detail=str(exc),
            timestamp="2024-01-01T00:00:00Z"
        ).dict()
    )


@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    """
    前端应用主页 - 检查身份验证状态
    """
    # 从Cookie中获取会话信息
    fedipr_session = request.cookies.get("fedipr_session")
    
    if not fedipr_session:
        # 没有会话Cookie，重定向到登录页面
        return RedirectResponse(url="/login.html", status_code=302)
    
    try:
        # 验证会话有效性
        session_user = await user_db_service.validate_session(fedipr_session)
        if not session_user:
            # 会话无效，重定向到登录页面
            response = RedirectResponse(url="/login.html", status_code=302)
            response.delete_cookie("fedipr_session")
            return response
        
        # 会话有效，显示主应用界面
        if templates:
            return templates.TemplateResponse("index.html", {
                "request": request,
                "user": session_user
            })
        else:
            return HTMLResponse(f"""
                <html>
                    <head><title>FedIPR</title></head>
                    <body>
                        <h1>FedIPR - 联邦学习模型所有权验证系统</h1>
                        <p>欢迎, {session_user.get('username', '用户')}!</p>
                        <p>前端界面正在构建中...</p>
                        <p><a href="/docs">访问API文档</a></p>
                        <p><a href="/api/v1/auth/logout">退出登录</a></p>
                    </body>
                </html>
            """)
    except Exception as e:
        logger.error(f"验证会话时出错: {str(e)}")
        # 发生错误，重定向到登录页面
        response = RedirectResponse(url="/login.html", status_code=302)
        response.delete_cookie("fedipr_session")
        return response


@app.get("/login.html", response_class=HTMLResponse)
async def login_page(request: Request):
    """
    用户登录页面
    """
    if templates:
        return templates.TemplateResponse("login.html", {"request": request})
    else:
        return HTMLResponse("""
            <html>
                <head><title>FedIPR - 登录</title></head>
                <body>
                    <h1>用户登录</h1>
                    <p>登录页面正在构建中...</p>
                    <p><a href="/">返回主页</a></p>
                </body>
            </html>
        """)


@app.get("/server_login.html", response_class=HTMLResponse)
async def server_login_page(request: Request):
    """
    服务器端登录/注册页面
    """
    if templates:
        return templates.TemplateResponse("server_login.html", {"request": request})
    else:
        return HTMLResponse(
            """
            <html>
                <head><title>FedIPR - 服务器登录</title></head>
                <body>
                    <h1>服务器登录</h1>
                    <p>服务器登录页面正在构建中...</p>
                    <p><a href="/">返回主页</a></p>
                </body>
            </html>
            """
        )


@app.get("/server_register.html", response_class=HTMLResponse)
async def server_register_page(request: Request):
    """
    服务器账户注册页面
    """
    if templates:
        return templates.TemplateResponse("server_register.html", {"request": request})
    else:
        return HTMLResponse(
            """
            <html>
                <head><title>FedIPR - 服务器注册</title></head>
                <body>
                    <h1>服务器注册</h1>
                    <p>服务器注册页面正在构建中...</p>
                    <p><a href="/login.html">返回登录页面</a></p>
                </body>
            </html>
            """
        )


@app.get("/server_train.html", response_class=HTMLResponse)
async def server_train_page(request: Request):
    """
    服务器端联邦训练管理页面
    """
    if templates:
        return templates.TemplateResponse("server_train.html", {"request": request})
    else:
        return HTMLResponse(
            """
            <html>
                <head><title>FedIPR - 服务器联邦训练</title></head>
                <body>
                    <h1>服务器联邦训练管理</h1>
                    <p>服务器联邦训练页面正在构建中...</p>
                    <p><a href="/">返回主页</a></p>
                </body>
            </html>
            """
        )


@app.get("/api/v1")
async def api_info():
    """
    API信息
    """
    return {
        "name": "FedIPR API",
        "version": "1.0.0",
        "description": "基于水印的联邦学习模型所有权验证系统API",
        "endpoints": {
            "health": "/api/v1/health",
            "watermark": "/api/v1/watermark",
            "verification": "/api/v1/verification",
            "models": "/api/v1/models",
            "owners": "/api/v1/owners",
            "stats": "/api/v1/stats"
        }
    }


if __name__ == "__main__":
    """仅在作为脚本运行时启动开发服务器。
    去掉 reload=True 以避免测试脚本 / 子进程触发多实例或 Ctrl+C 造成的重复 KeyboardInterrupt。
    如需热重载，可在命令行外部显式使用: 
        python -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
    """
    port = int(os.environ.get("PORT", "8001"))
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=port,
        reload=False,
        log_level="info"
    )

