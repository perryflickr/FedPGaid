"""
Pydantic 数据模型定义

该文件为 FastAPI 路由使用到的请求/响应模型，
用于避免因误删导致的导入失败从而阻塞服务启动。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Union
from datetime import datetime
from pydantic import BaseModel, Field


# ===================== 通用与健康检查/错误 =====================

class ErrorResponse(BaseModel):
	error: str
	timestamp: str
	detail: Optional[str] = None


class HealthResponse(BaseModel):
	status: str
	timestamp: str
	version: str


# ===================== 水印相关请求/响应 =====================

class BackdoorConfigModel(BaseModel):
	sampling_strategy: Optional[str] = Field(None, description="采样策略，如 'random' 等")
	trigger_strategy: Optional[str] = Field(None, description="触发策略，如 'patch' 等")
	num_samples: Optional[int] = 10
	noise_intensity: Optional[float] = 0.1
	trigger_size: Optional[int] = 4


class FeatureConfigModel(BaseModel):
	num_bits: Optional[int] = 20
	embedding_layers: Optional[List[str]] = None
	bit_position_seed: Optional[int] = None
	amplitude: Optional[float] = 1.0


class WatermarkConfigModel(BaseModel):
	watermark_type: Optional[str] = Field(
		None, description="水印类型: 'backdoor', 'feature', 或 'both'"
	)
	backdoor_config: Optional[BackdoorConfigModel] = None
	feature_config: Optional[FeatureConfigModel] = None


class CreateWatermarkRequest(BaseModel):
	owner_id: str
	model_id: str
	model_architecture: Optional[str] = Field(
		None, description="模型结构标识，例如 'alexnet', 'resnet18' 等"
	)
	config: Optional[WatermarkConfigModel] = None

# 兼容旧命名，避免历史代码导入失败
WatermarkCreateRequest = CreateWatermarkRequest


class BackdoorDataModel(BaseModel):
	trigger_samples: Optional[List[Dict[str, Any]]] = None
	sampling_metadata: Optional[Dict[str, Any]] = None
	class_mapping: Optional[Dict[str, Any]] = None
	noise_pattern: Optional[Any] = None
	# 用于前端展示的综合图（可选，base64 PNG）
	summary_visualization: Optional[str] = None


class FeatureDataModel(BaseModel):
	bit_pattern: Optional[List[int]] = None
	embedding_matrix: Optional[List[List[float]]] = None
	layer_positions: Optional[Dict[str, Any]] = None
	verification_key: Optional[str] = None


class WatermarkResponse(BaseModel):
	watermark_id: str
	owner_id: str
	model_id: str
	watermark_type: Optional[str] = None
	creation_timestamp: Optional[str] = None
	version: Optional[str] = None
	digital_signature: Optional[str] = None
	passport_kwargs: Optional[Dict[str, Any]] = None

	backdoor_data: Optional[BackdoorDataModel] = None
	feature_data: Optional[FeatureDataModel] = None


# ===================== 验证相关 =====================

class VerificationRequest(BaseModel):
	model_path: str
	watermark_data: Dict[str, Any]
	owner_credentials: Optional[Dict[str, Any]] = None


class VerificationResponse(BaseModel):
	status: str
	confidence: float
	details: Optional[Union[str, Dict[str, Any]]] = None
	timestamp: Optional[str] = None
	model_id: Optional[str] = None
	owner_id: Optional[str] = None
	evidence: Optional[Any] = None


class VerificationHistoryResponse(BaseModel):
	verifications: List[VerificationResponse]
	total_count: int


# ===================== 模型/所有者/系统统计 =====================

class ModelInfo(BaseModel):
	model_id: str
	model_name: str
	architecture: Optional[str] = None
	owner_id: Optional[str] = None
	creation_time: Optional[str] = None
	watermark_status: Optional[str] = None


class OwnerInfo(BaseModel):
	owner_id: str
	owner_name: str
	public_key: Optional[str] = None
	registration_time: Optional[str] = None
	models_count: Optional[int] = 0


class SystemStats(BaseModel):
	total_models: int
	total_owners: int
	total_verifications: int
	successful_verifications: int
	system_uptime: str


# ===================== 用户/认证相关 =====================

class UserRegisterRequest(BaseModel):
	username: str
	email: str
	password: str
	role: str
	organization: Optional[str] = None
	contact: Optional[str] = None
	purpose: Optional[str] = None


class RegisterResponse(BaseModel):
	success: bool
	message: str
	user_id: Optional[str] = None


class UserLoginRequest(BaseModel):
	username: str
	password: str


class UserResponse(BaseModel):
	user_id: str
	username: str
	email: Optional[str] = None
	role: Optional[str] = None
	organization: Optional[str] = None
	status: Optional[str] = None
	# 接受 ISO 字符串或 datetime，兼容不同存储返回
	created_at: Optional[Union[str, datetime]] = None
	last_login: Optional[Union[str, datetime]] = None


class LoginResponse(BaseModel):
	success: bool
	message: str
	token: Optional[str] = None
	user: Optional[UserResponse] = None


class TokenVerifyRequest(BaseModel):
	token: str


class TokenVerifyResponse(BaseModel):
	valid: bool
	message: Optional[str] = None
	user: Optional[UserResponse] = None


class UserUpdateRequest(BaseModel):
	user_id: Optional[str] = None
	username: Optional[str] = None
	email: Optional[str] = None
	password: Optional[str] = None
	role: Optional[str] = None
	organization: Optional[str] = None
	status: Optional[str] = None


# ===================== 前端可视化相关 =====================

class WatermarkVisualizationRequest(BaseModel):
	watermark_id: Optional[str] = None
	visualization_type: str = Field(
		..., description="可视化类型: 'backdoor' | 'feature' | 'both'"
	)


class BackdoorVisualization(BaseModel):
	trigger_images: List[str]
	original_images: List[str]
	class_labels: List[str]
	noise_overlay: Optional[str] = None


class FeatureVisualization(BaseModel):
	embedding_heatmap: Optional[str] = None
	bit_distribution: Optional[Dict[str, Any]] = None
	layer_analysis: Optional[Dict[str, Any]] = None


class WatermarkVisualizationResponse(BaseModel):
	watermark_id: Optional[str] = None
	watermark_type: str
	backdoor_visualization: Optional[BackdoorVisualization] = None
	feature_visualization: Optional[FeatureVisualization] = None
	success: bool = True


# ===================== 联邦训练相关 =====================

class LossBreakdown(BaseModel):
	original: float = 0.0
	backdoor: float = 0.0
	feature: float = 0.0


class TrainStartRequest(BaseModel):
	task_id: str
	model_id: str
	model_architecture: str = Field(..., description="alexnet | resnet")
	init_params: Optional[Dict[str, Any]] = Field(None, description="初始参数预设，例如 {preset: 'resnet18_cifar10'}")
	weight_type: Optional[str] = Field('gamma', description="gamma | kernel")
	loss_weights: Optional[Dict[str, float]] = Field(default_factory=lambda: {"backdoor": 0.2, "feature": 0.2})
	watermark_ref: Optional[Dict[str, Any]] = Field(default_factory=dict, description="后端读取的水印引用信息")
	epochs: int = 10


class TrainStartResponse(BaseModel):
	success: bool
	task_id: str
	message: str


class TrainProgress(BaseModel):
	task_id: str
	status: str = Field('running', description="running | completed | failed")
	current_epoch: int = 0
	total_epochs: int = 0
	percent: float = 0.0
	loss: LossBreakdown = Field(default_factory=LossBreakdown)
	train_acc: float = 0.0
	val_acc: float = 0.0
	logs: Optional[List[str]] = None

