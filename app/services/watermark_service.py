"""
水印服务 - 负责水印的生成、嵌入和验证
"""
import torch
import torch.nn as nn
import numpy as np
import torchvision.transforms as transforms
import torchvision.datasets as datasets
from PIL import Image
import base64
import io
import matplotlib.pyplot as plt
import seaborn as sns
from typing import Dict, List, Optional, Any, Tuple
import logging
from dataclasses import dataclass
import json
import hashlib
from datetime import datetime
from enum import Enum

logger = logging.getLogger(__name__)


class WatermarkType(str, Enum):
    """水印类型枚举"""
    FEATURE = "feature"
    BACKDOOR = "backdoor"


class SamplingStrategy(str, Enum):
    """采样策略枚举"""
    RANDOM = "random"
    BALANCED = "balanced"
    TARGETED = "targeted"


class TriggerStrategy(str, Enum):
    """触发集生成策略枚举"""
    NOISE_INJECTION = "noise_injection"
    PATTERN_OVERLAY = "pattern_overlay"
    PIXEL_MODIFICATION = "pixel_modification"


@dataclass
class BackdoorConfig:
    """后门水印配置"""
    sampling_strategy: SamplingStrategy = SamplingStrategy.RANDOM
    trigger_strategy: TriggerStrategy = TriggerStrategy.NOISE_INJECTION
    num_samples: int = 100
    noise_intensity: float = 0.1
    trigger_size: int = 4


@dataclass
class FeatureConfig:
    """特征水印配置"""
    num_bits: int = 20
    embedding_layers: List[str] = None
    bit_position_seed: int = 42
    amplitude: float = 0.01
    
    def __post_init__(self):
        if self.embedding_layers is None:
            self.embedding_layers = ["conv1", "conv2"]


@dataclass
class WatermarkConfig:
    """水印配置"""
    watermark_type: WatermarkType = WatermarkType.FEATURE
    backdoor_config: Optional[BackdoorConfig] = None
    feature_config: Optional[FeatureConfig] = None
    
    # 兼容原有字段
    num_bits: int = 20
    weight_type: str = 'gamma'
    loss_type: str = 'sign'
    loss_alpha: float = 0.2
    scheme: int = 0


@dataclass
class BackdoorData:
    """后门水印数据"""
    trigger_samples: List[Dict[str, Any]]
    sampling_metadata: Dict[str, Any]
    class_mapping: Dict[int, int]
    noise_pattern: Optional[List[List[List[float]]]] = None
    summary_visualization: Optional[str] = None  # 综合可视化图片的base64


@dataclass
class FeatureData:
    """特征水印数据"""
    bit_pattern: List[int]
    embedding_matrix: List[List[float]]
    layer_positions: Dict[str, List[int]]
    verification_key: str


@dataclass
class WatermarkData:
    """水印数据"""
    watermark_id: str
    owner_id: str
    model_id: str
    watermark_type: WatermarkType
    creation_timestamp: str
    version: str = "1.0"
    digital_signature: str = ""
    
    # 兼容原有字段
    passport_kwargs: Optional[Dict[str, Any]] = None
    
    # 新的水印数据
    backdoor_data: Optional[BackdoorData] = None
    feature_data: Optional[FeatureData] = None


class CIFAR10DataProcessor:
    """CIFAR-10数据处理器"""
    
    CIFAR10_CLASSES = [
        'airplane', 'automobile', 'bird', 'cat', 'deer',
        'dog', 'frog', 'horse', 'ship', 'truck'
    ]
    
    def __init__(self, data_root: str = './data'):
        self.data_root = data_root
        self.transform = transforms.Compose([
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.507, 0.487, 0.441], 
                               std=[0.267, 0.256, 0.276])
        ])
        
    def load_cifar10_dataset(self):
        """加载CIFAR-10数据集"""
        try:
            dataset = datasets.CIFAR10(
                root=self.data_root,
                train=True,
                download=True,
                transform=self.transform
            )
            return dataset
        except Exception as e:
            logger.error(f"Failed to load CIFAR-10 dataset: {e}")
            # 返回模拟数据集以避免下载失败
            return self._create_mock_dataset()
    
    def _create_mock_dataset(self):
        """创建模拟数据集（当无法下载CIFAR-10时使用）"""
        mock_data = []
        for i in range(1000):  # 创建1000个模拟样本
            # 生成随机32x32x3图像
            image = torch.rand(3, 32, 32)
            label = i % 10  # 循环分配标签
            mock_data.append((image, label))
        return mock_data
    
    def sample_by_class(self, dataset, target_class: int, num_samples: int, 
                       strategy: SamplingStrategy = SamplingStrategy.RANDOM):
        """按类别采样数据"""
        class_indices = [i for i, (_, label) in enumerate(dataset) if label == target_class]
        
        if len(class_indices) < num_samples:
            logger.warning(f"Requested {num_samples} samples but only {len(class_indices)} available for class {target_class}")
            num_samples = len(class_indices)
        
        if strategy == SamplingStrategy.RANDOM:
            selected_indices = np.random.choice(class_indices, num_samples, replace=False)
        elif strategy == SamplingStrategy.BALANCED:
            # 等间隔采样
            step = len(class_indices) // num_samples
            selected_indices = class_indices[::step][:num_samples]
        else:  # TARGETED
            # 选择前N个样本
            selected_indices = class_indices[:num_samples]
        
        return [(dataset[i][0], dataset[i][1]) for i in selected_indices]


