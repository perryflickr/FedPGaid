"""
区块链相关数据模型
"""

from datetime import datetime
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from enum import Enum


class TransactionType(str, Enum):
    """交易类型枚举"""
    TASK_REGISTRATION = "task_registration"  # 任务注册
    PARAMETER_UPLOAD = "parameter_upload"    # 参数上传
    PARAMETER_DOWNLOAD = "parameter_download"  # 参数下载
    VERIFICATION_PROOF = "verification_proof"  # 验证证明


class ParticipantRole(str, Enum):
    """参与者角色枚举"""
    SERVER = "server"      # 服务器
    CLIENT = "client"      # 客户端


class TrainingTask(BaseModel):
    """训练任务模型"""
    task_id: str = Field(..., description="任务ID")
    model_id: str = Field(..., description="模型ID")
    owner_id: str = Field(..., description="所有者ID")
    participants: List[str] = Field(default=[], description="参与客户端ID列表")
    watermark_config: Dict[str, Any] = Field(default={}, description="水印配置")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="创建时间")
    blockchain_tx_hash: Optional[str] = Field(None, description="区块链交易哈希")
    
    class Config:
        json_encoders = {
            datetime: lambda dt: dt.isoformat()
        }


class ParameterRecord(BaseModel):
    """参数传输记录模型"""
    record_id: str = Field(..., description="记录ID")
    task_id: str = Field(..., description="关联任务ID")
    round_number: int = Field(..., description="训练轮次")
    participant_id: str = Field(..., description="参与者ID")
    participant_role: ParticipantRole = Field(..., description="参与者角色")
    parameter_hash: str = Field(..., description="参数哈希值")
    parameter_size: int = Field(..., description="参数大小(字节)")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="时间戳")
    blockchain_tx_hash: Optional[str] = Field(None, description="区块链交易哈希")
    
    class Config:
        json_encoders = {
            datetime: lambda dt: dt.isoformat()
        }


class VerificationProof(BaseModel):
    """验证证明模型"""
    proof_id: str = Field(..., description="证明ID")
    task_id: str = Field(..., description="关联任务ID")
    watermark_id: str = Field(..., description="水印ID")
    verification_result: bool = Field(..., description="验证结果")
    confidence_score: float = Field(..., description="置信度分数")
    verification_timestamp: datetime = Field(default_factory=datetime.utcnow, description="验证时间")
    blockchain_evidence: List[str] = Field(default=[], description="区块链证据哈希列表")
    blockchain_tx_hash: Optional[str] = Field(None, description="区块链交易哈希")
    
    class Config:
        json_encoders = {
            datetime: lambda dt: dt.isoformat()
        }


class BlockchainTransaction(BaseModel):
    """区块链交易模型"""
    tx_hash: str = Field(..., description="交易哈希")
    tx_type: TransactionType = Field(..., description="交易类型")
    from_address: str = Field(..., description="发送方地址")
    to_address: str = Field(..., description="接收方地址")
    data_hash: str = Field(..., description="数据哈希")
    gas_used: Optional[int] = Field(None, description="消耗的Gas")
    block_number: Optional[int] = Field(None, description="区块号")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="交易时间")
    status: str = Field(default="pending", description="交易状态")
    
    class Config:
        json_encoders = {
            datetime: lambda dt: dt.isoformat()
        }


class ContractEvent(BaseModel):
    """智能合约事件模型"""
    event_name: str = Field(..., description="事件名称")
    contract_address: str = Field(..., description="合约地址")
    transaction_hash: str = Field(..., description="交易哈希")
    block_number: int = Field(..., description="区块号")
    event_data: Dict[str, Any] = Field(default={}, description="事件数据")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="事件时间")
    
    class Config:
        json_encoders = {
            datetime: lambda dt: dt.isoformat()
        }


# API请求/响应模型

class TaskRegistrationRequest(BaseModel):
    """任务注册请求"""
    task_id: str
    model_id: str
    owner_id: str
    participants: List[str]
    watermark_config: Dict[str, Any]


class TaskRegistrationResponse(BaseModel):
    """任务注册响应"""
    success: bool
    task_id: str
    blockchain_tx_hash: str
    timestamp: datetime
    message: str = "Task registered successfully"


class ParameterRecordRequest(BaseModel):
    """参数记录请求"""
    task_id: str
    round_number: int
    participant_id: str
    participant_role: ParticipantRole
    parameter_hash: str
    parameter_size: int


class ParameterRecordResponse(BaseModel):
    """参数记录响应"""
    success: bool
    record_id: str
    transaction_hash: str
    timestamp: datetime
    message: str = "Parameter transfer recorded successfully"


class ParameterUploadRequest(BaseModel):
    """参数上传请求（向后兼容）"""
    task_id: str
    round_number: int
    participant_id: str
    participant_role: ParticipantRole
    parameter_hash: str
    parameter_size: int


class ParameterUploadResponse(BaseModel):
    """参数上传响应（向后兼容）"""
    success: bool
    record_id: str
    blockchain_tx_hash: str
    timestamp: datetime
    message: str = "Parameter upload recorded successfully"


class VerificationProofRequest(BaseModel):
    """验证证明请求"""
    task_id: str
    watermark_id: str
    verification_result: bool
    confidence_score: float
    blockchain_evidence: List[str]


class VerificationProofResponse(BaseModel):
    """验证证明响应"""
    success: bool
    proof_id: str
    blockchain_tx_hash: str
    timestamp: datetime
    enhanced_confidence: float
    message: str = "Verification proof recorded successfully"


class BlockchainQueryRequest(BaseModel):
    """区块链查询请求"""
    query_type: str = Field(..., description="查询类型")
    task_id: Optional[str] = Field(None, description="任务ID")
    participant_id: Optional[str] = Field(None, description="参与者ID")
    start_time: Optional[datetime] = Field(None, description="开始时间")
    end_time: Optional[datetime] = Field(None, description="结束时间")


class BlockchainQueryResponse(BaseModel):
    """区块链查询响应"""
    success: bool
    data: List[Dict[str, Any]]
    total_count: int
    message: str = "Query executed successfully"