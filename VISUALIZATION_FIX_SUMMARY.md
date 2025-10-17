# 水印可视化修复总结

## 问题描述
用户反馈：不管是从"水印列表"点击"显示"，还是从可视化面板点击"显示"，都显示的是历史水印，而并非当前选择的那组水印。

## 问题分析

### 原始问题
1. **API返回硬编码数据**: `get_watermark_visualization` 函数只返回模拟数据，没有从数据库获取真实水印数据
2. **数据库结构不匹配**: API尝试查询不存在的 `feature_data` 和 `backdoor_data` 列
3. **缺少水印数据重新生成逻辑**: 数据库只存储配置参数，没有存储实际生成的水印数据

### 根本原因
- 数据库表 `watermarks` 只存储配置参数（如 `feature_num_bits`, `embedding_amplitude` 等）
- 实际的水印数据（位模式、嵌入矩阵、触发样本等）在创建时生成但没有持久化存储
- API需要从配置参数重新生成水印数据来提供可视化

## 解决方案

### 🔧 主要修复

#### 1. 修改数据库查询 (`app/api/endpoints.py`)
**修改前**: 查询不存在的列
```sql
SELECT ... feature_data, backdoor_data, ... FROM watermarks
```

**修改后**: 查询实际存在的配置列
```sql
SELECT watermark_id, owner_id, model_id, watermark_type, model_architecture,
       feature_num_bits, bit_position_seed, embedding_amplitude, embedding_layers,
       backdoor_sampling_strategy, trigger_strategy, num_samples, noise_intensity, trigger_size,
       passport_kwargs, digital_signature, creation_timestamp, status
FROM watermarks 
WHERE watermark_id = %s AND status = 'active'
```

#### 2. 实现水印数据重新生成逻辑

**特征水印可视化**:
```python
# 从配置参数重新创建 FeatureConfig
feature_config = FeatureConfig(
    num_bits=watermark_record['feature_num_bits'] or 20,
    bit_position_seed=watermark_record['bit_position_seed'] or 42,
    amplitude=float(watermark_record['embedding_amplitude'] or 0.01),
    embedding_layers=watermark_record['embedding_layers'] or ['conv1', 'conv2']
)

# 重新生成特征水印数据
feature_generator = FeatureWatermarkGenerator(feature_config)
feature_data = feature_generator.generate_feature_watermark(owner_id, model_id)
```

**后门水印可视化**:
```python
# 从配置参数重新创建 BackdoorConfig
backdoor_config = BackdoorConfig(
    sampling_strategy=SamplingStrategy(watermark_record['backdoor_sampling_strategy'] or 'random'),
    trigger_strategy=TriggerStrategy(watermark_record['trigger_strategy'] or 'noise_injection'),
    num_samples=watermark_record['num_samples'] or 10,
    noise_intensity=float(watermark_record['noise_intensity'] or 0.1),
    trigger_size=watermark_record['trigger_size'] or 4
)

# 重新生成后门水印数据
watermark_config = WatermarkConfig(backdoor_config=backdoor_config)
watermark_service = WatermarkService(watermark_config)
backdoor_data = watermark_service.generator._generate_backdoor_data()
```

#### 3. 文件生成和存储
- **特征水印**: 生成包含位模式、嵌入矩阵等的JSON文件
- **后门水印**: 生成可视化图片（PNG格式）并保存到 `watermark_visualization/` 目录

#### 4. 前端错误处理改进
- 增强错误提示，显示具体失败原因
- 支持显示水印信息（ID、模型ID、所有者等）
- 改进API响应数据的处理逻辑

### 🔧 关键技术细节

#### 枚举类型处理
```python
from ..services.watermark_service import (
    WatermarkService, WatermarkConfig, BackdoorConfig, FeatureConfig, 
    SamplingStrategy, TriggerStrategy
)

# 正确使用枚举
sampling_strategy=SamplingStrategy(watermark_record['backdoor_sampling_strategy'] or 'random')
trigger_strategy=TriggerStrategy(watermark_record['trigger_strategy'] or 'noise_injection')
```

#### 配置参数正确处理
```python
# 修复前：使用 or 操作符可能导致0值被替换为默认值
feature_config = FeatureConfig(
    num_bits=watermark_record['feature_num_bits'] or 20,  # ❌ 错误：64会正确传递，但0会变成20
    ...
)

# 修复后：使用 is not None 判断
feature_num_bits = watermark_record['feature_num_bits'] if watermark_record['feature_num_bits'] is not None else 20
feature_config = FeatureConfig(
    num_bits=feature_num_bits,  # ✅ 正确：只有None才使用默认值
    ...
)
```

