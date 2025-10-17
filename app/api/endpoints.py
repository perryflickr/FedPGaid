"""
API端点定义
"""
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Request, Response, BackgroundTasks
from fastapi.responses import JSONResponse
from typing import Dict, List, Optional, Any
import logging
from datetime import datetime
import json
import uuid
import hashlib
from pathlib import Path
import base64
from pydantic import BaseModel

from .models import (
    CreateWatermarkRequest, WatermarkResponse, VerificationRequest, 
    VerificationResponse, ErrorResponse, HealthResponse,
    VerificationHistoryResponse, ModelInfo, OwnerInfo, SystemStats,
    UserRegisterRequest, UserLoginRequest, UserResponse, LoginResponse,
    RegisterResponse, TokenVerifyRequest, TokenVerifyResponse, UserUpdateRequest,
    WatermarkVisualizationRequest, BackdoorVisualization, FeatureVisualization,
    WatermarkVisualizationResponse,
    TrainStartRequest, TrainStartResponse, TrainProgress, LossBreakdown
)
from ..services.user_service import user_db_service
from ..services.watermark_service import WatermarkService, WatermarkConfig
from ..core.verification_engine import ModelOwnershipVerifier, VerificationStatus
from ..blockchain import (
    BlockchainService, TrainingTask, ParameterRecord, VerificationProof,
    TaskRegistrationRequest, TaskRegistrationResponse,
    ParameterRecordRequest, ParameterRecordResponse,
    VerificationProofRequest, VerificationProofResponse,
    TransactionType, ParticipantRole
)

logger = logging.getLogger(__name__)

# 创建路由器
router = APIRouter()

# 全局服务实例（实际应用中应该使用依赖注入）
watermark_service = None
verifier = None
blockchain_service = None
_training_store: Dict[str, Dict[str, Any]] = {}
_training_logs: Dict[str, List[str]] = {}


def get_watermark_service() -> WatermarkService:
    """获取水印服务实例"""
    global watermark_service
    if watermark_service is None:
        config = WatermarkConfig()
        watermark_service = WatermarkService(config)
    return watermark_service


def get_verifier() -> ModelOwnershipVerifier:
    """获取验证器实例"""
    global verifier
    if verifier is None:
        config = {
            'verification_threshold': 0.8,
            'similarity_weight': 0.7,
            'signature_weight': 0.3
        }
        verifier = ModelOwnershipVerifier(config)
    return verifier


def get_blockchain_service() -> BlockchainService:
    """获取区块链服务实例"""
    global blockchain_service
    if blockchain_service is None:
        # 可以从配置文件或环境变量加载配置
        import os
        config = {
            "enabled": True,
            "network": os.getenv("ETH_NETWORK", "development"),  # development/testnet/mainnet
            "rpc_url": os.getenv("ETH_RPC_URL"),
            "chain_id": int(os.getenv("ETH_CHAIN_ID", "0") or 0),
            "contract_address": os.getenv("ETH_CONTRACT_ADDRESS", "0x0000000000000000000000000000000000000000"),
            "owner_address": os.getenv("ETH_OWNER_ADDRESS"),
            "owner_private_key": os.getenv("ETH_OWNER_PRIVATE_KEY"),
            "gas_limit": int(os.getenv("ETH_GAS_LIMIT", "3000000")),
            "gas_price_gwei": float(os.getenv("ETH_GAS_PRICE_GWEI", "20")),
            "timeout": int(os.getenv("ETH_RPC_TIMEOUT", "30"))
        }
        blockchain_service = BlockchainService(config)
    return blockchain_service


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """
    健康检查端点
    """
    return HealthResponse(
        status="healthy",
        timestamp=datetime.utcnow().isoformat(),
        version="1.0.0"
    )


@router.get("/status")
async def get_system_status():
    """
    系统状态端点
    """
    import os
    
    # 检查数据库状态
    db_status = "connected" if not os.getenv("DB_DISABLED") else "disabled"
    
    # 检查区块链状态  
    blockchain_status = "connected"
    
    return {
        "database": db_status,
        "blockchain": blockchain_status,
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat()
    }


# ================================ 联邦训练相关API ================================

async def _simulate_training(task_id: str, params: Dict[str, Any], blockchain_service: BlockchainService):
    import asyncio
    try:
        epochs = int(params.get('epochs', 10))
        progress = _training_store.get(task_id)
        if not progress:
            return
        for epoch in range(1, epochs + 1):
            # 模拟每个epoch的训练
            await asyncio.sleep(1.0)
            percent = epoch / epochs * 100.0
            # 生成伪造的损失与精度
            loss_original = max(0.1, 2.0 / epoch)
            loss_backdoor = max(0.05, 0.5 / epoch)
            loss_feature = max(0.05, 0.5 / epoch)
            train_acc = min(0.99, 0.5 + epoch * 0.04)
            val_acc = min(0.98, 0.45 + epoch * 0.04)

            # 更新进度
            progress.update({
                'current_epoch': epoch,
                'total_epochs': epochs,
                'percent': percent,
                'loss': LossBreakdown(original=loss_original, backdoor=loss_backdoor, feature=loss_feature).dict(),
                'train_acc': train_acc,
                'val_acc': val_acc,
            })

            # 记录日志
            line = f"[Epoch {epoch}/{epochs}] loss(orig)={loss_original:.4f}, loss(backdoor)={loss_backdoor:.4f}, loss(feature)={loss_feature:.4f}, acc(train)={train_acc:.3f}, acc(val)={val_acc:.3f}"
            _training_logs.setdefault(task_id, []).append(line)

            # 参数上传到区块链（模拟）
            tx = await blockchain_service.record_parameter_transfer(ParameterRecord(
                record_id=f"param_{uuid.uuid4().hex[:16]}",
                task_id=task_id,
                round_number=epoch,
                participant_id=params.get('model_id', 'client_1'),
                participant_role=ParticipantRole.CLIENT,
                parameter_hash=hashlib.sha256(line.encode('utf-8')).hexdigest(),
                parameter_size=len(line.encode('utf-8')),
                timestamp=datetime.utcnow()
            ))
            _training_logs[task_id].append(f"[Blockchain] 参数已记录: tx={tx.tx_hash}")

        progress['status'] = 'completed'
        _training_logs[task_id].append("[Done] 训练完成")
    except Exception as e:
        logger.exception("训练模拟失败")
        prog = _training_store.get(task_id)
        if prog:
            prog['status'] = 'failed'
        _training_logs.setdefault(task_id, []).append(f"[Error] {str(e)}")


