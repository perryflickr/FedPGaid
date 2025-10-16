"""
核心验证引擎 - 负责模型所有权验证的核心逻辑
"""
import torch
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from enum import Enum
import logging
import asyncio

logger = logging.getLogger(__name__)


class VerificationStatus(Enum):
    """验证状态枚举"""
    VALID = "valid"
    INVALID = "invalid"
    SUSPICIOUS = "suspicious"
    ERROR = "error"


@dataclass
class VerificationResult:
    """验证结果数据类"""
    status: VerificationStatus
    confidence: float
    details: Dict[str, Any]
    timestamp: str
    model_id: str
    owner_id: str
    evidence: Dict[str, Any]
    blockchain_enhanced: bool = False
    blockchain_confidence_boost: float = 0.0


class WatermarkVerificationEngine:
    """
    水印验证引擎 - 核心验证逻辑
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.threshold = config.get('verification_threshold', 0.8)
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
    def verify_model_ownership(self, 
                             model: torch.nn.Module,
                             watermark_data: Dict[str, Any],
                             owner_credentials: Dict[str, Any]) -> VerificationResult:
        """
        验证模型所有权
        
        Args:
            model: 待验证的模型
            watermark_data: 水印数据
            owner_credentials: 所有者凭证
            
        Returns:
            VerificationResult: 验证结果
        """
        try:
            # 1. 提取水印特征
            extracted_features = self._extract_watermark_features(model, watermark_data)
            
            # 2. 验证数字签名
            signature_valid = self._verify_digital_signature(watermark_data, owner_credentials)
            
            # 3. 计算相似度
            similarity_score = self._calculate_similarity(extracted_features, watermark_data)
            
            # 4. 综合判断
            status, confidence = self._make_verification_decision(
                similarity_score, signature_valid, watermark_data
            )
            
            # 5. 生成证据链
            evidence = self._generate_evidence_chain(
                extracted_features, watermark_data, owner_credentials
            )
            
            result = VerificationResult(
                status=status,
                confidence=confidence,
                details={
                    'similarity_score': similarity_score,
                    'signature_valid': signature_valid,
                    'extracted_features': extracted_features
                },
                timestamp=self._get_timestamp(),
                model_id=watermark_data.get('model_id', 'unknown'),
                owner_id=owner_credentials.get('owner_id', 'unknown'),
                evidence=evidence
            )
            
            logger.info(f"模型所有权验证完成: {result.status.value}, 置信度: {confidence:.3f}")
            return result
            
        except Exception as e:
            logger.error(f"验证过程中发生错误: {str(e)}")
            return VerificationResult(
                status=VerificationStatus.ERROR,
                confidence=0.0,
                details={'error': str(e)},
                timestamp=self._get_timestamp(),
                model_id=watermark_data.get('model_id', 'unknown'),
                owner_id=owner_credentials.get('owner_id', 'unknown'),
                evidence={}
            )
    
    def _extract_watermark_features(self, 
                                  model: torch.nn.Module, 
                                  watermark_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        从模型中提取水印特征
        """
        features = {}
        model.eval()
        
        with torch.no_grad():
            # 提取Passport层特征
            for layer_name, layer_config in watermark_data.get('passport_layers', {}).items():
                if hasattr(model, layer_name):
                    layer = getattr(model, layer_name)
                    if hasattr(layer, 'scale'):
                        # 提取scale参数作为水印特征
                        features[layer_name] = {
                            'scale': layer.scale.cpu().numpy(),
                            'bias': layer.bias.cpu().numpy() if hasattr(layer, 'bias') else None
                        }
        
        return features
    
    def _verify_digital_signature(self, 
                                watermark_data: Dict[str, Any], 
                                owner_credentials: Dict[str, Any]) -> bool:
        """
        验证数字签名
        """
        try:
            # 这里应该实现真正的数字签名验证
            # 目前返回模拟结果
            signature = watermark_data.get('digital_signature')
            public_key = owner_credentials.get('public_key')
            
            if signature and public_key:
                # 实际实现中应该使用cryptography库进行签名验证
                return True
            return False
            
        except Exception as e:
            logger.error(f"数字签名验证失败: {str(e)}")
            return False
    
    def _calculate_similarity(self, 
                            extracted_features: Dict[str, Any], 
                            watermark_data: Dict[str, Any]) -> float:
        """
        计算提取特征与水印数据的相似度
        """
        try:
            # 获取原始水印特征
            original_features = watermark_data.get('watermark_features', {})
            
            if not original_features or not extracted_features:
                return 0.0
            
            similarities = []
            
            for layer_name in extracted_features:
                if layer_name in original_features:
                    # 计算scale参数的余弦相似度
                    extracted_scale = extracted_features[layer_name]['scale']
                    original_scale = original_features[layer_name]['scale']
                    
                    # 转换为张量并计算相似度
                    ext_tensor = torch.tensor(extracted_scale).flatten()
                    orig_tensor = torch.tensor(original_scale).flatten()
                    
                    # 确保维度一致
                    min_len = min(len(ext_tensor), len(orig_tensor))
                    ext_tensor = ext_tensor[:min_len]
                    orig_tensor = orig_tensor[:min_len]
                    
                    # 计算余弦相似度
                    similarity = torch.cosine_similarity(
                        ext_tensor.unsqueeze(0), 
                        orig_tensor.unsqueeze(0)
                    ).item()
                    
                    similarities.append(similarity)
            
            return np.mean(similarities) if similarities else 0.0
            
        except Exception as e:
            logger.error(f"相似度计算失败: {str(e)}")
            return 0.0
    
    def _make_verification_decision(self, 
                                  similarity_score: float, 
                                  signature_valid: bool,
                                  watermark_data: Dict[str, Any]) -> Tuple[VerificationStatus, float]:
        """
        基于多个因素做出验证决策
        """
        # 计算综合置信度
        confidence = 0.0
        
        # 相似度权重
        similarity_weight = 0.7
        confidence += similarity_score * similarity_weight
        
        # 数字签名权重
        signature_weight = 0.3
        if signature_valid:
            confidence += signature_weight
        
        # 根据置信度确定状态
        if confidence >= self.threshold:
            status = VerificationStatus.VALID
        elif confidence >= self.threshold * 0.6:
            status = VerificationStatus.SUSPICIOUS
        else:
            status = VerificationStatus.INVALID
        
        return status, confidence
    
    def _generate_evidence_chain(self, 
                               extracted_features: Dict[str, Any],
                               watermark_data: Dict[str, Any],
                               owner_credentials: Dict[str, Any]) -> Dict[str, Any]:
        """
        生成证据链
        """
        evidence = {
            'extraction_timestamp': self._get_timestamp(),
            'model_hash': self._calculate_model_hash(extracted_features),
            'watermark_version': watermark_data.get('version', '1.0'),
            'verification_method': 'watermark_based',
            'extracted_layers': list(extracted_features.keys()),
            'owner_public_key_hash': self._hash_public_key(owner_credentials.get('public_key', ''))
        }
        
        return evidence
    
    def _calculate_model_hash(self, features: Dict[str, Any]) -> str:
        """计算模型特征哈希"""
        import hashlib
        
        feature_str = str(sorted(features.items()))
        return hashlib.sha256(feature_str.encode()).hexdigest()[:16]
    
    def _hash_public_key(self, public_key: str) -> str:
        """计算公钥哈希"""
        import hashlib
        return hashlib.sha256(public_key.encode()).hexdigest()[:16]
    
    def _get_timestamp(self) -> str:
        """获取当前时间戳"""
        from datetime import datetime
        return datetime.utcnow().isoformat()