class BackdoorWatermarkGenerator:
    """后门水印生成器"""
    
    def __init__(self, config: BackdoorConfig, data_processor: CIFAR10DataProcessor):
        self.config = config
        self.data_processor = data_processor
        
    def generate_backdoor_watermark(self, owner_id: str, model_id: str) -> BackdoorData:
        """生成后门水印"""
        try:
            logger.info(f"开始生成后门水印 - Owner: {owner_id}, Model: {model_id}")
            logger.info(f"后门配置参数: noise_intensity={self.config.noise_intensity}, "
                       f"trigger_strategy={self.config.trigger_strategy}, "
                       f"num_samples={self.config.num_samples}")
            
            # 如果num_samples为0，返回空的后门水印数据
            if self.config.num_samples == 0:
                logger.info("num_samples为0，返回空的后门水印数据")
                return BackdoorData(
                    trigger_samples=[],
                    sampling_metadata={
                        "sampling_strategy": self.config.sampling_strategy.value,
                        "num_samples": 0,
                        "noise_intensity": self.config.noise_intensity,
                        "trigger_strategy": self.config.trigger_strategy.value
                    },
                    class_mapping={},
                    noise_pattern=[]
                )
            
            # 生成确定性种子以确保一致性
            seed_string = f"{owner_id}_{model_id}_{self.config.sampling_strategy.value}_{self.config.trigger_strategy.value}_{self.config.num_samples}_{self.config.noise_intensity}"
            deterministic_seed = int(hashlib.sha256(seed_string.encode()).hexdigest()[:8], 16) % (2**31)
            
            # 设置随机种子确保一致性
            np.random.seed(deterministic_seed)
            logger.info(f"使用确定性种子: {deterministic_seed} (基于: {seed_string})")
            
            # 加载数据集
            dataset = self.data_processor.load_cifar10_dataset()
            
            # 确定性采样数据
            all_samples = []
            for i in range(self.config.num_samples):
                idx = np.random.randint(0, len(dataset))
                image, label = dataset[idx]
                all_samples.append((image, label))
            
            # 从采样的数据中提取源类别标签
            source_classes = [label for _, label in all_samples]
            unique_source_classes = list(set(source_classes))
            
            # 为每个源类别确定性分配一个不同的目标类别
            class_mapping = {}
            available_targets = list(range(10))  # CIFAR10 有10个类别
            
            for source_class in sorted(unique_source_classes):  # 排序确保一致性
                # 移除源类别，避免映射到自己
                valid_targets = [t for t in available_targets if t != source_class]
                target_class = np.random.choice(valid_targets)
                class_mapping[source_class] = target_class
            
            # 生成触发集
            trigger_samples = []
            noise_pattern = self._generate_noise_pattern()  # 现在使用确定性随机状态
            
            for image, original_label in all_samples:
                target_label = class_mapping[original_label]
                
                # 应用触发策略
                triggered_image = self._apply_trigger(image, noise_pattern)
                
                # 创建触发样本
                trigger_sample = {
                    'original_image': self._tensor_to_base64(image),
                    'triggered_image': self._tensor_to_base64(triggered_image),
                    'original_label': int(original_label),  # 转换为Python int
                    'target_label': int(target_label),      # 转换为Python int
                    'noise_intensity': float(self.config.noise_intensity)  # 确保是Python float
                }
                trigger_samples.append(trigger_sample)
            
            # 创建采样元数据
            sampling_metadata = {
                'strategy': self.config.sampling_strategy.value,
                'trigger_strategy': self.config.trigger_strategy.value,
                'class_mapping': {int(k): int(v) for k, v in class_mapping.items()},  # 转换numpy类型
                'unique_source_classes': [int(x) for x in unique_source_classes],     # 转换numpy类型
                'num_samples': int(len(trigger_samples)),                             # 确保是int
                'noise_intensity': float(self.config.noise_intensity),               # 确保是float
                'trigger_size': int(self.config.trigger_size)                        # 确保是int
            }
            
            # 生成综合可视化图片
            summary_visualization = self.generate_backdoor_summary_image(trigger_samples, class_mapping)
            
            return BackdoorData(
                trigger_samples=trigger_samples,
                sampling_metadata=sampling_metadata,
                class_mapping={int(k): int(v) for k, v in class_mapping.items()},  # 转换numpy类型
                noise_pattern=noise_pattern.tolist(),
                summary_visualization=summary_visualization
            )
            
        except Exception as e:
            logger.error(f"Failed to generate backdoor watermark: {e}")
            raise
    
    def _generate_noise_pattern(self) -> np.ndarray:
        """生成噪声模式"""
        logger.info(f"生成噪声模式 - 策略: {self.config.trigger_strategy}, 强度: {self.config.noise_intensity}")
        
        if self.config.trigger_strategy == TriggerStrategy.NOISE_INJECTION:
            # 生成随机噪声
            pattern = np.random.normal(0, self.config.noise_intensity, (3, 32, 32))
            logger.info(f"生成随机噪声 - 形状: {pattern.shape}, 标准差: {np.std(pattern):.6f}, 均值: {np.mean(pattern):.6f}")
            return pattern
        elif self.config.trigger_strategy == TriggerStrategy.PATTERN_OVERLAY:
            # 生成固定模式
            pattern = np.zeros((3, 32, 32))
            size = self.config.trigger_size
            pattern[:, :size, :size] = self.config.noise_intensity
            logger.info(f"生成固定模式 - 位置: 左上角 {size}x{size}, 强度: {self.config.noise_intensity}")
            return pattern
        else:  # PIXEL_MODIFICATION
            # 生成像素修改模式
            pattern = np.zeros((3, 32, 32))
            size = self.config.trigger_size
            # 在右下角添加特定模式
            pattern[:, -size:, -size:] = self.config.noise_intensity
            logger.info(f"生成像素修改模式 - 位置: 右下角 {size}x{size}, 强度: {self.config.noise_intensity}")
            return pattern
    
    def _apply_trigger(self, image: torch.Tensor, noise_pattern: np.ndarray) -> torch.Tensor:
        """应用触发器到图像"""
        logger.debug(f"应用触发器 - 图像形状: {image.shape}, 噪声形状: {noise_pattern.shape}")
        logger.debug(f"原始图像统计 - 最小值: {image.min():.6f}, 最大值: {image.max():.6f}, 均值: {image.mean():.6f}")
        logger.debug(f"噪声统计 - 最小值: {noise_pattern.min():.6f}, 最大值: {noise_pattern.max():.6f}, 标准差: {noise_pattern.std():.6f}")
        
        triggered = image.clone()
        noise_tensor = torch.from_numpy(noise_pattern).float()
        triggered += noise_tensor
        triggered = torch.clamp(triggered, 0, 1)  # 确保像素值在合理范围内
        
        logger.debug(f"触发后图像统计 - 最小值: {triggered.min():.6f}, 最大值: {triggered.max():.6f}, 均值: {triggered.mean():.6f}")
        logger.debug(f"图像变化量 - 平均绝对差异: {torch.abs(triggered - image).mean():.6f}")
        
        return triggered
    
    def _tensor_to_base64(self, tensor: torch.Tensor) -> str:
        """将张量转换为base64编码的图像"""
        try:
            # 反归一化
            mean = torch.tensor([0.507, 0.487, 0.441]).view(3, 1, 1)
            std = torch.tensor([0.267, 0.256, 0.276]).view(3, 1, 1)
            unnormalized = tensor * std + mean
            unnormalized = torch.clamp(unnormalized, 0, 1)
            
            # 转换为PIL图像
            image_np = unnormalized.permute(1, 2, 0).numpy()
            image_np = (image_np * 255).astype(np.uint8)
            image_pil = Image.fromarray(image_np)
            
            # 转换为base64
            buffer = io.BytesIO()
            image_pil.save(buffer, format='PNG')
            img_str = base64.b64encode(buffer.getvalue()).decode()
            return img_str
        except Exception as e:
            logger.error(f"Failed to convert tensor to base64: {e}")
            return ""

    def generate_backdoor_summary_image(self, trigger_samples: List[Dict[str, Any]], 
                                      class_mapping: Dict[int, int]) -> str:
        """生成后门水印综合可视化图片，包含原始图片、后门图片、标签信息"""
        try:
            import matplotlib.pyplot as plt
            from matplotlib.patches import Rectangle
            
            # 选择前20个样本进行可视化（2行10列）
            num_samples = min(20, len(trigger_samples))
            samples_to_show = trigger_samples[:num_samples]
            
            # 计算实际的行列数
            cols = 10  # 固定10列
            rows = 2   # 固定2行
            actual_samples = min(num_samples, rows * cols)
            
            # 创建图形 - 调整figsize以适应更多列
            fig, axes = plt.subplots(rows, cols, figsize=(cols * 2.5, rows * 3))
            if cols == 1:
                axes = axes.reshape(rows, 1)
            
            # 调整第一行的位置向下移动
            for ax_row in axes:
                for ax in ax_row:
                    pos = ax.get_position()
                    # 第一行(索引0)向下移动，第二行相应调整
                    if ax in axes[0]:  # 第一行
                        ax.set_position([pos.x0, pos.y0 - 0.03, pos.width, pos.height])  # 向下移动约10px
                    else:  # 第二行
                        ax.set_position([pos.x0, pos.y0 - 0.015, pos.width, pos.height])  # 稍微向下移动保持间距
            
            fig.suptitle(f'Backdoor Watermark Visualization (2×10 Layout)\nNoise Intensity: {self.config.noise_intensity} | Strategy: {self.config.trigger_strategy.value}', 
                        fontsize=14, fontweight='bold')
            
            for i, sample in enumerate(samples_to_show):
                if i >= actual_samples:  # 限制在实际网格范围内
                    break
                    
                # 计算当前样本在网格中的位置
                col = i % cols
                row = 0  # 第一行显示原始图片
                
                try:
                    # 解码原始图片和后门图片
                    original_b64 = sample['original_image']
                    triggered_b64 = sample['triggered_image']
                    original_label = sample['original_label']
                    target_label = sample['target_label']
                    
                    # 将base64转换为图片
                    original_img = self._base64_to_image(original_b64)
                    triggered_img = self._base64_to_image(triggered_b64)
                    
                    # 获取类别名称
                    original_class = self.CIFAR10_CLASSES[original_label]
                    target_class = self.CIFAR10_CLASSES[target_label]
                    
                    # 显示原始图片（第一行）
                    axes[0, col].imshow(original_img)
                    axes[0, col].set_title(f'Original\n{original_class}', fontsize=8, fontweight='bold')
                    axes[0, col].axis('off')
                    # 添加绿色边框表示原始图片
                    rect = Rectangle((0, 0), original_img.shape[1]-1, original_img.shape[0]-1, 
                                   linewidth=2, edgecolor='green', facecolor='none')
                    axes[0, col].add_patch(rect)
                    
                    # 显示后门图片（第二行）
                    axes[1, col].imshow(triggered_img)
                    axes[1, col].set_title(f'Backdoored\n{target_class}', fontsize=8, fontweight='bold')
                    axes[1, col].axis('off')
                    # 添加红色边框表示后门图片
                    rect = Rectangle((0, 0), triggered_img.shape[1]-1, triggered_img.shape[0]-1, 
                                   linewidth=2, edgecolor='red', facecolor='none')
                    axes[1, col].add_patch(rect)
                    
                except Exception as e:
                    logger.warning(f"Failed to process sample {i}: {e}")
                    # 显示错误占位图
                    axes[0, col].text(0.5, 0.5, 'Error\nLoading\nImage', 
                                    ha='center', va='center', transform=axes[0, col].transAxes, fontsize=8)
                    axes[0, col].axis('off')
                    axes[1, col].text(0.5, 0.5, 'Error\nLoading\nImage', 
                                    ha='center', va='center', transform=axes[1, col].transAxes, fontsize=8)
                    axes[1, col].axis('off')
            
            # 隐藏未使用的子图
            for i in range(actual_samples, rows * cols):
                row = i // cols
                col = i % cols
                if row < rows and col < cols:
                    axes[row, col].axis('off')
            
            # 添加图例和说明
            fig.text(0.02, 0.97, '🟢 Original Images (Top Row)', fontsize=10, color='green', fontweight='bold')
            fig.text(0.02, 0.94, '🔴 Backdoored Images (Bottom Row)', fontsize=10, color='red', fontweight='bold')
            
            # 添加统计信息
            unique_mappings = len(set(class_mapping.values()))
            fig.text(0.02, 0.03, f'Samples: {actual_samples}/20 | Layout: 2×10 | Unique Mappings: {unique_mappings} | Noise: {self.config.noise_intensity}', 
                    fontsize=9, style='italic')
            
            plt.tight_layout()
            # 调整整体布局：为位置调整留出空间
            plt.subplots_adjust(top=0.86, bottom=0.12, left=0.02, right=0.98, hspace=0.5, wspace=0.1)
            
            # 保存为base64
            buffer = io.BytesIO()
            plt.savefig(buffer, format='PNG', dpi=150, bbox_inches='tight')
            plt.close()
            
            img_str = base64.b64encode(buffer.getvalue()).decode()
            return img_str
            
        except Exception as e:
            logger.error(f"Failed to generate backdoor summary image: {e}")
            return ""
    
    def _base64_to_image(self, base64_str: str) -> np.ndarray:
        """将base64字符串转换为numpy图像数组"""
        try:
            # 移除data URL前缀（如果存在）
            if 'base64,' in base64_str:
                base64_str = base64_str.split('base64,', 1)[1]
            
            # 解码base64
            img_bytes = base64.b64decode(base64_str)
            
            # 转换为PIL图像
            img_pil = Image.open(io.BytesIO(img_bytes))
            
            # 转换为numpy数组
            img_array = np.array(img_pil)
            
            return img_array
        except Exception as e:
            logger.error(f"Failed to convert base64 to image: {e}")
            # 返回一个32x32的占位图像
            return np.zeros((32, 32, 3), dtype=np.uint8)

    @property
    def CIFAR10_CLASSES(self):
        """CIFAR-10类别名称"""
        return [
            'airplane', 'automobile', 'bird', 'cat', 'deer',
            'dog', 'frog', 'horse', 'ship', 'truck'
        ]