@router.post("/federated/train/start", response_model=TrainStartResponse)
async def start_federated_training(
    request: TrainStartRequest,
    background_tasks: BackgroundTasks,
    blockchain_service: BlockchainService = Depends(get_blockchain_service)
):
    """启动联邦训练（后端以模拟/真实方式进行训练，这里实现模拟并写链）。"""
    try:
        task_id = request.task_id or f"task_{uuid.uuid4().hex[:8]}"
        # 初始化进度
        _training_store[task_id] = {
            'task_id': task_id,
            'status': 'running',
            'current_epoch': 0,
            'total_epochs': request.epochs,
            'percent': 0.0,
            'loss': LossBreakdown().dict(),
            'train_acc': 0.0,
            'val_acc': 0.0,
        }
        _training_logs[task_id] = [f"[Start] 任务 {task_id} 启动, 模型={request.model_architecture}, 权重类型={request.weight_type}"]

        # 训练任务注册到区块链
        await blockchain_service.register_training_task(TrainingTask(
            task_id=task_id,
            model_id=request.model_id,
            owner_id="owner_local",
            participants=[request.model_id],
            watermark_config={"weight_type": request.weight_type, "loss_weights": request.loss_weights},
            created_at=datetime.utcnow()
        ))

        # 后台启动模拟训练
        background_tasks.add_task(_simulate_training, task_id, request.dict(), blockchain_service)

        return TrainStartResponse(success=True, task_id=task_id, message="训练已启动")
    except Exception as e:
        logger.error(f"启动联邦训练失败: {e}")
        raise HTTPException(status_code=500, detail=f"启动联邦训练失败: {str(e)}")


@router.get("/federated/train/{task_id}/progress", response_model=TrainProgress)
async def get_federated_progress(task_id: str):
    prog = _training_store.get(task_id)
    if not prog:
        raise HTTPException(status_code=404, detail="任务不存在")
    logs = _training_logs.get(task_id, [])
    # 返回最新若干条日志，避免内容过多
    tail_logs = logs[-20:]
    return TrainProgress(
        task_id=task_id,
        status=prog.get('status', 'running'),
        current_epoch=prog.get('current_epoch', 0),
        total_epochs=prog.get('total_epochs', 0),
        percent=prog.get('percent', 0.0),
        loss=LossBreakdown(**prog.get('loss', {})),
        train_acc=prog.get('train_acc', 0.0),
        val_acc=prog.get('val_acc', 0.0),
        logs=tail_logs
    )


