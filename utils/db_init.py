"""
数据库初始化工具
"""
import psycopg2
import logging
from datetime import datetime
from config.database import DATABASE_CONFIG, DB_INIT_SCRIPT
from app.services.user_service import user_db_service

logger = logging.getLogger(__name__)


class DatabaseInitializer:
    """数据库初始化类"""
    
    def __init__(self):
        self.db_config = DATABASE_CONFIG
    
    def create_database_if_not_exists(self):
        """创建数据库（如果不存在）"""
        try:
            # 连接到默认postgres数据库
            temp_config = self.db_config.copy()
            temp_config['database'] = 'postgres'
            
            with psycopg2.connect(**temp_config) as conn:
                conn.autocommit = True
                with conn.cursor() as cursor:
                    # 检查数据库是否存在
                    cursor.execute(
                        "SELECT 1 FROM pg_database WHERE datname = %s",
                        (self.db_config['database'],)
                    )
                    
                    if not cursor.fetchone():
                        # 创建数据库
                        cursor.execute(f"CREATE DATABASE {self.db_config['database']}")
                        logger.info(f"已创建数据库: {self.db_config['database']}")
                    else:
                        logger.info(f"数据库已存在: {self.db_config['database']}")
        
        except Exception as e:
            logger.error(f"创建数据库失败: {e}")
            raise
    
    def execute_init_script(self):
        """执行数据库初始化脚本"""
        try:
            # 读取初始化脚本
            with open(DB_INIT_SCRIPT, 'r', encoding='utf-8') as f:
                init_sql = f.read()
            
            # 执行初始化脚本
            with psycopg2.connect(**self.db_config) as conn:
                with conn.cursor() as cursor:
                    cursor.execute(init_sql)
                    conn.commit()
                    logger.info("数据库初始化脚本执行成功")
        
        except Exception as e:
            logger.error(f"执行初始化脚本失败: {e}")
            raise
    
    async def create_default_users(self):
        """创建默认用户"""
        try:
            default_users = [
                {
                    'username': 'admin',
                    'email': 'admin@fedipr.com',
                    'password': 'admin123',
                    'role': 'admin',
                    'organization': 'FedIPR System'
                },
                {
                    'username': 'client1',
                    'email': 'client1@example.com',
                    'password': 'client123',
                    'role': 'client',
                    'organization': 'Example Corp'
                },
                {
                    'username': 'server1',
                    'email': 'server1@example.com',
                    'password': 'server123',
                    'role': 'server',
                    'organization': 'FedIPR System'
                }
            ]
            
            for user_data in default_users:
                result = await user_db_service.create_user(user_data)
                if result['success']:
                    logger.info(f"已创建默认用户: {user_data['username']}")
                else:
                    if "已存在" in result['message']:
                        logger.info(f"默认用户已存在: {user_data['username']}")
                    else:
                        logger.error(f"创建默认用户失败: {user_data['username']} - {result['message']}")
        
        except Exception as e:
            logger.error(f"创建默认用户失败: {e}")
            raise
    
    async def initialize_database(self):
        """完整的数据库初始化"""
        try:
            logger.info("开始数据库初始化...")
            
            # 创建数据库
            self.create_database_if_not_exists()
            
            # 执行初始化脚本
            self.execute_init_script()
            
            # 创建默认用户
            await self.create_default_users()
            
            logger.info("数据库初始化完成")
            
        except Exception as e:
            logger.error(f"数据库初始化失败: {e}")
            raise


# 全局数据库初始化器实例
db_initializer = DatabaseInitializer()


if __name__ == "__main__":
    import asyncio
    
    # 设置日志
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 运行数据库初始化
    asyncio.run(db_initializer.initialize_database())