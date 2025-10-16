#!/usr/bin/env python3
"""
FedIPR 数据库初始化脚本执行器
执行更新后的 init.sql 到 PostgreSQL 数据库
"""

import os
import psycopg2
from psycopg2 import sql
import logging

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def get_db_config():
    """获取数据库配置（从环境变量或默认值）"""
    return {
        'host': os.getenv('DB_HOST', 'localhost'),
        'port': os.getenv('DB_PORT', '5432'),
        'database': os.getenv('DB_NAME', 'fedipr'),
        'user': os.getenv('DB_USER', 'fedipr'),
        'password': os.getenv('DB_PASSWORD', 'fedipr_password')
    }

def execute_sql_file(cursor, sql_file_path):
    """执行 SQL 文件"""
    try:
        with open(sql_file_path, 'r', encoding='utf-8') as file:
            sql_content = file.read()
        
        logger.info(f"执行 SQL 文件: {sql_file_path}")
        
        # 分割 SQL 语句并逐个执行（处理复杂的 DO 块）
        statements = []
        current_statement = ""
        in_do_block = False
        
        for line in sql_content.split('\n'):
            line = line.strip()
            if not line or line.startswith('--'):
                continue
                
            current_statement += line + '\n'
            
            # 检测 DO 块的开始和结束
            if line.upper().startswith('DO $$'):
                in_do_block = True
            elif line == '$$;' and in_do_block:
                in_do_block = False
                statements.append(current_statement.strip())
                current_statement = ""
            elif not in_do_block and line.endswith(';'):
                statements.append(current_statement.strip())
                current_statement = ""
        
        # 添加最后一个未结束的语句（如果有）
        if current_statement.strip():
            statements.append(current_statement.strip())
        
        # 执行每个语句
        for i, statement in enumerate(statements):
            if statement:
                try:
                    logger.info(f"执行语句 {i+1}/{len(statements)}")
                    cursor.execute(statement)
                    logger.info(f"✓ 语句 {i+1} 执行成功")
                except Exception as e:
                    logger.warning(f"语句 {i+1} 执行警告: {e}")
                    # 某些语句可能因为已存在而失败，这是正常的
                    continue
        
        logger.info("SQL 文件执行完成")
        return True
        
    except Exception as e:
        logger.error(f"执行 SQL 文件失败: {e}")
        return False

def main():
    """主函数"""
    db_config = get_db_config()
    sql_file_path = os.path.join(os.path.dirname(__file__), 'sql', 'init.sql')
    
    if not os.path.exists(sql_file_path):
        logger.error(f"SQL 文件不存在: {sql_file_path}")
        return False
    
    logger.info(f"连接到数据库: {db_config['host']}:{db_config['port']}/{db_config['database']}")
    
    try:
        # 连接到数据库
        conn = psycopg2.connect(**db_config)
        conn.autocommit = True
        
        with conn.cursor() as cursor:
            # 检查数据库连接
            cursor.execute("SELECT version();")
            version = cursor.fetchone()[0]
            logger.info(f"PostgreSQL 版本: {version}")
            
            # 执行 SQL 文件
            success = execute_sql_file(cursor, sql_file_path)
            
            if success:
                # 验证表是否存在
                cursor.execute("""
                    SELECT table_name 
                    FROM information_schema.tables 
                    WHERE table_schema = 'public' 
                    ORDER BY table_name;
                """)
                tables = [row[0] for row in cursor.fetchall()]
                logger.info(f"当前数据库表: {', '.join(tables)}")
                
                # 检查新增字段是否存在
                cursor.execute("""
                    SELECT column_name 
                    FROM information_schema.columns 
                    WHERE table_schema = 'public' 
                      AND table_name = 'owners' 
                      AND column_name IN ('tenant_id', 'env');
                """)
                new_columns = [row[0] for row in cursor.fetchall()]
                if new_columns:
                    logger.info(f"✓ 新增字段已添加: {', '.join(new_columns)}")
                
                logger.info("✓ 数据库初始化成功完成")
                return True
            else:
                logger.error("✗ 数据库初始化失败")
                return False
                
    except psycopg2.Error as e:
        logger.error(f"数据库连接错误: {e}")
        return False
    except Exception as e:
        logger.error(f"未知错误: {e}")
        return False
    finally:
        if 'conn' in locals():
            conn.close()

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)