@router.post("/watermark/create", response_model=WatermarkResponse)
async def create_watermark(
    request: CreateWatermarkRequest,
    service: WatermarkService = Depends(get_watermark_service)
):
    """
    创建水印 - 支持后门水印和特征水印
    """
    try:
        from ..services.watermark_service import (
            WatermarkConfig, WatermarkType, BackdoorConfig, FeatureConfig,
            SamplingStrategy, TriggerStrategy, WatermarkGenerator
        )
        # 构建配置
        if request.config and request.config.watermark_type == WatermarkType.BACKDOOR and request.config.backdoor_config:
            bc = request.config.backdoor_config
            config = WatermarkConfig(
                watermark_type=WatermarkType.BACKDOOR,
                backdoor_config=BackdoorConfig(
                    sampling_strategy=SamplingStrategy(bc.sampling_strategy),
                    trigger_strategy=TriggerStrategy(bc.trigger_strategy),
                    num_samples=bc.num_samples,
                    noise_intensity=bc.noise_intensity,
                    trigger_size=bc.trigger_size
                )
            )
        elif request.config and request.config.watermark_type == WatermarkType.FEATURE and request.config.feature_config:
            fc = request.config.feature_config
            config = WatermarkConfig(
                watermark_type=WatermarkType.FEATURE,
                feature_config=FeatureConfig(
                    num_bits=fc.num_bits,
                    embedding_layers=fc.embedding_layers,
                    bit_position_seed=fc.bit_position_seed,
                    amplitude=fc.amplitude
                )
            )
        else:
            config = WatermarkConfig(watermark_type=WatermarkType.FEATURE, feature_config=FeatureConfig(num_bits=20))

        generator = WatermarkGenerator(config)
        watermark_data = generator.generate_watermark(
            owner_id=request.owner_id,
            model_id=request.model_id,
            model_architecture=request.model_architecture
        )

        response_data = {
            "watermark_id": watermark_data.watermark_id,
            "owner_id": watermark_data.owner_id,
            "model_id": watermark_data.model_id,
            "watermark_type": watermark_data.watermark_type,
            "creation_timestamp": watermark_data.creation_timestamp,
            "version": watermark_data.version,
            "digital_signature": watermark_data.digital_signature,
            "passport_kwargs": watermark_data.passport_kwargs
        }
        if watermark_data.backdoor_data:
            response_data["backdoor_data"] = {
                "trigger_samples": watermark_data.backdoor_data.trigger_samples,
                "sampling_metadata": watermark_data.backdoor_data.sampling_metadata,
                "class_mapping": watermark_data.backdoor_data.class_mapping,
                "noise_pattern": watermark_data.backdoor_data.noise_pattern
            }
        if watermark_data.feature_data:
            response_data["feature_data"] = {
                "bit_pattern": watermark_data.feature_data.bit_pattern,
                "embedding_matrix": watermark_data.feature_data.embedding_matrix,
                "layer_positions": watermark_data.feature_data.layer_positions,
                "verification_key": watermark_data.feature_data.verification_key
            }
        return WatermarkResponse(**response_data)
    except Exception as e:
        logger.error(f"创建水印失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"创建水印失败: {str(e)}")


@router.post("/verification/verify", response_model=VerificationResponse)
async def verify_ownership(
    request: VerificationRequest,
    verifier: ModelOwnershipVerifier = Depends(get_verifier)
):
    """
    验证模型所有权
    
    Args:
        request: 验证请求
        verifier: 验证器实例
        
    Returns:
        VerificationResponse: 验证结果
    """
    try:
        # 执行验证
        result = verifier.verify_ownership(
            model_path=request.model_path,
            watermark_data=request.watermark_data,
            owner_credentials=request.owner_credentials
        )
        
        return VerificationResponse(
            status=result.status.value,
            confidence=result.confidence,
            details=result.details,
            timestamp=result.timestamp,
            model_id=result.model_id,
            owner_id=result.owner_id,
            evidence=result.evidence
        )
        
    except Exception as e:
        logger.error(f"验证失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"验证失败: {str(e)}"
        )


@router.get("/verification/history", response_model=VerificationHistoryResponse)
async def get_verification_history(
    verifier: ModelOwnershipVerifier = Depends(get_verifier)
):
    """
    获取验证历史
    
    Args:
        verifier: 验证器实例
        
    Returns:
        VerificationHistoryResponse: 验证历史
    """
    try:
        history = verifier.get_verification_history()
        
        verification_responses = []
        for result in history:
            verification_responses.append(VerificationResponse(
                status=result.status.value,
                confidence=result.confidence,
                details=result.details,
                timestamp=result.timestamp,
                model_id=result.model_id,
                owner_id=result.owner_id,
                evidence=result.evidence
            ))
        
        return VerificationHistoryResponse(
            verifications=verification_responses,
            total_count=len(verification_responses)
        )
        
    except Exception as e:
        logger.error(f"获取验证历史失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"获取验证历史失败: {str(e)}"
        )


@router.post("/watermark/visualization", response_model=Dict[str, Any])
async def get_watermark_visualization(
    request: WatermarkVisualizationRequest
):
    """
    获取水印可视化数据
    
    Args:
        request: 可视化请求
        
    Returns:
        Dict: 可视化数据
    """
    try:
        from ..services.watermark_service import WatermarkVisualizer
        
        # 这里应该从数据库获取水印数据，暂时返回模拟数据
        # 实际应用中需要实现水印数据的持久化存储
        
        # 模拟可视化数据
        if request.visualization_type in ["backdoor", "both"]:
            backdoor_visualization = {
                "trigger_images": [
                    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
                ] * 5,
                "original_images": [
                    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
                ] * 5,
                "class_labels": ["cat → dog", "cat → dog", "cat → dog", "cat → dog", "cat → dog"],
                "noise_overlay": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
            }
        else:
            backdoor_visualization = None
            
        if request.visualization_type in ["feature", "both"]:
            feature_visualization = {
                "embedding_heatmap": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==",
                "bit_distribution": {
                    "bits": [1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1, 0, 1, 1, 0, 1, 0, 1, 1, 0],
                    "layer_mapping": {
                        "conv1": [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
                        "conv2": [10, 11, 12, 13, 14, 15, 16, 17, 18, 19]
                    }
                },
                "layer_analysis": {
                    "total_layers": 2,
                    "bits_per_layer": {"conv1": 10, "conv2": 10},
                    "embedding_strength": 64
                }
            }
        else:
            feature_visualization = None
        
        response_data = {
            "watermark_id": request.watermark_id,
            "watermark_type": request.visualization_type,
            "success": True
        }
        
        if backdoor_visualization:
            response_data["backdoor_visualization"] = backdoor_visualization
        if feature_visualization:
            response_data["feature_visualization"] = feature_visualization
            
        return response_data
        
    except Exception as e:
        logger.error(f"获取水印可视化失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"获取水印可视化失败: {str(e)}"
        )


@router.get("/watermark/list")
async def list_watermarks():
    """
    获取水印列表
    
    Returns:
        Dict: 水印列表
    """
    try:
        # 这里应该从数据库获取实际数据
        # 暂时返回模拟数据
        watermarks = [
            {
                "watermark_id": "wm_001",
                "owner_id": "user_001",
                "model_id": "model_001",
                "watermark_type": "feature",
                "creation_timestamp": "2025-01-14T10:30:00Z",
                "status": "active"
            },
            {
                "watermark_id": "wm_002",
                "owner_id": "user_002", 
                "model_id": "model_002",
                "watermark_type": "backdoor",
                "creation_timestamp": "2025-01-14T11:15:00Z",
                "status": "active"
            }
        ]
        
        return {
            "success": True,
            "watermarks": watermarks,
            "total_count": len(watermarks)
        }
        
    except Exception as e:
        logger.error(f"获取水印列表失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"获取水印列表失败: {str(e)}"
        )


@router.delete("/watermark/{watermark_id}")
async def delete_watermark(watermark_id: str):
    """
    删除水印
    
    Args:
        watermark_id: 水印ID
        
    Returns:
        Dict: 删除结果
    """
    try:
        if not watermark_id or watermark_id == "undefined":
            raise HTTPException(
                status_code=400,
                detail="无效的水印ID"
            )
            
        # 这里应该实现实际的删除逻辑
        # 暂时返回成功响应
        logger.info(f"删除水印: {watermark_id}")
        
        return {
            "success": True,
            "message": f"水印 {watermark_id} 已成功删除",
            "watermark_id": watermark_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除水印失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"删除水印失败: {str(e)}"
        )


@router.get("/watermark/visualization-files/{watermark_type}")
async def get_latest_visualization_files(watermark_type: str):
    """
    获取最新的可视化文件
    
    Args:
        watermark_type: 水印类型 (backdoor 或 feature)
        
    Returns:
        Dict: 可视化文件内容
    """
    try:
        visualization_dir = Path("watermark_visualization")
        if not visualization_dir.exists():
            raise HTTPException(
                status_code=404,
                detail="可视化文件夹不存在"
            )
        
        if watermark_type not in ["backdoor", "feature"]:
            raise HTTPException(
                status_code=400,
                detail="无效的水印类型，必须是 'backdoor' 或 'feature'"
            )
        
        # 获取对应类型的文件
        if watermark_type == "backdoor":
            # 查找最新的后门水印PNG文件
            pattern = "*_backdoor_summary_*.png"
            files = sorted(visualization_dir.glob(pattern), key=lambda x: x.stat().st_mtime, reverse=True)
            
            if not files:
                return {
                    "success": False,
                    "message": f"未找到{watermark_type}类型的可视化文件",
                    "files_found": 0
                }
            
            latest_file = files[0]
            
            # 读取PNG文件并转换为base64
            with open(latest_file, "rb") as f:
                file_content = f.read()
                base64_content = base64.b64encode(file_content).decode('utf-8')
            
            return {
                "success": True,
                "watermark_type": watermark_type,
                "file_path": latest_file.name,
                "file_content": base64_content,
                "content_type": "image/png",
                "creation_time": datetime.fromtimestamp(latest_file.stat().st_mtime).isoformat()
            }
            
        else:  # feature
            # 查找最新的特征水印TXT文件
            pattern = "*_feature_*.txt"
            files = sorted(visualization_dir.glob(pattern), key=lambda x: x.stat().st_mtime, reverse=True)
            
            if not files:
                return {
                    "success": False,
                    "message": f"未找到{watermark_type}类型的可视化文件",
                    "files_found": 0
                }
            
            latest_file = files[0]
            
            # 读取TXT文件内容
            with open(latest_file, "r", encoding="utf-8") as f:
                file_content = f.read()
            
            # 尝试解析JSON内容
            try:
                feature_data = json.loads(file_content)
            except json.JSONDecodeError:
                feature_data = {"raw_content": file_content}
            
            return {
                "success": True,
                "watermark_type": watermark_type,
                "file_path": latest_file.name,
                "feature_data": feature_data,
                "content_type": "application/json",
                "creation_time": datetime.fromtimestamp(latest_file.stat().st_mtime).isoformat()
            }
            
    except Exception as e:
        logger.error(f"获取可视化文件失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"获取可视化文件失败: {str(e)}"
        )


@router.post("/watermark/embed")
async def embed_watermark(
    model_file: UploadFile = File(...),
    watermark_data: str = None,
    service: WatermarkService = Depends(get_watermark_service)
):
    """
    嵌入水印到模型
    
    Args:
        model_file: 模型文件
        watermark_data: 水印数据（JSON字符串）
        service: 水印服务实例
        
    Returns:
        Dict: 嵌入结果
    """
    try:
        # 解析水印数据
        if watermark_data:
            watermark_dict = json.loads(watermark_data)
        else:
            raise HTTPException(
                status_code=400,
                detail="缺少水印数据"
            )
        
        # 读取模型文件
        model_content = await model_file.read()
        
        # 这里需要根据实际模型格式进行加载和嵌入
        # 目前返回模拟结果
        return {
            "status": "success",
            "message": "水印嵌入成功",
            "watermark_id": watermark_dict.get("watermark_id"),
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"水印嵌入失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"水印嵌入失败: {str(e)}"
        )


@router.get("/models", response_model=List[ModelInfo])
async def list_models():
    """
    列出所有模型
    
    Returns:
        List[ModelInfo]: 模型列表
    """
    try:
        # 这里应该从数据库获取模型信息
        # 目前返回模拟数据
        models = [
            ModelInfo(
                model_id="model_001",
                model_name="AlexNet_CIFAR10",
                architecture="alexnet",
                owner_id="owner_001",
                creation_time=datetime.utcnow().isoformat(),
                watermark_status="embedded"
            )
        ]
        
        return models
        
    except Exception as e:
        logger.error(f"获取模型列表失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"获取模型列表失败: {str(e)}"
        )


@router.get("/owners", response_model=List[OwnerInfo])
async def list_owners():
    """
    列出所有所有者
    
    Returns:
        List[OwnerInfo]: 所有者列表
    """
    try:
        # 这里应该从数据库获取所有者信息
        # 目前返回模拟数据
        owners = [
            OwnerInfo(
                owner_id="owner_001",
                owner_name="Research Lab A",
                public_key="pub_key_001",
                registration_time=datetime.utcnow().isoformat(),
                models_count=5
            )
        ]
        
        return owners
        
    except Exception as e:
        logger.error(f"获取所有者列表失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"获取所有者列表失败: {str(e)}"
        )


@router.get("/stats", response_model=SystemStats)
async def get_system_stats():
    """
    获取系统统计信息
    
    Returns:
        SystemStats: 系统统计
    """
    try:
        # 这里应该从数据库获取统计信息
        # 目前返回模拟数据
        stats = SystemStats(
            total_models=100,
            total_owners=25,
            total_verifications=500,
            successful_verifications=450,
            system_uptime="7 days, 12 hours"
        )
        
        return stats
        
    except Exception as e:
        logger.error(f"获取系统统计失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"获取系统统计失败: {str(e)}"
        )


@router.get("/watermark/{watermark_id}")
async def get_watermark_info(watermark_id: str):
    """
    获取水印信息
    
    Args:
        watermark_id: 水印ID
        
    Returns:
        Dict: 水印信息
    """
    try:
        # 这里应该从数据库获取水印信息
        # 目前返回模拟数据
        watermark_info = {
            "watermark_id": watermark_id,
            "owner_id": "owner_001",
            "model_id": "model_001",
            "creation_timestamp": datetime.utcnow().isoformat(),
            "status": "active"
        }
        
        return watermark_info
        
    except Exception as e:
        logger.error(f"获取水印信息失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"获取水印信息失败: {str(e)}"
        )


# ================================ 区块链相关API端点 ================================

@router.post("/blockchain/task/register", response_model=TaskRegistrationResponse)
async def register_training_task(
    request: TaskRegistrationRequest,
    blockchain_service: BlockchainService = Depends(get_blockchain_service)
):
    """
    注册训练任务到区块链
    
    Args:
        request: 任务注册请求
        blockchain_service: 区块链服务实例
        
    Returns:
        TaskRegistrationResponse: 注册结果
    """
    try:
        logger.info(f"注册训练任务: {request.task_id}")
        
        # 创建训练任务对象
        task = TrainingTask(
            task_id=request.task_id,
            model_id=request.model_id,
            owner_id=request.owner_id,
            participants=request.participants,
            watermark_config=request.watermark_config,
            created_at=datetime.utcnow()
        )
        
        # 注册到区块链
        transaction = await blockchain_service.register_training_task(task)
        
        return TaskRegistrationResponse(
            success=True,
            message="训练任务注册成功",
            task_id=task.task_id,
            transaction_hash=transaction.tx_hash,
            timestamp=transaction.timestamp
        )
        
    except Exception as e:
        logger.error(f"注册训练任务失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"注册训练任务失败: {str(e)}"
        )


@router.post("/blockchain/parameter/record", response_model=ParameterRecordResponse)
async def record_parameter_transfer(
    request: ParameterRecordRequest,
    blockchain_service: BlockchainService = Depends(get_blockchain_service)
):
    """
    记录参数传输到区块链
    
    Args:
        request: 参数记录请求
        blockchain_service: 区块链服务实例
        
    Returns:
        ParameterRecordResponse: 记录结果
    """
    try:
        logger.info(f"记录参数传输: {request.task_id} 轮次 {request.round_number}")
        
        # 创建参数记录对象
        record = ParameterRecord(
            record_id=f"param_{uuid.uuid4().hex[:16]}",
            task_id=request.task_id,
            round_number=request.round_number,
            participant_id=request.participant_id,
            participant_role=ParticipantRole(request.participant_role),
            parameter_hash=request.parameter_hash,
            parameter_size=request.parameter_size,
            timestamp=datetime.utcnow()
        )
        
        # 记录到区块链
        transaction = await blockchain_service.record_parameter_transfer(record)
        
        return ParameterRecordResponse(
            success=True,
            message="参数传输记录成功",
            record_id=record.record_id,
            transaction_hash=transaction.tx_hash,
            timestamp=transaction.timestamp
        )
        
    except Exception as e:
        logger.error(f"记录参数传输失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"记录参数传输失败: {str(e)}"
        )


@router.post("/blockchain/verification/proof", response_model=VerificationProofResponse)
async def record_verification_proof(
    request: VerificationProofRequest,
    blockchain_service: BlockchainService = Depends(get_blockchain_service)
):
    """
    记录验证证明到区块链
    
    Args:
        request: 验证证明请求
        blockchain_service: 区块链服务实例
        
    Returns:
        VerificationProofResponse: 记录结果
    """
    try:
        logger.info(f"记录验证证明: {request.task_id} 水印 {request.watermark_id}")
        
        # 创建验证证明对象
        proof = VerificationProof(
            proof_id=f"proof_{uuid.uuid4().hex[:16]}",
            task_id=request.task_id,
            watermark_id=request.watermark_id,
            verification_result=request.verification_result,
            confidence_score=request.confidence_score,
            verification_timestamp=datetime.utcnow(),
            blockchain_evidence=[]
        )
        
        # 记录到区块链
        transaction = await blockchain_service.record_verification_proof(proof)
        
        return VerificationProofResponse(
            success=True,
            message="验证证明记录成功",
            proof_id=proof.proof_id,
            transaction_hash=transaction.tx_hash,
            timestamp=transaction.timestamp
        )
        
    except Exception as e:
        logger.error(f"记录验证证明失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"记录验证证明失败: {str(e)}"
        )


@router.get("/blockchain/task/{task_id}/evidence")
async def get_task_blockchain_evidence(
    task_id: str,
    blockchain_service: BlockchainService = Depends(get_blockchain_service)
):
    """
    获取任务的区块链证据
    
    Args:
        task_id: 任务ID
        blockchain_service: 区块链服务实例
        
    Returns:
        Dict: 区块链证据
    """
    try:
        logger.info(f"获取任务区块链证据: {task_id}")
        
        # 获取区块链证据
        evidence = await blockchain_service.get_task_evidence(task_id)
        
        return {
            "task_id": task_id,
            "evidence_count": len(evidence),
            "evidence": evidence,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"获取区块链证据失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"获取区块链证据失败: {str(e)}"
        )


@router.get("/blockchain/transaction/{tx_hash}/status")
async def get_transaction_status(
    tx_hash: str,
    blockchain_service: BlockchainService = Depends(get_blockchain_service)
):
    """
    查询交易状态
    
    Args:
        tx_hash: 交易哈希
        blockchain_service: 区块链服务实例
        
    Returns:
        Dict: 交易状态
    """
    try:
        logger.info(f"查询交易状态: {tx_hash}")
        
        # 验证交易状态
        is_confirmed = await blockchain_service.verify_transaction(tx_hash)
        
        return {
            "transaction_hash": tx_hash,
            "confirmed": is_confirmed,
            "status": "confirmed" if is_confirmed else "pending",
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"查询交易状态失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"查询交易状态失败: {str(e)}"
        )


@router.post("/watermark/generate-save/feature")
async def generate_and_save_feature(request: CreateWatermarkRequest):
    try:
        from ..services.watermark_service import WatermarkGenerator, WatermarkConfig, WatermarkType, FeatureConfig
        # 组装配置
        fc = None
        if request.config and request.config.feature_config:
            fcc = request.config.feature_config
            fc = FeatureConfig(
                num_bits=fcc.num_bits,
                embedding_layers=fcc.embedding_layers or ["conv1", "conv2"],
                bit_position_seed=fcc.bit_position_seed,
                amplitude=fcc.amplitude
            )
        config = WatermarkConfig(watermark_type=WatermarkType.FEATURE, feature_config=fc)
        gen = WatermarkGenerator(config)
        data = gen.generate_watermark(owner_id=request.owner_id, model_id=request.model_id, model_architecture=request.model_architecture)
        # 准备保存 txt
        payload = {
            "owner_id": request.owner_id,
            "model_id": request.model_id,
            "model_architecture": request.model_architecture,
            "feature_config": request.config.feature_config.dict() if request.config and request.config.feature_config else {},
            "feature_data": data.feature_data.__dict__ if data.feature_data else {}
        }
        base_dir = Path(__file__).resolve().parents[2]
        out_dir = base_dir / 'watermark_visualization'
        out_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
        fpath = out_dir / f"{request.model_id}_feature_{ts}.txt"
        fpath.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
        
        # 返回前端期望的数据结构
        return {
            "success": True,
            "feature_data": {
                "bit_pattern": data.feature_data.bit_pattern if data.feature_data else [],
                "embedding_matrix": data.feature_data.embedding_matrix if data.feature_data else [],
                "layer_positions": data.feature_data.layer_positions if data.feature_data else {},
                "verification_key": data.feature_data.verification_key if data.feature_data else ""
            },
            "file_path": f"{request.model_id}_feature_{ts}.txt",
            "watermark_id": data.watermark_id if hasattr(data, 'watermark_id') else str(uuid.uuid4())
        }
    except Exception as e:
        logger.error(f"生成/保存特征水印失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/watermark/generate-save/backdoor")
async def generate_and_save_backdoor(request: CreateWatermarkRequest):
    try:
        from ..services.watermark_service import WatermarkGenerator, WatermarkConfig, WatermarkType, BackdoorConfig, SamplingStrategy, TriggerStrategy
        bc = None
        if request.config and request.config.backdoor_config:
            bcc = request.config.backdoor_config
            bc = BackdoorConfig(
                sampling_strategy=SamplingStrategy(bcc.sampling_strategy),
                trigger_strategy=TriggerStrategy(bcc.trigger_strategy),
                num_samples=bcc.num_samples,
                noise_intensity=bcc.noise_intensity,
                trigger_size=bcc.trigger_size
            )
        config = WatermarkConfig(watermark_type=WatermarkType.BACKDOOR, backdoor_config=bc)
        gen = WatermarkGenerator(config)
        data = gen.generate_watermark(owner_id=request.owner_id, model_id=request.model_id, model_architecture=request.model_architecture)
        
        # 优先使用综合可视化图片，如果没有则使用第一个触发样本
        img_b64 = None
        if data.backdoor_data and data.backdoor_data.summary_visualization:
            img_b64 = data.backdoor_data.summary_visualization
        elif data.backdoor_data and data.backdoor_data.trigger_samples:
            first = data.backdoor_data.trigger_samples[0]
            img_b64 = first.get('triggered_image') or first.get('original_image')
        
        if not img_b64:
            raise RuntimeError('未生成后门样本图像')
        
        # 清理base64字符串
        if 'base64,' in img_b64:
            img_b64 = img_b64.split('base64,', 1)[1]
        img_bytes = base64.b64decode(img_b64)
        
        base_dir = Path(__file__).resolve().parents[2]
        out_dir = base_dir / 'watermark_visualization'
        out_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
        fpath = out_dir / f"{request.model_id}_backdoor_summary_{ts}.png"
        fpath.write_bytes(img_bytes)
        
        # 返回前端期望的数据结构
        return {
            "success": True,
            "backdoor_data": {
                "summary_visualization": img_b64,
                "trigger_samples": data.backdoor_data.trigger_samples if data.backdoor_data else [],
                "sampling_metadata": data.backdoor_data.sampling_metadata if data.backdoor_data else {},
                "class_mapping": data.backdoor_data.class_mapping if data.backdoor_data else {}
            },
            "file_path": f"{request.model_id}_backdoor_summary_{ts}.png",
            "watermark_id": data.watermark_id if hasattr(data, 'watermark_id') else str(uuid.uuid4())
        }
    except Exception as e:
        logger.error(f"生成/保存后门水印失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/blockchain/stats")
async def get_blockchain_stats(
    blockchain_service: BlockchainService = Depends(get_blockchain_service)
):
    """
    获取区块链统计信息
    
    Args:
        blockchain_service: 区块链服务实例
        
    Returns:
        Dict: 区块链统计信息
    """
    try:
        logger.info("获取区块链统计信息")
        
        # 获取统计信息
        stats = await blockchain_service.get_blockchain_stats()
        
        return {
            "blockchain_stats": stats,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"获取区块链统计失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"获取区块链统计失败: {str(e)}"
        )


@router.post("/verification/enhanced")
async def enhanced_verification(
    request: VerificationRequest,
    verifier: ModelOwnershipVerifier = Depends(get_verifier),
    blockchain_service: BlockchainService = Depends(get_blockchain_service)
):
    """
    增强验证（结合区块链证据）
    
    Args:
        request: 验证请求
        verifier: 验证器实例
        blockchain_service: 区块链服务实例
        
    Returns:
        Dict: 增强验证结果
    """
    try:
        logger.info(f"执行增强验证: {request.model_path}")
        
        # 执行基础验证
        basic_result = verifier.verify_ownership(
            model_path=request.model_path,
            watermark_data=request.watermark_data,
            owner_credentials=request.owner_credentials
        )
        
        # 获取区块链增强置信度
        task_id = request.watermark_data.get("task_id", "unknown")
        enhanced_confidence = await blockchain_service.get_enhanced_verification_confidence(
            task_id=task_id,
            original_confidence=basic_result.confidence
        )
        
        # 获取区块链证据
        blockchain_evidence = await blockchain_service.get_task_evidence(task_id)
        
        return {
            "basic_verification": {
                "status": basic_result.status.value,
                "confidence": basic_result.confidence,
                "details": basic_result.details
            },
            "enhanced_verification": {
                "confidence": enhanced_confidence,
                "confidence_boost": enhanced_confidence - basic_result.confidence,
                "blockchain_evidence_count": len(blockchain_evidence)
            },
            "blockchain_evidence": blockchain_evidence,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"增强验证失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"增强验证失败: {str(e)}"
        )


# ==================== 用户认证相关API ====================

try:
    import bcrypt
    import jwt
    from datetime import timedelta
    import os
except ImportError as e:
    logger.error(f"导入认证相关模块失败: {e}")
    raise

# JWT配置
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "fedIPR-secret-key-2025")
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24


class UserService:
    """用户服务类"""
    
    @staticmethod
    def create_jwt_token(user_data: dict) -> str:
        """创建JWT令牌"""
        payload = {
            "user_id": user_data["user_id"],
            "username": user_data["username"],
            "role": user_data["role"],
            "exp": datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS),
            "iat": datetime.utcnow()
        }
        return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    
    @staticmethod
    def verify_jwt_token(token: str) -> dict:
        """验证JWT令牌"""
        try:
            payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
            return {"valid": True, "payload": payload}
        except jwt.ExpiredSignatureError:
            return {"valid": False, "error": "Token expired"}
        except jwt.InvalidTokenError:
            return {"valid": False, "error": "Invalid token"}
    
    @staticmethod
    def get_token_hash(token: str) -> str:
        """获取令牌哈希值，用于会话存储"""
        return hashlib.sha256(token.encode()).hexdigest()