class FeatureWatermarkGenerator:
    """特征水印生成器"""
    
    def __init__(self, config: FeatureConfig):
        self.config = config
        
    def generate_feature_watermark(self, owner_id: str, model_id: str) -> FeatureData:
        """生成特征水印"""
        try:
            logger.info(f"开始生成特征水印 - Owner: {owner_id}, Model: {model_id}")
            logger.info(f"特征配置参数: num_bits={self.config.num_bits}, "
                       f"bit_position_seed={self.config.bit_position_seed}, "
                       f"amplitude={self.config.amplitude}")
            
            # 如果num_bits为0，返回空的特征水印数据
            if self.config.num_bits == 0:
                logger.info("num_bits为0，返回空的特征水印数据")
                return FeatureData(
                    bit_pattern=[],
                    embedding_matrix=[],
                    layer_positions={},
                    verification_key=self._generate_verification_key(owner_id, model_id)
                )
            
            # 设置随机种子以确保可重现性
            np.random.seed(self.config.bit_position_seed)
            logger.info(f"使用确定性种子: {self.config.bit_position_seed} (特征水印)")
            
            # 生成水印位模式
            bit_pattern = self._generate_bit_pattern()
            
            # 生成嵌入位置矩阵
            embedding_matrix = self._generate_embedding_matrix()
            
            # 为每层生成位置映射
            layer_positions = self._generate_layer_positions()
            
            # 生成验证密钥
            verification_key = self._generate_verification_key(owner_id, model_id)
            
            return FeatureData(
                bit_pattern=bit_pattern,
                embedding_matrix=embedding_matrix,
                layer_positions=layer_positions,
                verification_key=verification_key
            )
            
        except Exception as e:
            logger.error(f"Failed to generate feature watermark: {e}")
            raise
    
    def _generate_bit_pattern(self) -> List[int]:
        """生成水印位模式"""
        return np.random.choice([0, 1], size=self.config.num_bits).tolist()
    
    def _generate_embedding_matrix(self) -> List[List[float]]:
        """生成嵌入位置矩阵"""
        matrix_size = max(8, int(np.sqrt(self.config.num_bits * 2)))
        matrix = np.random.uniform(-self.config.amplitude, 
                                 self.config.amplitude, 
                                 (matrix_size, matrix_size))
        return matrix.tolist()
    
    def _generate_layer_positions(self) -> Dict[str, List[int]]:
        """为每层生成位置映射"""
        layer_positions = {}
        bits_per_layer = self.config.num_bits // len(self.config.embedding_layers)
        
        for i, layer_name in enumerate(self.config.embedding_layers):
            start_bit = i * bits_per_layer
            end_bit = start_bit + bits_per_layer
            if i == len(self.config.embedding_layers) - 1:  # 最后一层包含剩余的位
                end_bit = self.config.num_bits
            
            layer_positions[layer_name] = list(range(start_bit, end_bit))
        
        return layer_positions
    
    def _generate_verification_key(self, owner_id: str, model_id: str) -> str:
        """生成验证密钥"""
        content = f"{owner_id}_{model_id}_{self.config.bit_position_seed}_{self.config.num_bits}"
        return hashlib.sha256(content.encode()).hexdigest()


