"""
FedIPR 系统启动脚本
包含数据库初始化和系统启动
"""
import asyncio
import logging
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils.db_init import db_initializer
from config.database import validate_db_config
from app.main import app
import uvicorn

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


async def startup_system():
    """启动系统"""
    try:
        logger.info("=" * 50)
        logger.info("FedIPR 联邦学习系统启动")
        logger.info("=" * 50)
        
        # 1. 验证数据库配置
        logger.info("1. 验证数据库配置...")
        if not validate_db_config():
            logger.error("数据库配置无效，请检查环境变量或配置文件")
            return False
        
        logger.info("   ✓ 数据库配置有效")
        
        # 2. 初始化数据库
        logger.info("2. 初始化数据库...")
        try:
            await db_initializer.initialize_database()
            logger.info("   ✓ 数据库初始化完成")
        except Exception as e:
            logger.error(f"   ✗ 数据库初始化失败: {e}")
            return False
        
        # 3. 启动Web服务
        logger.info("3. 启动Web服务...")
        port = int(os.environ.get("PORT", "8001"))
        logger.info(f"   服务地址: http://localhost:{port}")
        logger.info(f"   管理面板: http://localhost:{port}")
        logger.info(f"   API文档: http://localhost:{port}/docs")
        logger.info("=" * 50)
        logger.info("系统启动完成！")
        logger.info("=" * 50)
        
        return True
        
    except Exception as e:
        logger.error(f"系统启动失败: {e}")
        return False


def main():
    """主函数"""
    try:
        # 运行启动流程
        success = asyncio.run(startup_system())
        
        if success:
            port = int(os.environ.get("PORT", "8001"))
            # 启动FastAPI服务器
            uvicorn.run(
                "app.main:app",
                host="0.0.0.0",
                port=port,
                reload=True,
                log_level="info"
            )
        else:
            logger.error("系统启动失败，退出")
            sys.exit(1)
            
    except KeyboardInterrupt:
        logger.info("接收到退出信号，正在关闭系统...")
    except Exception as e:
        logger.error(f"系统运行异常: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()