class ModelOwnershipVerifier:
    """
    模型所有权验证器 - 高级验证接口
    """
    
    def __init__(self, config: Dict[str, Any]):
        self.engine = WatermarkVerificationEngine(config)
        self.verification_history = []
        self.blockchain_service = None
    
    def set_blockchain_service(self, blockchain_service):
        """设置区块链服务实例"""
        self.blockchain_service = blockchain_service
    
    def verify_ownership(self, 
                        model_path: str,
                        watermark_data: Dict[str, Any],
                        owner_credentials: Dict[str, Any]) -> VerificationResult:
        """
        验证模型所有权的主接口
        """
        try:
            # 加载模型
            model = self._load_model(model_path)
            
            # 执行验证
            result = self.engine.verify_model_ownership(
                model, watermark_data, owner_credentials
            )
            
            # 记录验证历史
            self.verification_history.append(result)
            
            return result
            
        except Exception as e:
            logger.error(f"模型所有权验证失败: {str(e)}")
            return VerificationResult(
                status=VerificationStatus.ERROR,
                confidence=0.0,
                details={'error': str(e)},
                timestamp=self._get_timestamp(),
                model_id=watermark_data.get('model_id', 'unknown'),
                owner_id=owner_credentials.get('owner_id', 'unknown'),
                evidence={}
            )
    
    async def verify_ownership_with_blockchain(self, 
                                             model_path: str,
                                             watermark_data: Dict[str, Any],
                                             owner_credentials: Dict[str, Any]) -> VerificationResult:
        """
        结合区块链证据的增强验证
        """
        try:
            # 执行基础验证
            basic_result = self.verify_ownership(model_path, watermark_data, owner_credentials)
            
            # 如果没有区块链服务，返回基础结果
            if not self.blockchain_service:
                logger.warning("区块链服务未配置，使用基础验证结果")
                return basic_result
            
            # 获取任务ID
            task_id = watermark_data.get('task_id')
            if not task_id:
                logger.warning("水印数据中缺少task_id，无法获取区块链证据")
                return basic_result
            
            # 获取区块链增强置信度
            enhanced_confidence = await self.blockchain_service.get_enhanced_verification_confidence(
                task_id=task_id,
                original_confidence=basic_result.confidence
            )
            
            # 获取区块链证据
            blockchain_evidence = await self.blockchain_service.get_task_evidence(task_id)
            
            # 计算置信度提升
            confidence_boost = enhanced_confidence - basic_result.confidence
            
            # 基于增强置信度重新确定状态
            enhanced_status = self._determine_enhanced_status(enhanced_confidence)
            
            # 创建增强验证结果
            enhanced_result = VerificationResult(
                status=enhanced_status,
                confidence=enhanced_confidence,
                details={
                    **basic_result.details,
                    'blockchain_evidence_count': len(blockchain_evidence),
                    'confidence_boost': confidence_boost,
                    'enhancement_source': 'blockchain'
                },
                timestamp=basic_result.timestamp,
                model_id=basic_result.model_id,
                owner_id=basic_result.owner_id,
                evidence={
                    **basic_result.evidence,
                    'blockchain_evidence': blockchain_evidence
                },
                blockchain_enhanced=True,
                blockchain_confidence_boost=confidence_boost
            )
            
            # 记录验证历史
            self.verification_history.append(enhanced_result)
            
            logger.info(f"区块链增强验证完成，置信度从 {basic_result.confidence:.3f} 提升到 {enhanced_confidence:.3f}")
            return enhanced_result
            
        except Exception as e:
            logger.error(f"区块链增强验证失败: {str(e)}")
            # 如果区块链验证失败，返回基础验证结果
            return self.verify_ownership(model_path, watermark_data, owner_credentials)
    
    def _determine_enhanced_status(self, confidence: float) -> VerificationStatus:
        """根据增强后的置信度确定验证状态"""
        threshold = self.engine.threshold
        
        if confidence >= threshold:
            return VerificationStatus.VALID
        elif confidence >= threshold * 0.6:
            return VerificationStatus.SUSPICIOUS
        else:
            return VerificationStatus.INVALID
    
    async def record_verification_to_blockchain(self, 
                                              verification_result: VerificationResult,
                                              task_id: str,
                                              watermark_id: str) -> Optional[str]:
        """
        将验证结果记录到区块链
        """
        try:
            if not self.blockchain_service:
                logger.warning("区块链服务未配置，无法记录验证结果")
                return None
            
            # 创建验证证明对象
            from ..blockchain.models import VerificationProof
            from datetime import datetime
            import uuid
            
            proof = VerificationProof(
                proof_id=f"proof_{uuid.uuid4().hex[:16]}",
                task_id=task_id,
                watermark_id=watermark_id,
                verification_result=(verification_result.status == VerificationStatus.VALID),
                confidence_score=verification_result.confidence,
                verification_timestamp=datetime.utcnow(),
                blockchain_evidence=verification_result.evidence.get('blockchain_evidence', [])
            )
            
            # 记录到区块链
            transaction = await self.blockchain_service.record_verification_proof(proof)
            
            logger.info(f"验证结果已记录到区块链，交易哈希: {transaction.tx_hash}")
            return transaction.tx_hash
            
        except Exception as e:
            logger.error(f"记录验证结果到区块链失败: {str(e)}")
            return None
    
    def _load_model(self, model_path: str) -> torch.nn.Module:
        """加载模型"""
        # 这里应该根据实际模型类型加载
        # 目前返回一个占位符
        raise NotImplementedError("模型加载功能需要根据具体模型类型实现")
    
    def _get_timestamp(self) -> str:
        """获取当前时间戳"""
        from datetime import datetime
        return datetime.utcnow().isoformat()
    
    def get_verification_history(self) -> List[VerificationResult]:
        """获取验证历史"""
        return self.verification_history.copy()