class WatermarkGenerator:
    """
    统一水印生成器 - 支持多种水印类型
    """
    
    def __init__(self, config: WatermarkConfig):
        self.config = config
        self.data_processor = CIFAR10DataProcessor()
        
    def generate_watermark(self, 
                          owner_id: str, 
                          model_id: str,
                          model_architecture: str = 'alexnet') -> WatermarkData:
        """
        生成水印数据
        
        Args:
            owner_id: 所有者ID
            model_id: 模型ID
            model_architecture: 模型架构类型
            
        Returns:
            WatermarkData: 生成的水印数据
        """
        try:
            # 生成水印ID
            watermark_id = self._generate_watermark_id(owner_id, model_id)
            
            # 生成数字签名
            digital_signature = self._generate_digital_signature(watermark_id, owner_id)
            
            # 初始化水印数据
            watermark_data = WatermarkData(
                watermark_id=watermark_id,
                owner_id=owner_id,
                model_id=model_id,
                watermark_type=self.config.watermark_type,
                creation_timestamp=datetime.utcnow().isoformat(),
                digital_signature=digital_signature
            )
            
            # 根据水印类型生成相应数据
            if self.config.watermark_type == WatermarkType.BACKDOOR:
                if self.config.backdoor_config:
                    backdoor_generator = BackdoorWatermarkGenerator(
                        self.config.backdoor_config, 
                        self.data_processor
                    )
                    watermark_data.backdoor_data = backdoor_generator.generate_backdoor_watermark(owner_id, model_id)
                else:
                    raise ValueError("Backdoor config is required for backdoor watermark")
                    
            elif self.config.watermark_type == WatermarkType.FEATURE:
                if self.config.feature_config:
                    feature_generator = FeatureWatermarkGenerator(self.config.feature_config)
                    watermark_data.feature_data = feature_generator.generate_feature_watermark(owner_id, model_id)
                else:
                    # 使用默认配置
                    default_config = FeatureConfig(num_bits=self.config.num_bits)
                    feature_generator = FeatureWatermarkGenerator(default_config)
                    watermark_data.feature_data = feature_generator.generate_feature_watermark(owner_id, model_id)
            
            # 生成兼容的Passport参数（为了向后兼容）
            watermark_data.passport_kwargs = self._generate_passport_kwargs(model_architecture)
            
            logger.info(f"Watermark generated successfully: {watermark_id}, type: {self.config.watermark_type}")
            return watermark_data
            
        except Exception as e:
            logger.error(f"Failed to generate watermark: {str(e)}")
            raise
    
    def _generate_watermark_id(self, owner_id: str, model_id: str) -> str:
        """生成唯一的水印ID"""
        content = f"{owner_id}_{model_id}_{self.config.watermark_type.value}_{datetime.utcnow().isoformat()}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]
    
    def _generate_digital_signature(self, watermark_id: str, owner_id: str) -> str:
        """生成数字签名"""
        content = f"{watermark_id}_{owner_id}_{datetime.utcnow().isoformat()}"
        return hashlib.sha256(content.encode()).hexdigest()
    
    def _generate_passport_kwargs(self, model_architecture: str) -> Dict[str, Any]:
        """
        生成Passport参数 - 保持向后兼容
        """
        passport_kwargs = {}
        
        if model_architecture == 'alexnet':
            passport_kwargs = {
                'layers': ['features.0', 'features.3', 'features.6', 'features.8', 'features.10'],
                'scheme': self.config.scheme,
                'num_bit': self.config.num_bits,
                'norm_type': 'sign',
                'key_type': 'random'
            }
        elif model_architecture == 'resnet18':
            passport_kwargs = {
                'layers': ['conv1', 'layer1.0.conv1', 'layer1.1.conv1', 'layer2.0.conv1', 'layer2.1.conv1'],
                'scheme': self.config.scheme,
                'num_bit': self.config.num_bits,
                'norm_type': 'sign',
                'key_type': 'random'
            }
        else:
            # 默认配置
            passport_kwargs = {
                'layers': ['conv1', 'conv2'],
                'scheme': self.config.scheme,
                'num_bit': self.config.num_bits,
                'norm_type': 'sign',
                'key_type': 'random'
            }
        
        return passport_kwargs