user_service = UserService()


@router.post("/auth/register", response_model=RegisterResponse)
async def register_user(request: UserRegisterRequest):
    """用户注册"""
    try:
        logger.info(f"用户注册请求: {request.username}, 角色: {request.role}")
        
        # 根据角色进行不同的验证和处理
        if request.role == "server":
            # 服务器注册需要审核
            status = "pending" 
            message_suffix = "，服务器账户需要系统审核批准"
            
        else:
            # 客户端直接激活
            status = "active"
            message_suffix = ""
        
        # 构建用户数据
        user_data = {
            'username': request.username,
            'email': request.email,
            'password': request.password,
            'role': request.role,
            'organization': request.organization,
            'status': status
        }
        
        # 添加额外字段
        if request.contact:
            user_data['contact'] = request.contact
        if request.purpose:
            user_data['purpose'] = request.purpose
        
        result = await user_db_service.create_user(user_data)
        
        if result['success']:
            logger.info(f"用户注册成功: {request.username}, ID: {result['user_id']}, 状态: {status}")
            return RegisterResponse(
                success=True,
                message=result['message'] + message_suffix,
                user_id=result['user_id']
            )
        else:
            logger.warning(f"用户注册失败: {request.username} - {result['message']}")
            return RegisterResponse(
                success=False,
                message=result['message']
            )
        
    except Exception as e:
        logger.error(f"用户注册失败: {str(e)}")
        return RegisterResponse(
            success=False,
            message=f"注册失败: {str(e)}"
        )


