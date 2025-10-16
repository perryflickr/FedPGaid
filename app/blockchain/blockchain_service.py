"""
区块链服务层
提供与区块链交互的核心服务
"""

import hashlib
import json
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional
import asyncio
import logging

from .models import (
    TrainingTask, ParameterRecord, VerificationProof, BlockchainTransaction,
    TransactionType, ParticipantRole, ContractEvent
)
from .smart_contract import SmartContractManager

logger = logging.getLogger(__name__)


class BlockchainService:
    """区块链服务类"""
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        初始化区块链服务
        
        Args:
            config: 区块链配置
        """
        self.config = config or self._get_default_config()
        self.contract_manager = SmartContractManager(self.config)
        self.transactions: Dict[str, BlockchainTransaction] = {}
        self.is_enabled = self.config.get("enabled", True)
        
        logger.info(f"区块链服务初始化完成，启用状态: {self.is_enabled}")
    
    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            "enabled": True,
            "network": "development",  # development, testnet, mainnet
            "contract_address": "0x0000000000000000000000000000000000000000",
            "gas_limit": 3000000,
            "gas_price": 20000000000,  # 20 Gwei
            "confirmation_blocks": 1,
            "retry_attempts": 3,
            "timeout": 30
        }
    
    def _generate_hash(self, data: Any) -> str:
        """生成数据哈希"""
        if isinstance(data, dict):
            data_str = json.dumps(data, sort_keys=True)
        else:
            data_str = str(data)
        return hashlib.sha256(data_str.encode()).hexdigest()
    
    def _generate_transaction_id(self) -> str:
        """生成交易ID"""
        return f"tx_{uuid.uuid4().hex[:16]}"
    
    async def register_training_task(self, task: TrainingTask) -> BlockchainTransaction:
        """
        注册训练任务到区块链
        
        Args:
            task: 训练任务对象
            
        Returns:
            区块链交易对象
        """
        logger.info(f"开始注册训练任务到区块链: {task.task_id}")
        
        if not self.is_enabled:
            logger.warning("区块链服务未启用，返回模拟交易")
            return self._create_mock_transaction(TransactionType.TASK_REGISTRATION, task.dict())
        
        try:
            # 准备上链数据
            task_data = {
                "task_id": task.task_id,
                "model_id": task.model_id,
                "owner_id": task.owner_id,
                "participants": task.participants,
                "watermark_config_hash": self._generate_hash(task.watermark_config),
                "created_at": task.created_at.isoformat()
            }
            
            # 生成数据哈希
            data_hash = self._generate_hash(task_data)
            
            # 调用智能合约
            tx_hash = await self.contract_manager.register_task(
                task_id=task.task_id,
                owner_address=task.owner_id,
                participants=task.participants,
                data_hash=data_hash
            )
            
            # 创建交易记录
            transaction = BlockchainTransaction(
                tx_hash=tx_hash,
                tx_type=TransactionType.TASK_REGISTRATION,
                from_address=task.owner_id,
                to_address=self.config["contract_address"],
                data_hash=data_hash,
                timestamp=datetime.utcnow(),
                status="pending"
            )
            
            # 保存交易记录
            self.transactions[tx_hash] = transaction
            
            logger.info(f"训练任务注册成功，交易哈希: {tx_hash}")
            return transaction
            
        except Exception as e:
            logger.error(f"注册训练任务失败: {str(e)}")
            raise Exception(f"区块链任务注册失败: {str(e)}")
    
    async def record_parameter_transfer(self, record: ParameterRecord) -> BlockchainTransaction:
        """
        记录参数传输到区块链
        
        Args:
            record: 参数传输记录
            
        Returns:
            区块链交易对象
        """
        logger.info(f"记录参数传输到区块链: {record.record_id}")
        
        if not self.is_enabled:
            return self._create_mock_transaction(TransactionType.PARAMETER_UPLOAD, record.dict())
        
        try:
            # 准备上链数据
            param_data = {
                "record_id": record.record_id,
                "task_id": record.task_id,
                "round_number": record.round_number,
                "participant_id": record.participant_id,
                "participant_role": record.participant_role.value,
                "parameter_hash": record.parameter_hash,
                "parameter_size": record.parameter_size,
                "timestamp": record.timestamp.isoformat()
            }
            
            # 生成数据哈希
            data_hash = self._generate_hash(param_data)
            
            # 调用智能合约
            tx_hash = await self.contract_manager.record_parameter_transfer(
                task_id=record.task_id,
                round_number=record.round_number,
                participant_address=record.participant_id,
                parameter_hash=record.parameter_hash,
                data_hash=data_hash
            )
            
            # 创建交易记录
            transaction = BlockchainTransaction(
                tx_hash=tx_hash,
                tx_type=TransactionType.PARAMETER_UPLOAD,
                from_address=record.participant_id,
                to_address=self.config["contract_address"],
                data_hash=data_hash,
                timestamp=datetime.utcnow(),
                status="pending"
            )
            
            self.transactions[tx_hash] = transaction
            
            logger.info(f"参数传输记录成功，交易哈希: {tx_hash}")
            return transaction
            
        except Exception as e:
            logger.error(f"记录参数传输失败: {str(e)}")
            raise Exception(f"区块链参数记录失败: {str(e)}")
    
    async def record_verification_proof(self, proof: VerificationProof) -> BlockchainTransaction:
        """
        记录验证证明到区块链
        
        Args:
            proof: 验证证明对象
            
        Returns:
            区块链交易对象
        """
        logger.info(f"记录验证证明到区块链: {proof.proof_id}")
        
        if not self.is_enabled:
            return self._create_mock_transaction(TransactionType.VERIFICATION_PROOF, proof.dict())
        
        try:
            # 准备上链数据
            proof_data = {
                "proof_id": proof.proof_id,
                "task_id": proof.task_id,
                "watermark_id": proof.watermark_id,
                "verification_result": proof.verification_result,
                "confidence_score": proof.confidence_score,
                "verification_timestamp": proof.verification_timestamp.isoformat(),
                "blockchain_evidence": proof.blockchain_evidence
            }
            
            # 生成数据哈希
            data_hash = self._generate_hash(proof_data)
            
            # 调用智能合约
            tx_hash = await self.contract_manager.record_verification_proof(
                task_id=proof.task_id,
                watermark_id=proof.watermark_id,
                verification_result=proof.verification_result,
                confidence_score=int(proof.confidence_score * 100),  # 转换为整数
                data_hash=data_hash
            )
            
            # 创建交易记录
            transaction = BlockchainTransaction(
                tx_hash=tx_hash,
                tx_type=TransactionType.VERIFICATION_PROOF,
                from_address="system",
                to_address=self.config["contract_address"],
                data_hash=data_hash,
                timestamp=datetime.utcnow(),
                status="pending"
            )
            
            self.transactions[tx_hash] = transaction
            
            logger.info(f"验证证明记录成功，交易哈希: {tx_hash}")
            return transaction
            
        except Exception as e:
            logger.error(f"记录验证证明失败: {str(e)}")
            raise Exception(f"区块链证明记录失败: {str(e)}")
    
    async def get_task_evidence(self, task_id: str) -> List[Dict[str, Any]]:
        """
        获取任务的区块链证据
        
        Args:
            task_id: 任务ID
            
        Returns:
            证据列表
        """
        logger.info(f"获取任务区块链证据: {task_id}")
        
        if not self.is_enabled:
            return self._create_mock_evidence(task_id)
        
        try:
            # 从智能合约查询任务相关记录
            task_records = await self.contract_manager.get_task_records(task_id)
            
            evidence = []
            for record in task_records:
                evidence.append({
                    "type": record.get("event_type", "unknown"),
                    "transaction_hash": record.get("tx_hash"),
                    "block_number": record.get("block_number"),
                    "timestamp": record.get("timestamp"),
                    "data_hash": record.get("data_hash"),
                    "verified": True
                })
            
            logger.info(f"获取到 {len(evidence)} 条证据记录")
            return evidence
            
        except Exception as e:
            logger.error(f"获取区块链证据失败: {str(e)}")
            return []
    
    async def verify_transaction(self, tx_hash: str) -> bool:
        """
        验证交易状态
        
        Args:
            tx_hash: 交易哈希
            
        Returns:
            验证结果
        """
        if not self.is_enabled:
            return True  # 模拟模式下总是返回成功
        
        try:
            status = await self.contract_manager.get_transaction_status(tx_hash)
            
            # 更新本地交易状态
            if tx_hash in self.transactions:
                self.transactions[tx_hash].status = status
            
            return status == "confirmed"
            
        except Exception as e:
            logger.error(f"验证交易状态失败: {str(e)}")
            return False
    
    async def get_enhanced_verification_confidence(
        self, 
        task_id: str, 
        original_confidence: float
    ) -> float:
        """
        基于区块链证据增强验证置信度
        
        Args:
            task_id: 任务ID
            original_confidence: 原始置信度
            
        Returns:
            增强后的置信度
        """
        logger.info(f"计算增强验证置信度: {task_id}")
        
        try:
            # 获取区块链证据
            evidence = await self.get_task_evidence(task_id)
            
            # 计算证据权重
            evidence_weight = min(len(evidence) * 0.1, 0.3)  # 最多增加30%
            
            # 检查证据完整性
            has_task_registration = any(e["type"] == "task_registration" for e in evidence)
            has_parameter_records = any(e["type"] == "parameter_transfer" for e in evidence)
            
            completeness_bonus = 0.0
            if has_task_registration:
                completeness_bonus += 0.05
            if has_parameter_records:
                completeness_bonus += 0.05
            
            # 计算最终置信度
            enhanced_confidence = min(
                original_confidence + evidence_weight + completeness_bonus,
                1.0
            )
            
            logger.info(f"置信度增强: {original_confidence:.3f} -> {enhanced_confidence:.3f}")
            return enhanced_confidence
            
        except Exception as e:
            logger.error(f"计算增强置信度失败: {str(e)}")
            return original_confidence
    
    def _create_mock_transaction(self, tx_type: TransactionType, data: Dict[str, Any]) -> BlockchainTransaction:
        """创建模拟交易（开发模式）"""
        tx_hash = f"mock_{uuid.uuid4().hex[:16]}"
        return BlockchainTransaction(
            tx_hash=tx_hash,
            tx_type=tx_type,
            from_address="mock_address",
            to_address="mock_contract",
            data_hash=self._generate_hash(data),
            timestamp=datetime.utcnow(),
            status="confirmed",
            block_number=12345
        )
    
    def _create_mock_evidence(self, task_id: str) -> List[Dict[str, Any]]:
        """创建模拟证据（开发模式）"""
        return [
            {
                "type": "task_registration",
                "transaction_hash": f"mock_tx_{uuid.uuid4().hex[:8]}",
                "block_number": 12345,
                "timestamp": datetime.utcnow().isoformat(),
                "data_hash": f"mock_hash_{uuid.uuid4().hex[:8]}",
                "verified": True
            },
            {
                "type": "parameter_transfer",
                "transaction_hash": f"mock_tx_{uuid.uuid4().hex[:8]}",
                "block_number": 12346,
                "timestamp": datetime.utcnow().isoformat(),
                "data_hash": f"mock_hash_{uuid.uuid4().hex[:8]}",
                "verified": True
            }
        ]
    
    async def get_blockchain_stats(self) -> Dict[str, Any]:
        """
        获取区块链统计信息
        
        Returns:
            统计信息字典
        """
        try:
            if not self.is_enabled:
                return {
                    "enabled": False,
                    "mode": "mock",
                    "total_transactions": len(self.transactions),
                    "confirmed_transactions": len([t for t in self.transactions.values() if t.status == "confirmed"]),
                    "pending_transactions": len([t for t in self.transactions.values() if t.status == "pending"])
                }
            
            stats = await self.contract_manager.get_contract_stats()
            return {
                "enabled": True,
                "mode": "blockchain",
                "network": self.config["network"],
                "contract_address": self.config["contract_address"],
                **stats
            }
            
        except Exception as e:
            logger.error(f"获取区块链统计失败: {str(e)}")
            return {"enabled": False, "error": str(e)}