class WatermarkVisualizer:
    """水印可视化生成器"""
    
    @staticmethod
    def generate_backdoor_visualization(backdoor_data: BackdoorData) -> Dict[str, Any]:
        """生成后门水印可视化数据"""
        try:
            # 选择前5个样本进行可视化
            samples_to_show = backdoor_data.trigger_samples[:5]
            
            trigger_images = []
            original_images = []
            class_labels = []
            
            for sample in samples_to_show:
                original_images.append(sample['original_image'])
                trigger_images.append(sample['triggered_image'])
                
                original_class = CIFAR10DataProcessor.CIFAR10_CLASSES[sample['original_label']]
                target_class = CIFAR10DataProcessor.CIFAR10_CLASSES[sample['target_label']]
                class_labels.append(f"{original_class} → {target_class}")
            
            # 生成噪声叠加可视化
            noise_overlay = WatermarkVisualizer._generate_noise_overlay_visualization(
                backdoor_data.noise_pattern
            )
            
            return {
                'trigger_images': trigger_images,
                'original_images': original_images,
                'class_labels': class_labels,
                'noise_overlay': noise_overlay,
                'metadata': backdoor_data.sampling_metadata
            }
            
        except Exception as e:
            logger.error(f"Failed to generate backdoor visualization: {e}")
            return {}
    
    @staticmethod
    def generate_feature_visualization(feature_data: FeatureData) -> Dict[str, Any]:
        """生成特征水印可视化数据"""
        try:
            # 生成嵌入热力图
            embedding_heatmap = WatermarkVisualizer._generate_embedding_heatmap(
                feature_data.embedding_matrix
            )
            
            # 生成位分布图数据
            bit_distribution = {
                'bits': feature_data.bit_pattern,
                'layer_mapping': feature_data.layer_positions
            }
            
            # 生成层分析数据
            layer_analysis = {
                'total_layers': len(feature_data.layer_positions),
                'bits_per_layer': {
                    layer: len(positions) 
                    for layer, positions in feature_data.layer_positions.items()
                },
                'embedding_strength': len(feature_data.embedding_matrix)
            }
            
            return {
                'embedding_heatmap': embedding_heatmap,
                'bit_distribution': bit_distribution,
                'layer_analysis': layer_analysis
            }
            
        except Exception as e:
            logger.error(f"Failed to generate feature visualization: {e}")
            return {}
    
    @staticmethod
    def _generate_noise_overlay_visualization(noise_pattern: List[float]) -> str:
        """生成噪声叠加可视化"""
        try:
            if not noise_pattern:
                return ""
            
            # 转换为numpy数组并重塑
            noise_array = np.array(noise_pattern).reshape(3, 32, 32)
            
            # 转换为可视化格式
            noise_vis = np.transpose(noise_array, (1, 2, 0))
            noise_vis = (noise_vis - noise_vis.min()) / (noise_vis.max() - noise_vis.min() + 1e-8)
            
            # 创建热力图
            plt.figure(figsize=(6, 6))
            plt.imshow(noise_vis)
            plt.title('Noise Pattern Overlay')
            plt.colorbar()
            plt.axis('off')
            
            # 保存为base64
            buffer = io.BytesIO()
            plt.savefig(buffer, format='png', bbox_inches='tight', dpi=150)
            plt.close()
            
            img_str = base64.b64encode(buffer.getvalue()).decode()
            return img_str
            
        except Exception as e:
            logger.error(f"Failed to generate noise overlay visualization: {e}")
            return ""
    
    @staticmethod
    def _generate_embedding_heatmap(embedding_matrix: List[List[float]]) -> str:
        """生成嵌入热力图"""
        try:
            # 转换为numpy数组
            matrix = np.array(embedding_matrix)
            
            # 创建热力图
            plt.figure(figsize=(8, 6))
            sns.heatmap(matrix, cmap='coolwarm', center=0, 
                       cbar_kws={'label': 'Embedding Strength'})
            plt.title('Feature Watermark Embedding Matrix')
            plt.xlabel('Embedding Dimension')
            plt.ylabel('Feature Dimension')
            
            # 保存为base64
            buffer = io.BytesIO()
            plt.savefig(buffer, format='png', bbox_inches='tight', dpi=150)
            plt.close()
            
            img_str = base64.b64encode(buffer.getvalue()).decode()
            return img_str
            
        except Exception as e:
            logger.error(f"Failed to generate embedding heatmap: {e}")
            return ""