@router.post("/auth/login", response_model=LoginResponse)
async def login_user(request: UserLoginRequest, response: Response, req: Request = None):
    """用户登录"""
    try:
        logger.info(f"用户登录请求: {request.username}")
        
        # 使用数据库服务验证用户
        auth_result = await user_db_service.authenticate_user(request.username, request.password)
        
        if auth_result['success']:
            user_data = auth_result['user']
            
            # 创建JWT令牌
            token = user_service.create_jwt_token(user_data)
            
            # 创建会话记录
            token_hash = user_service.get_token_hash(token)
            expires_at = datetime.utcnow() + timedelta(hours=JWT_EXPIRATION_HOURS)
            ip_address = req.client.host if req else None
            user_agent = req.headers.get("user-agent") if req else None
            
            await user_db_service.create_session(
                user_data['user_id'], token_hash, expires_at, ip_address, user_agent
            )
            
            # 设置session cookie
            response.set_cookie(
                key="fedipr_session",
                value=token_hash,
                max_age=JWT_EXPIRATION_HOURS * 3600,  # 秒
                httponly=True,
                secure=False,  # 开发环境设为False，生产环境应为True
                samesite="lax"
            )
            
            # 创建用户响应
            user_response = UserResponse(
                user_id=user_data["user_id"],
                username=user_data["username"],
                email=user_data["email"],
                role=user_data["role"],
                organization=user_data["organization"],
                status=user_data["status"],
                created_at=user_data["created_at"],
                last_login=user_data["last_login"]
            )
            
            logger.info(f"用户登录成功: {request.username}")
            
            return LoginResponse(
                success=True,
                message=auth_result['message'],
                token=token,
                user=user_response
            )
        else:
            logger.warning(f"用户登录失败: {request.username} - {auth_result['message']}")
            return LoginResponse(
                success=False,
                message=auth_result['message']
            )
            
    except Exception as e:
        logger.error(f"用户登录失败: {str(e)}")
        return LoginResponse(
            success=False,
            message=f"登录失败: {str(e)}"
        )


