"""
系统配置文件
"""
import os
from typing import Dict, Any
from dataclasses import dataclass


@dataclass
class DatabaseConfig:
    """数据库配置"""
    host: str = os.getenv("DB_HOST", "localhost")
    port: int = int(os.getenv("DB_PORT", "5432"))
    name: str = os.getenv("DB_NAME", "fedipr")
    user: str = os.getenv("DB_USER", "fedipr")
    password: str = os.getenv("DB_PASSWORD", "fedipr_password")


@dataclass
class RedisConfig:
    """Redis配置"""
    host: str = os.getenv("REDIS_HOST", "localhost")
    port: int = int(os.getenv("REDIS_PORT", "6379"))
    password: str = os.getenv("REDIS_PASSWORD", "")


@dataclass
class SecurityConfig:
    """安全配置"""
    secret_key: str = os.getenv("SECRET_KEY", "your-secret-key-here")
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    verification_threshold: float = 0.8
    similarity_weight: float = 0.7
    signature_weight: float = 0.3


@dataclass
class WatermarkConfig:
    """水印配置"""
    default_num_bits: int = 20
    default_weight_type: str = "gamma"
    default_loss_type: str = "sign"
    default_loss_alpha: float = 0.2
    supported_architectures: list = None
    
    def __post_init__(self):
        if self.supported_architectures is None:
            self.supported_architectures = ["alexnet", "resnet"]


@dataclass
class LoggingConfig:
    """日志配置"""
    level: str = os.getenv("LOG_LEVEL", "INFO")
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    file_path: str = os.getenv("LOG_FILE", "logs/fedipr.log")


@dataclass
class SystemConfig:
    """系统配置"""
    # 服务配置
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "8001"))
    debug: bool = os.getenv("DEBUG", "False").lower() == "true"
    
    # 数据路径
    data_dir: str = os.getenv("DATA_DIR", "data")
    models_dir: str = os.getenv("MODELS_DIR", "models")
    logs_dir: str = os.getenv("LOGS_DIR", "logs")
    
    # 监控配置
    enable_metrics: bool = os.getenv("ENABLE_METRICS", "True").lower() == "true"
    metrics_port: int = int(os.getenv("METRICS_PORT", "9090"))
    
    # 其他配置
    max_file_size: int = int(os.getenv("MAX_FILE_SIZE", "100MB").replace("MB", "")) * 1024 * 1024
    allowed_extensions: list = None
    
    def __post_init__(self):
        if self.allowed_extensions is None:
            self.allowed_extensions = [".pth", ".pt", ".pkl", ".h5", ".onnx"]


class Settings:
    """系统设置"""
    
    def __init__(self):
        self.database = DatabaseConfig()
        self.redis = RedisConfig()
        self.security = SecurityConfig()
        self.watermark = WatermarkConfig()
        self.logging = LoggingConfig()
        self.system = SystemConfig()
    
    def get_database_url(self) -> str:
        """获取数据库连接URL"""
        return f"postgresql://{self.database.user}:{self.database.password}@{self.database.host}:{self.database.port}/{self.database.name}"
    
    def get_redis_url(self) -> str:
        """获取Redis连接URL"""
        if self.redis.password:
            return f"redis://:{self.redis.password}@{self.redis.host}:{self.redis.port}"
        return f"redis://{self.redis.host}:{self.redis.port}"
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "database": {
                "host": self.database.host,
                "port": self.database.port,
                "name": self.database.name,
                "user": self.database.user
            },
            "redis": {
                "host": self.redis.host,
                "port": self.redis.port
            },
            "security": {
                "algorithm": self.security.algorithm,
                "verification_threshold": self.security.verification_threshold
            },
            "watermark": {
                "default_num_bits": self.watermark.default_num_bits,
                "default_weight_type": self.watermark.default_weight_type,
                "supported_architectures": self.watermark.supported_architectures
            },
            "system": {
                "host": self.system.host,
                "port": self.system.port,
                "debug": self.system.debug
            }
        }


# 全局设置实例
settings = Settings()