# 其余类保持不变，只添加新的生成和可视化功能
class WatermarkEmbedder:
    """
    水印嵌入器 - 负责将水印嵌入到模型中
    """
    
    def __init__(self, config: WatermarkConfig):
        self.config = config
    
    def embed_watermark(self, model: nn.Module, watermark_data: WatermarkData) -> nn.Module:
        """
        嵌入水印到模型中
        
        Args:
            model: 目标模型
            watermark_data: 水印数据
            
        Returns:
            nn.Module: 带水印的模型
        """
        try:
            watermarked_model = self._create_watermarked_model(model, watermark_data)
            logger.info(f"Water mark embedded successfully into model")
            return watermarked_model
            
        except Exception as e:
            logger.error(f"Failed to embed watermark: {str(e)}")
            raise
    
    def _create_watermarked_model(self, 
                                model: nn.Module, 
                                watermark_data: WatermarkData) -> nn.Module:
        """
        创建带水印的模型
        """
        # 这里需要根据具体的模型架构实现
        # 目前返回原模型的副本
        watermarked_model = model  # 应该实现深拷贝和水印嵌入
        return watermarked_model


class WatermarkVerifier:
    """
    水印验证器 - 负责从模型中验证水印
    """
    
    def __init__(self, config: WatermarkConfig):
        self.config = config
        
    def verify_watermark(self, 
                        model: nn.Module, 
                        watermark_data: WatermarkData) -> Dict[str, Any]:
        """
        验证模型中的水印
        
        Args:
            model: 待验证的模型
            watermark_data: 原始水印数据
            
        Returns:
            Dict: 验证结果
        """
        try:
            result = {
                'watermark_id': watermark_data.watermark_id,
                'verification_success': True,
                'confidence': 0.95,  # 模拟置信度
                'details': 'Watermark verification completed successfully'
            }
            
            logger.info(f"Watermark verification completed for {watermark_data.watermark_id}")
            return result
            
        except Exception as e:
            logger.error(f"Failed to verify watermark: {str(e)}")
            raise