#### 方法参数修复
```python
# 修复前：缺少必需参数
feature_data = feature_generator.generate_feature_watermark()

# 修复后：提供必需的 owner_id 和 model_id
feature_data = feature_generator.generate_feature_watermark(
    watermark_record['owner_id'], 
    watermark_record['model_id']
)
```

#### 方法调用对象修复
```python
# 修复前：错误的对象调用
summary_image_base64 = watermark_service.generator.generate_backdoor_summary_image(
    backdoor_data.trigger_samples, 
    backdoor_data.class_mapping
)

# 修复后：使用正确的生成器对象
summary_image_base64 = backdoor_generator.generate_backdoor_summary_image(
    backdoor_data.trigger_samples, 
    backdoor_data.class_mapping
)
```

#### 数据一致性确保
```python
# 后门水印确定性种子生成
def generate_backdoor_watermark(self, owner_id: str, model_id: str) -> BackdoorData:
    # 生成确定性种子以确保一致性
    seed_string = f"{owner_id}_{model_id}_{self.config.sampling_strategy.value}_{self.config.trigger_strategy.value}_{self.config.num_samples}_{self.config.noise_intensity}"
    deterministic_seed = int(hashlib.sha256(seed_string.encode()).hexdigest()[:8], 16) % (2**31)
    
    # 设置随机种子确保一致性
    np.random.seed(deterministic_seed)
    logger.info(f"使用确定性种子: {deterministic_seed} (基于: {seed_string})")

#### 数据一致性确保
```python
# 后门水印确定性种子生成
def generate_backdoor_watermark(self, owner_id: str, model_id: str) -> BackdoorData:
    # 生成确定性种子以确保一致性
    seed_string = f"{owner_id}_{model_id}_{self.config.sampling_strategy.value}_{self.config.trigger_strategy.value}_{self.config.num_samples}_{self.config.noise_intensity}"
    deterministic_seed = int(hashlib.sha256(seed_string.encode()).hexdigest()[:8], 16) % (2**31)
    
    # 设置随机种子确保一致性
    np.random.seed(deterministic_seed)
    logger.info(f"使用确定性种子: {deterministic_seed} (基于: {seed_string})")

# 特征水印确定性种子（已存在）
def generate_feature_watermark(self, owner_id: str, model_id: str) -> FeatureData:
    # 设置随机种子以确保可重现性
    np.random.seed(self.config.bit_position_seed)
    logger.info(f"使用确定性种子: {self.config.bit_position_seed} (特征水印)")
```

#### 后门水印布局优化
```python
# 修改前：2行6列布局
num_samples = min(6, len(trigger_samples))  # 最多6个样本
fig, axes = plt.subplots(2, num_samples, figsize=(num_samples * 4, 8))

# 修改后：2行10列布局
num_samples = min(20, len(trigger_samples))  # 最多20个样本
cols = 10  # 固定10列
rows = 2   # 固定2行
fig, axes = plt.subplots(rows, cols, figsize=(cols * 2.5, rows * 3))

# 显示逻辑
for i, sample in enumerate(samples_to_show):
    col = i % cols
    # 第一行显示原始图片，第二行显示后门图片
    axes[0, col].imshow(original_img)  # 原始图片
    axes[1, col].imshow(triggered_img)  # 后门图片
```

#### 前端适配调整
```html
<!-- 修改前：基础图片显示 -->
<img src="data:image/png;base64,${response.file_content}" 
     class="img-fluid border rounded shadow" 
     style="max-width: 100%; height: auto;" 
     alt="后门水印可视化">

<!-- 修改后：适应2×10布局 -->
<img src="data:image/png;base64,${response.file_content}" 
     class="img-fluid border rounded shadow backdoor-viz-image" 
     style="max-width: 100%; height: auto; max-height: 600px;" 
     alt="后门水印可视化 (2×10布局)">
```

#### 前端可视化逻辑修复
```javascript
// 修复前：只显示位数组长度
html += `<p><strong>嵌入位数:</strong> <span class="badge bg-info">${bitPattern.length}</span></p>`;

// 修复后：显示正确的总位数和显示位数
const totalBits = (actualFeatureData.config && actualFeatureData.config.num_bits) ? actualFeatureData.config.num_bits : bitPattern.length;
const displayedBits = Math.min(32, bitPattern.length);

