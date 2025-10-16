"""
用户数据库服务
"""
import logging
import uuid
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import psycopg2
from psycopg2.extras import RealDictCursor
import bcrypt
import os

logger = logging.getLogger(__name__)


class UserDatabaseService:
    """用户数据库服务类"""
    
    def __init__(self):
        self.db_config = {
            'host': os.getenv('DB_HOST', 'localhost'),
            'port': int(os.getenv('DB_PORT', '5432')),
            'database': os.getenv('DB_NAME', 'fedipr'),
            'user': os.getenv('DB_USER', 'fedipr'),
            'password': os.getenv('DB_PASSWORD', 'fedipr_password')
        }
        # 允许通过环境变量禁用数据库（本地快速开发/演示）
        self.db_disabled = os.getenv('DB_DISABLED', '0') in ('1', 'true', 'True')
    
    def get_connection(self):
        """获取数据库连接"""
        try:
            if self.db_disabled:
                raise RuntimeError("数据库被 DB_DISABLED=1 禁用（开发模式）")
            conn = psycopg2.connect(**self.db_config)
            return conn
        except Exception as e:
            logger.error(f"数据库连接失败: {e}")
            raise
    
    def hash_password(self, password: str) -> str:
        """哈希密码"""
        salt = bcrypt.gensalt()
        return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')
    
    def verify_password(self, password: str, hashed_password: str) -> bool:
        """验证密码"""
        return bcrypt.checkpw(password.encode('utf-8'), hashed_password.encode('utf-8'))
    
    async def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """创建新用户"""
        try:
            if self.db_disabled:
                # 直接返回模拟成功结果
                return {
                    'success': True,
                    'message': '用户创建成功（DB禁用-模拟）',
                    'user_id': str(uuid.uuid4())
                }
            with self.get_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                    # 检查用户名是否已存在
                    cursor.execute(
                        "SELECT id FROM users WHERE username = %s OR email = %s",
                        (user_data['username'], user_data['email'])
                    )
                    existing_user = cursor.fetchone()
                    
                    if existing_user:
                        return {
                            'success': False,
                            'message': '用户名或邮箱已存在'
                        }
                    
                    # 创建新用户
                    user_id = str(uuid.uuid4())
                    hashed_password = self.hash_password(user_data['password'])
                    
                    cursor.execute("""
                        INSERT INTO users (
                            id, username, email, password_hash, role, organization, status,
                            contact, purpose
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """, (
                        user_id,
                        user_data['username'],
                        user_data['email'],
                        hashed_password,
                        user_data['role'],
                        user_data.get('organization'),
                        user_data.get('status', 'active'),
                        user_data.get('contact'),
                        user_data.get('purpose')
                    ))
                    
                    conn.commit()
                    
                    return {
                        'success': True,
                        'message': '用户创建成功',
                        'user_id': user_id
                    }
                    
        except Exception as e:
            logger.error(f"创建用户失败: {e}")
            return {
                'success': False,
                'message': f'创建用户失败: {str(e)}'
            }
    
    async def authenticate_user(self, username: str, password: str) -> Dict[str, Any]:
        """用户认证"""
        try:
            if self.db_disabled:
                # 返回模拟用户，任何用户名/密码均通过，仅用于开发演示
                fake_user_id = str(uuid.uuid4())
                now = datetime.utcnow().isoformat()
                return {
                    'success': True,
                    'message': '登录成功（DB禁用-模拟）',
                    'user': {
                        'user_id': fake_user_id,
                        'username': username,
                        'email': f'{username}@example.com',
                        'role': 'client',
                        'organization': 'DevOrg',
                        'status': 'active',
                        'created_at': now,
                        'last_login': now
                    }
                }
            with self.get_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                    # 查找用户
                    cursor.execute("""
                        SELECT id, username, email, password_hash, role, organization, 
                               status, created_at, last_login, login_attempts, locked_until
                        FROM users 
                        WHERE username = %s
                    """, (username,))
                    
                    user = cursor.fetchone()
                    
                    if not user:
                        return {
                            'success': False,
                            'message': '用户名或密码错误'
                        }
                    
                    # 检查用户状态
                    if user['status'] != 'active':
                        return {
                            'success': False,
                            'message': '账户已被禁用'
                        }
                    
                    # 检查是否被锁定
                    if user['locked_until'] and user['locked_until'] > datetime.utcnow():
                        return {
                            'success': False,
                            'message': '账户已被锁定，请稍后再试'
                        }
                    
                    # 验证密码
                    if self.verify_password(password, user['password_hash']):
                        # 密码正确，更新登录信息
                        cursor.execute("""
                            UPDATE users 
                            SET last_login = %s, login_attempts = 0, locked_until = NULL
                            WHERE id = %s
                        """, (datetime.utcnow(), user['id']))
                        
                        conn.commit()
                        
                        return {
                            'success': True,
                            'message': '登录成功',
                            'user': {
                                'user_id': user['id'],
                                'username': user['username'],
                                'email': user['email'],
                                'role': user['role'],
                                'organization': user['organization'],
                                'status': user['status'],
                                'created_at': user['created_at'],
                                'last_login': datetime.utcnow()
                            }
                        }
                    else:
                        # 密码错误，增加失败次数
                        new_attempts = user['login_attempts'] + 1
                        locked_until = None
                        
                        # 如果失败次数超过5次，锁定账户30分钟
                        if new_attempts >= 5:
                            locked_until = datetime.utcnow() + timedelta(minutes=30)
                        
                        cursor.execute("""
                            UPDATE users 
                            SET login_attempts = %s, locked_until = %s
                            WHERE id = %s
                        """, (new_attempts, locked_until, user['id']))
                        
                        conn.commit()
                        
                        return {
                            'success': False,
                            'message': '用户名或密码错误'
                        }
                        
        except Exception as e:
            logger.error(f"用户认证失败: {e}")
            return {
                'success': False,
                'message': f'认证失败: {str(e)}'
            }
    
    async def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """根据用户ID获取用户信息"""
        try:
            if self.db_disabled:
                now = datetime.utcnow().isoformat()
                return {
                    'user_id': user_id,
                    'username': 'devuser',
                    'email': 'dev@example.com',
                    'role': 'client',
                    'organization': 'DevOrg',
                    'status': 'active',
                    'created_at': now,
                    'last_login': now
                }
            with self.get_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                    cursor.execute("""
                        SELECT id, username, email, role, organization, 
                               status, created_at, last_login
                        FROM users 
                        WHERE id = %s AND status = 'active'
                    """, (user_id,))
                    
                    user = cursor.fetchone()
                    
                    if user:
                        return {
                            'user_id': user['id'],
                            'username': user['username'],
                            'email': user['email'],
                            'role': user['role'],
                            'organization': user['organization'],
                            'status': user['status'],
                            'created_at': user['created_at'],
                            'last_login': user['last_login']
                        }
                    
                    return None
                    
        except Exception as e:
            logger.error(f"获取用户信息失败: {e}")
            return None
    
    async def create_session(self, user_id: str, token_hash: str, expires_at: datetime, 
                           ip_address: Optional[str] = None, user_agent: Optional[str] = None) -> bool:
        """创建用户会话"""
        try:
            if self.db_disabled:
                # 跳过持久化，视为创建成功
                return True
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute("""
                        INSERT INTO user_sessions (user_id, token_hash, expires_at, ip_address, user_agent)
                        VALUES (%s, %s, %s, %s, %s)
                    """, (user_id, token_hash, expires_at, ip_address, user_agent))
                    
                    conn.commit()
                    return True
                    
        except Exception as e:
            logger.error(f"创建会话失败: {e}")
            return False
    
    async def validate_session(self, token_hash: str) -> Optional[Dict[str, Any]]:
        """验证会话"""
        try:
            if self.db_disabled:
                # 返回一个固定的开发会话，便于前端无需DB即可进入主页面
                now = datetime.utcnow().isoformat()
                return {
                    'user_id': str(uuid.uuid4()),
                    'username': 'devuser',
                    'email': 'dev@example.com',
                    'role': 'client',
                    'organization': 'DevOrg',
                    'status': 'active',
                    'created_at': now,
                    'last_login': now
                }
            with self.get_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                    cursor.execute("""
                        SELECT s.user_id, s.expires_at, u.username, u.email, u.role, 
                               u.organization, u.status, u.created_at, u.last_login
                        FROM user_sessions s
                        JOIN users u ON s.user_id = u.id
                        WHERE s.token_hash = %s AND s.expires_at > %s AND u.status = 'active'
                    """, (token_hash, datetime.utcnow()))
                    
                    session = cursor.fetchone()
                    
                    if session:
                        # 更新会话最后访问时间
                        cursor.execute("""
                            UPDATE user_sessions 
                            SET last_accessed = %s 
                            WHERE token_hash = %s
                        """, (datetime.utcnow(), token_hash))
                        
                        conn.commit()
                        
                        return {
                            'user_id': session['user_id'],
                            'username': session['username'],
                            'email': session['email'],
                            'role': session['role'],
                            'organization': session['organization'],
                            'status': session['status'],
                            'created_at': session['created_at'],
                            'last_login': session['last_login']
                        }
                    
                    return None
                    
        except Exception as e:
            logger.error(f"验证会话失败: {e}")
            return None
    
    async def delete_session(self, token_hash: str):
        """删除指定的会话"""
        try:
            if self.db_disabled:
                return True
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute("""
                        DELETE FROM user_sessions 
                        WHERE token_hash = %s
                    """, (token_hash,))
                    
                    deleted_count = cursor.rowcount
                    conn.commit()
                    
                    logger.info(f"删除了会话: {token_hash[:8]}...")
                    return deleted_count > 0
                    
        except Exception as e:
            logger.error(f"删除会话失败: {e}")
            return False
    
    async def cleanup_expired_sessions(self):
        """清理过期会话"""
        try:
            if self.db_disabled:
                return 0
            with self.get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute("""
                        DELETE FROM user_sessions 
                        WHERE expires_at < %s
                    """, (datetime.utcnow(),))
                    
                    deleted_count = cursor.rowcount
                    conn.commit()
                    
                    logger.info(f"清理了 {deleted_count} 个过期会话")
                    return deleted_count
                    
        except Exception as e:
            logger.error(f"清理过期会话失败: {e}")
            return 0


# 全局用户数据库服务实例
user_db_service = UserDatabaseService()