"""
数据库配置文件
"""
import os
import psycopg2
from typing import Dict, Any

# 数据库配置
DATABASE_CONFIG: Dict[str, Any] = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', '5432')),
    'database': os.getenv('DB_NAME', 'fedipr'),
    'user': os.getenv('DB_USER', 'fedipr'),
    'password': os.getenv('DB_PASSWORD', 'fedipr_password'),
    'options': '-c client_encoding=utf8'
}

# 数据库连接池配置
DB_POOL_CONFIG = {
    'minconn': int(os.getenv('DB_POOL_MIN', '1')),
    'maxconn': int(os.getenv('DB_POOL_MAX', '10')),
    'host': DATABASE_CONFIG['host'],
    'port': DATABASE_CONFIG['port'],
    'database': DATABASE_CONFIG['database'],
    'user': DATABASE_CONFIG['user'],
    'password': DATABASE_CONFIG['password'],
    'options': DATABASE_CONFIG['options']
}

# 数据库初始化脚本路径
DB_INIT_SCRIPT = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'sql', 'init.sql')

def get_db_url() -> str:
    """获取数据库连接URL"""
    return f"postgresql://{DATABASE_CONFIG['user']}:{DATABASE_CONFIG['password']}@{DATABASE_CONFIG['host']}:{DATABASE_CONFIG['port']}/{DATABASE_CONFIG['database']}"

def get_db_connection():
    """获取数据库连接"""
    return psycopg2.connect(**DATABASE_CONFIG)

def validate_db_config() -> bool:
    """验证数据库配置"""
    required_keys = ['host', 'port', 'database', 'user', 'password']
    for key in required_keys:
        if not DATABASE_CONFIG.get(key):
            return False
    return True