@router.post("/auth/verify-token", response_model=TokenVerifyResponse)
async def verify_token(request: TokenVerifyRequest):
    """验证JWT令牌"""
    try:
        # 首先验证JWT令牌格式
        jwt_result = user_service.verify_jwt_token(request.token)
        
        if jwt_result["valid"]:
            # 验证数据库会话
            token_hash = user_service.get_token_hash(request.token)
            session_user = await user_db_service.validate_session(token_hash)
            
            if session_user:
                user_response = UserResponse(
                    user_id=session_user["user_id"],
                    username=session_user["username"],
                    email=session_user["email"],
                    role=session_user["role"],
                    organization=session_user["organization"],
                    status=session_user["status"],
                    created_at=session_user["created_at"],
                    last_login=session_user["last_login"]
                )
                
                return TokenVerifyResponse(
                    valid=True,
                    user=user_response,
                    message="令牌有效"
                )
            else:
                return TokenVerifyResponse(
                    valid=False,
                    message="会话已过期或无效"
                )
        else:
            return TokenVerifyResponse(
                valid=False,
                message=jwt_result.get("error", "令牌无效")
            )
            
    except Exception as e:
        logger.error(f"令牌验证失败: {str(e)}")
        return TokenVerifyResponse(
            valid=False,
            message=f"令牌验证失败: {str(e)}"
        )


@router.get("/auth/logout")
async def logout_user(response: Response, request: Request):
    """用户登出"""
    try:
        # 清除session cookie
        response.delete_cookie(key="fedipr_session")
        
        # 从数据库中删除会话（如果存在）
        fedipr_session = request.cookies.get("fedipr_session")
        if fedipr_session:
            try:
                await user_db_service.delete_session(fedipr_session)
            except Exception as e:
                logger.warning(f"清除数据库会话失败: {str(e)}")
        
        logger.info("用户登出成功")
        
        return {"success": True, "message": "登出成功"}
        
    except Exception as e:
        logger.error(f"用户登出失败: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"登出失败: {str(e)}"
        )