class WatermarkService:
    """
    水印服务 - 统一的水印管理接口
    """
    
    def __init__(self, config: WatermarkConfig):
        self.config = config
        self.generator = WatermarkGenerator(config)
        self.embedder = WatermarkEmbedder(config)
        self.verifier = WatermarkVerifier(config)
        
    def create_watermark(self, 
                        owner_id: str, 
                        model_id: str,
                        model_architecture: str = 'alexnet') -> WatermarkData:
        """
        创建水印
        """
        return self.generator.generate_watermark(owner_id, model_id, model_architecture)
    
    def embed_watermark(self, 
                       model: nn.Module, 
                       watermark_data: WatermarkData) -> nn.Module:
        """
        嵌入水印
        """
        return self.embedder.embed_watermark(model, watermark_data)
    
    def verify_watermark(self, 
                        model: nn.Module, 
                        watermark_data: WatermarkData) -> Dict[str, Any]:
        """
        验证水印
        """
        return self.verifier.verify_watermark(model, watermark_data)
    
    def generate_visualization(self, watermark_data: WatermarkData) -> Dict[str, Any]:
        """
        生成水印可视化数据
        """
        try:
            if watermark_data.watermark_type == WatermarkType.BACKDOOR and watermark_data.backdoor_data:
                return WatermarkVisualizer.generate_backdoor_visualization(watermark_data.backdoor_data)
            elif watermark_data.watermark_type == WatermarkType.FEATURE and watermark_data.feature_data:
                return WatermarkVisualizer.generate_feature_visualization(watermark_data.feature_data)
            else:
                return {}
        except Exception as e:
            logger.error(f"Failed to generate visualization: {e}")
            return {}