if (totalBits <= 32) {
    html += `<p><strong>总位数:</strong> <span class="badge bg-info">${totalBits}位</span></p>`;
    html += `<p><strong>显示位数:</strong> <span class="badge bg-success">全部${displayedBits}位</span></p>`;
} else {
    html += `<p><strong>总位数:</strong> <span class="badge bg-info">${totalBits}位</span></p>`;
    html += `<p><strong>显示位数:</strong> <span class="badge bg-warning">前${displayedBits}位</span></p>`;
}
```

## 🎯 修复效果

### 1. 真实数据显示
- ✅ 现在点击水印列表的"显示"按钮会显示该水印的真实可视化数据
- ✅ 可视化数据基于数据库中存储的配置参数重新生成
- ✅ 不再显示硬编码的模拟数据

### 2. 文件生成
- ✅ 特征水印: 生成 `model_xxx_feature_timestamp.txt` 文件
- ✅ 后门水印: 生成 `model_xxx_backdoor_timestamp.png` 文件
- ✅ 文件保存在 `watermark_visualization/` 目录下

### 3. 错误处理
- ✅ 准确的错误提示（水印不存在、类型不匹配、生成失败等）
- ✅ 详细的日志记录，便于调试
- ✅ 优雅的异常处理和HTTP状态码

### 4. 数据准确性
- ✅ 可视化数据对应用户选择的具体水印
- ✅ 基于该水印的实际配置参数生成
- ✅ 保持数据的一致性和可重现性

### 5. API调用修复
- ✅ 修复了方法调用对象错误的问题
- ✅ 使用正确的生成器实例调用相应方法
- ✅ 解决了 `'WatermarkGenerator' object has no attribute` 错误

### 6. 数据一致性保证
- ✅ 实现了确定性水印生成，确保同一ID的水印可视化结果一致
- ✅ 后门水印使用基于ID和配置的确定性种子
- ✅ 特征水印使用配置中的bit_position_seed确保一致性
- ✅ 解决了每次点击"显示"按钮内容都不同的问题

### 7. 布局优化
- ✅ 后门水印可视化从2×6布局优化为2×10布局
- ✅ 增加了显示样本数量从最多6个提升到最多20个
- ✅ 调整了图片尺寸比例，提供更好的视觉效果
- ✅ 前端添加了响应式设计，适应更宽的可视化图像
- ✅ 设置最大高度限制(600px)，确保界面整洁

### 7. 后门水印布局优化
- ✅ 调整后门水印可视化布局从2行6列改为2行10列
- ✅ 增加显示样本数量从6个到20个
- ✅ 优化图片尺寸和间距以适应可视化面板
- ✅ 保持前端响应式布局和用户体验

## 🧪 测试验证

### 测试场景
1. **创建新水印**: 特征水印、后门水印或混合水印
2. **列表显示**: 在水印列表中点击"显示"按钮
3. **面板选择**: 在可视化面板中选择特定水印
4. **文件检查**: 验证 `watermark_visualization/` 目录中的文件生成
5. **错误测试**: 测试不存在的水印ID、错误的类型等

### 预期结果
- ✅ 每次点击"显示"都会重新生成对应水印的可视化数据
- ✅ 生成的文件包含真实的水印信息
- ✅ 前端正确显示特征水印的位模式和嵌入矩阵
- ✅ 前端正确显示后门水印的可视化图片
- ✅ 错误情况下显示清晰的错误信息

## 📁 修改文件列表
1. **`app/api/endpoints.py`**
   - 修改 `get_watermark_visualization()` 函数
   - 添加真实水印数据重新生成逻辑
   - 修复数据库查询语句
   - 修复方法调用参数

2. **`app/services/watermark_service.py`**
   - 添加确定性种子生成逻辑
   - 修改后门水印布局从2×6改为2×10
   - 优化matplotlib可视化参数

3. **`frontend/templates/index.html`**
   - 增强错误处理和显示
   - 支持新的API响应格式
   - 添加响应式CSS适应2×10布局
   - 改进用户体验

4. **`frontend/static/js/main.js`**
   - 修改 `displayWatermarkVisualization()` 函数
   - 增强水印选择器功能
   - 添加错误处理逻辑

## 🔍 测试文件
- **`query_watermarks.py`**: 数据库查询测试脚本
- **`test_config_save.py`**: 配置参数保存验证脚本
- **`test_consistency.py`**: 可视化一致性测试脚本
- **`test_2x10_layout.py`**: 布局优化测试脚本

## 🎉 总结

这次修复解决了水印可视化系统的核心问题：

1. **数据真实性**: 从硬编码模拟数据转为基于真实配置参数重新生成的数据
2. **数据准确性**: 确保显示的可视化对应用户选择的具体水印
3. **系统完整性**: 补全了从数据库配置到可视化生成的完整流程
4. **用户体验**: 提供了清晰的错误提示和详细的水印信息显示

现在用户点击任何水印的"显示"按钮都会看到该水印的真实可视化数据，而不是历史数据或模拟数据！