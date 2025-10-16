"""
区块链模块
提供区块链集成功能，增强系统的安全性和可追溯性
"""

from .models import (
    TrainingTask,
    ParameterRecord,
    VerificationProof,
    BlockchainTransaction,
    TransactionType,
    ParticipantRole,
    ContractEvent,
    TaskRegistrationRequest,
    TaskRegistrationResponse,
    ParameterRecordRequest,
    ParameterRecordResponse,
    ParameterUploadRequest,
    ParameterUploadResponse,
    VerificationProofRequest,
    VerificationProofResponse
)

from .blockchain_service import BlockchainService
from .smart_contract import SmartContractManager

__all__ = [
    # 数据模型
    "TrainingTask",
    "ParameterRecord", 
    "VerificationProof",
    "BlockchainTransaction",
    "TransactionType",
    "ParticipantRole",
    "ContractEvent",
    
    # API模型
    "TaskRegistrationRequest",
    "TaskRegistrationResponse",
    "ParameterRecordRequest",
    "ParameterRecordResponse",
    "ParameterUploadRequest",
    "ParameterUploadResponse",
    "VerificationProofRequest",
    "VerificationProofResponse",
    
    # 服务类
    "BlockchainService",
    "SmartContractManager"
]