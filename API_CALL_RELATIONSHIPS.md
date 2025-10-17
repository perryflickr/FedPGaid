# FedIPR系统API调用关系说明文档

## 📋 文档概述

本文档详细说明了FedIPR系统中各个API端点之间的调用关系、数据流向和系统交互模式，帮助开发者理解系统架构和集成方式。

## 🏗️ 系统调用架构图

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                           前端应用层 (Frontend)                                       │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐  │
│  │   控制台面板     │  │   水印管理界面   │  │   验证流程界面   │  │ 区块链管理面板   │  │
│  │ - 系统状态监控   │  │ - 水印创建表单   │  │ - 模型上传       │  │ - 任务注册       │  │
│  │ - 统计数据展示   │  │ - 水印列表       │  │ - 验证结果显示   │  │ - 证据查询       │  │
│  │ - 健康检查       │  │ - 水印详情       │  │ - 历史记录       │  │ - 交易状态       │  │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘  └─────────────────┘  │
└─────────────────┬───────────────────┬───────────────────┬───────────────────┬───────┘
                  │                   │                   │                   │
            ┌─────▼─────┐       ┌─────▼─────┐       ┌─────▼─────┐       ┌─────▼─────┐
            │  健康检查  │       │  水印API  │       │  验证API  │       │ 区块链API │
            │  API组    │       │   API组   │       │   API组   │       │   API组   │
            └─────┬─────┘       └─────┬─────┘       └─────┬─────┘       └─────┬─────┘
                  │                   │                   │                   │
         ┌────────┼───────────────────┼───────────────────┼───────────────────┼────────┐
         │        │                   │                   │                   │        │
         │   ┌────▼────┐         ┌────▼────┐         ┌────▼────┐         ┌────▼────┐   │
         │   │系统管理  │         │水印服务  │         │验证引擎  │         │区块链服务│   │
         │   │服务层    │         │服务层    │         │服务层    │         │服务层    │   │
         │   └─────────┘         └─────────┘         └─────────┘         └─────────┘   │
         │                                服务层 (Service Layer)                      │
         └─────────────────────────────────────────────────────────────────────────────┘
                                         │
         ┌─────────────────────────────────────────────────────────────────────────────┐
         │                          核心引擎 + 数据层                                    │
         │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
         │  │ 验证算法引擎 │  │ 水印算法库   │  │ 区块链存储   │  │ 关系数据库   │        │
         │  │ - 特征提取   │  │ - 水印生成   │  │ - 智能合约   │  │ - 元数据     │        │
         │  │ - 相似度计算 │  │ - 水印嵌入   │  │ - 交易记录   │  │ - 历史记录   │        │
         │  │ - 决策逻辑   │  │ - 水印验证   │  │ - 证据链     │  │ - 配置信息   │        │
         │  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘        │
         └─────────────────────────────────────────────────────────────────────────────┘
```

## 🔗 API端点分组及调用关系

### 1. 健康检查API组

#### 1.1 系统健康检查
```
GET /api/v1/health
├── 响应: HealthResponse
├── 依赖: 无
└── 调用者: 前端监控面板, 系统监控工具
```

#### 1.2 API信息查询
```
GET /api/v1
├── 响应: API端点列表
├── 依赖: 无
└── 调用者: 前端应用初始化, API文档生成
```

### 2. 水印管理API组

#### 2.1 水印创建流程
```
POST /api/v1/watermark/create
├── 请求: CreateWatermarkRequest
├── 响应: WatermarkResponse
├── 依赖: WatermarkService.create_watermark()
├── 内部调用链:
│   ├── WatermarkService.create_watermark()
│   │   ├── WatermarkGenerator.generate_passport()
│   │   ├── DigitalSignature.sign_watermark()
│   │   └── WatermarkData.to_dict()
│   └── 数据库存储水印元数据
└── 调用者: 前端水印创建表单
```

#### 2.2 水印嵌入流程
```
POST /api/v1/watermark/embed
├── 请求: 模型文件 + 水印数据
├── 响应: 嵌入结果状态
├── 依赖: WatermarkService.embed_watermark()
├── 内部调用链:
│   ├── 模型文件解析和加载
│   ├── WatermarkService.embed_watermark()
│   │   ├── WatermarkEmbedder.embed_into_model()
│   │   └── 模型参数修改
│   └── 返回嵌入后的模型
└── 调用者: 前端水印嵌入界面
```

#### 2.3 水印信息查询
```
GET /api/v1/watermark/{watermark_id}
├── 响应: 水印详细信息
├── 依赖: 数据库查询
└── 调用者: 前端水印详情页面, 验证流程
```

### 3. 验证管理API组

#### 3.1 基础验证流程
```
POST /api/v1/verification/verify
├── 请求: VerificationRequest
├── 响应: VerificationResponse
├── 依赖: ModelOwnershipVerifier.verify_ownership()
├── 内部调用链:
│   ├── ModelOwnershipVerifier.verify_ownership()
│   │   ├── WatermarkVerificationEngine.verify_model_ownership()
│   │   │   ├── 特征提取 _extract_watermark_features()
│   │   │   ├── 签名验证 _verify_digital_signature()
│   │   │   ├── 相似度计算 _calculate_similarity()
│   │   │   ├── 决策逻辑 _make_verification_decision()
│   │   │   └── 证据生成 _generate_evidence_chain()
│   │   └── 结果记录到历史
│   └── 可选: 记录到区块链 (如果配置了区块链服务)
└── 调用者: 前端验证表单
```

#### 3.2 增强验证流程 (区块链集成)
```
POST /api/v1/verification/enhanced
├── 请求: VerificationRequest
├── 响应: 增强验证结果
├── 依赖: ModelOwnershipVerifier + BlockchainService
├── 内部调用链:
│   ├── 执行基础验证 (同3.1)
│   ├── BlockchainService.get_enhanced_verification_confidence()
│   │   ├── 查询区块链证据 get_task_evidence()
│   │   ├── 计算置信度提升
│   │   └── 返回增强置信度
│   ├── 合并验证结果
│   └── 可选: 记录验证证明到区块链
└── 调用者: 前端增强验证界面
```

#### 3.3 验证历史查询
```
GET /api/v1/verification/history
├── 响应: VerificationHistoryResponse
├── 依赖: ModelOwnershipVerifier.get_verification_history()
├── 内部调用链:
│   ├── 从内存历史记录获取
│   └── 格式化为响应对象列表
└── 调用者: 前端历史记录页面
```

### 4. 区块链管理API组

#### 4.1 训练任务注册
```
POST /api/v1/blockchain/task/register
├── 请求: TaskRegistrationRequest
├── 响应: TaskRegistrationResponse
├── 依赖: BlockchainService.register_training_task()
├── 内部调用链:
│   ├── 创建TrainingTask对象
│   ├── BlockchainService.register_training_task()
│   │   ├── SmartContractManager.register_task()
│   │   ├── 智能合约调用
│   │   └── 交易哈希返回
│   └── 返回注册结果
└── 调用者: 前端任务注册表单
```

#### 4.2 参数传输记录
```
POST /api/v1/blockchain/parameter/record
├── 请求: ParameterRecordRequest
├── 响应: ParameterRecordResponse
├── 依赖: BlockchainService.record_parameter_transfer()
├── 内部调用链:
│   ├── 创建ParameterRecord对象
│   ├── BlockchainService.record_parameter_transfer()
│   │   ├── 参数哈希计算
│   │   ├── 智能合约记录
│   │   └── 交易确认
│   └── 返回记录结果
└── 调用者: 前端参数记录表单
```

#### 4.3 验证证明记录
```
POST /api/v1/blockchain/verification/proof
├── 请求: VerificationProofRequest
├── 响应: VerificationProofResponse
├── 依赖: BlockchainService.record_verification_proof()
├── 内部调用链:
│   ├── 创建VerificationProof对象
│   ├── BlockchainService.record_verification_proof()
│   │   ├── 证明数据序列化
│   │   ├── 智能合约存储
│   │   └── 事件日志记录
│   └── 返回交易哈希
└── 调用者: 验证流程自动调用, 手动证明记录
```

#### 4.4 区块链证据查询
```
GET /api/v1/blockchain/task/{task_id}/evidence
├── 响应: 任务相关的区块链证据列表
├── 依赖: BlockchainService.get_task_evidence()
├── 内部调用链:
│   ├── BlockchainService.get_task_evidence()
│   │   ├── 智能合约查询
│   │   ├── 事件日志过滤
│   │   └── 证据数据组装
│   └── 返回证据列表
└── 调用者: 前端证据查询界面, 增强验证流程
```

#### 4.5 交易状态查询
```
GET /api/v1/blockchain/transaction/{tx_hash}/status
├── 响应: 交易确认状态
├── 依赖: BlockchainService.verify_transaction()
├── 内部调用链:
│   ├── BlockchainService.verify_transaction()
│   │   ├── 区块链网络查询
│   │   ├── 交易收据验证
│   │   └── 确认状态返回
│   └── 格式化状态响应
└── 调用者: 前端交易状态监控
```

#### 4.6 区块链统计信息
```
GET /api/v1/blockchain/stats
├── 响应: 区块链操作统计
├── 依赖: BlockchainService统计方法
├── 内部调用链:
│   ├── 统计任务注册数量
│   ├── 统计参数记录数量
│   ├── 统计验证证明数量
│   └── 汇总统计信息
└── 调用者: 前端统计面板
```

## 🔄 系统调用流程图

### 完整验证流程的API调用序列

```mermaid
sequenceDiagram
    participant FE as 前端界面
    participant API as API网关
    participant WS as 水印服务
    participant TS as 联邦训练服务
    participant VE as 验证引擎
    participant BS as 区块链服务
    participant DB as 数据库
    participant BC as 区块链网络

    Note over FE,BC: 1. 水印生成阶段
    FE->>API: POST /api/v1/watermark/create
    Note right of FE: 水印管理模块
    API->>WS: create_watermark()
    WS->>WS: generate_passport()
    WS->>WS: generate_backdoor_trigger()
    WS->>WS: generate_feature_embedding()
    WS->>WS: sign_watermark()
    WS->>DB: 保存水印元数据
    WS-->>API: WatermarkResponse
    API-->>FE: 水印生成成功

    Note over FE,BC: 2. 联邦训练与水印嵌入阶段
    FE->>API: POST /api/v1/federated/train/start
    Note right of FE: 联邦训练模块
    API->>TS: start_federated_training()
    API->>BS: register_training_task()
    BS->>BC: 注册训练任务
    BC-->>BS: 任务注册哈希
    
    loop 训练轮次 (每个Epoch)
        TS->>TS: 本地模型训练
        TS->>WS: embed_watermark()
        WS->>TS: 返回带水印模型
        TS->>TS: 计算参数更新
        TS->>BS: record_parameter_transfer()
        BS->>BC: 记录参数到链上
        BC-->>BS: 参数记录哈希
        TS-->>API: 训练进度更新
        API-->>FE: 实时进度展示
    end
    
    TS-->>API: 训练完成
    API-->>FE: 联邦训练结束

    Note over FE,BC: 3. 分级模型验证阶段
    FE->>API: POST /api/v1/verification/verify
    Note right of FE: 模型验证模块 - 初级验证
    API->>VE: verify_ownership()
    VE->>VE: extract_watermark_features()
    VE->>VE: verify_digital_signature()
    VE->>VE: calculate_similarity_score()
    VE->>VE: make_basic_decision()
    VE-->>API: 基础验证结果
    API-->>FE: 初级验证完成

    alt 需要高级验证
        FE->>API: POST /api/v1/verification/enhanced
        Note right of FE: 高级验证 - 区块链佐证
        API->>BS: get_enhanced_confidence()
        BS->>BC: 查询训练历史证据
        BC-->>BS: 链上证据数据
        BS->>BS: 计算置信度提升
        BS-->>API: 增强置信度
        API->>VE: 合并验证结果
        VE-->>API: 最终验证结果
        API->>BS: record_verification_proof()
        BS->>BC: 记录验证证明
        BC-->>BS: 验证记录哈希
        API-->>FE: 高级验证完成
    end

    Note over FE,BC: 4. 区块链证据查询阶段
    FE->>API: GET /api/v1/blockchain/task/{id}/evidence
    Note right of FE: 区块链模块
    API->>BS: get_task_evidence()
    BS->>BC: 查询智能合约事件
    BC-->>BS: 证据链数据
    BS->>BS: 格式化证据
    BS-->>API: 完整证据链
    API-->>FE: 证据展示
```

## 📊 API依赖关系矩阵

| API端点 | 水印服务 | 验证引擎 | 区块链服务 | 数据库 | 外部系统 |
|---------|----------|----------|------------|--------|----------|
| `/watermark/create` | ✅ | ❌ | ❌ | ✅ | ❌ |
| `/watermark/embed` | ✅ | ❌ | ❌ | ❌ | ❌ |
| `/verification/verify` | ❌ | ✅ | ⚠️ | ✅ | ❌ |
| `/verification/enhanced` | ❌ | ✅ | ✅ | ✅ | ✅ |
| `/blockchain/task/register` | ❌ | ❌ | ✅ | ❌ | ✅ |
| `/blockchain/parameter/record` | ❌ | ❌ | ✅ | ❌ | ✅ |
| `/blockchain/verification/proof` | ❌ | ❌ | ✅ | ❌ | ✅ |
| `/blockchain/task/{id}/evidence` | ❌ | ❌ | ✅ | ❌ | ✅ |

**图例：**
- ✅ 强依赖：API功能必须依赖此服务
- ⚠️ 弱依赖：可选依赖，服务不可用时功能降级
- ❌ 无依赖：不需要此服务

## 💻 前端API调用实现

### 1. FedIPRAPI客户端类结构
```javascript
class FedIPRAPI {
    constructor(baseURL = 'http://localhost:8001')
    
    // 核心HTTP方法
    async request(endpoint, options)     // 通用请求方法
    async get(endpoint)                  // GET请求
    async post(endpoint, data)           // POST请求
    async uploadFile(endpoint, file)     // 文件上传
    
    // 系统管理API
    async getSystemStatus()              // → GET /api/v1/health
    async getSystemInfo()                // → GET /api/v1
    
    // 水印管理API
    async createWatermark(data)          // → POST /api/v1/watermark/create
    async getWatermarks()                // → GET /api/v1/watermark/list
    async getWatermark(id)               // → GET /api/v1/watermark/{id}
    async deleteWatermark(id)            // → DELETE /api/v1/watermark/{id}
    
    // 验证管理API
    async verifyModel(data)              // → POST /api/v1/verification/verify
    async verifyModelFile(id, file)      // → POST /api/v1/verification/verify (文件上传)
    async performEnhancedVerification()  // → POST /api/v1/verification/enhanced
    async getVerificationHistory()       // → GET /api/v1/verification/history
    
    // 区块链管理API
    async registerTrainingTask(data)     // → POST /api/v1/blockchain/task/register
    async recordParameterTransfer(data)  // → POST /api/v1/blockchain/parameter/record
    async recordVerificationProof(data)  // → POST /api/v1/blockchain/verification/proof
    async getTaskEvidence(taskId)        // → GET /api/v1/blockchain/task/{id}/evidence
    async getTransactionStatus(txHash)   // → GET /api/v1/blockchain/transaction/{hash}/status
    async getBlockchainStats()           // → GET /api/v1/blockchain/stats
}
```

### 2. 前端调用链路图
```
用户界面交互
    ↓
JavaScript事件处理器
    ↓
FedIPRAPI方法调用
    ↓
HTTP请求 (fetch API)
    ↓
FastAPI后端路由
    ↓
服务层业务逻辑
    ↓
核心引擎/数据层
```

### 3. 前端API调用示例

#### 3.1 水印创建流程
```javascript
// 前端调用
async function createWatermark() {
    const watermarkData = {
        owner_id: "user_001",
        model_id: "model_001", 
        model_architecture: "alexnet",
        config: {
            num_bits: 20,
            weight_type: "gamma",
            loss_type: "sign",
            loss_alpha: 0.2
        }
    };
    
    try {
        const result = await fedIPRAPI.createWatermark(watermarkData);
        console.log('水印创建成功:', result);
        return result;
    } catch (error) {
        console.error('水印创建失败:', error);
        throw error;
    }
}
```

#### 3.2 模型验证流程
```javascript
// 基础验证
async function verifyModel() {
    const verificationData = {
        model_path: "/path/to/model.pth",
        watermark_data: {
            watermark_id: "wm_001",
            passport_kwargs: {...},
            digital_signature: "..."
        },
        owner_credentials: {
            owner_id: "owner_001", 
            public_key: "..."
        }
    };
    
    const result = await fedIPRAPI.verifyModel(verificationData);
    return result;
}

// 增强验证 (区块链)
async function enhancedVerification() {
    const watermarkId = "wm_001";
    const modelFile = document.getElementById('model-file').files[0];
    
    const result = await fedIPRAPI.performEnhancedVerification(watermarkId, modelFile);
    return result;
}
```

#### 3.3 区块链操作流程
```javascript
// 任务注册
async function registerTask() {
    const taskData = {
        task_id: "task_001",
        participant_id: "participant_001",
        participant_role: "trainer",
        model_architecture: "alexnet",
        dataset_info: "CIFAR-10",
        training_config: {...}
    };
    
    const result = await fedIPRAPI.registerTrainingTask(taskData);
    return result;
}

// 查询区块链证据
async function getEvidence() {
    const taskId = "task_001";
    const evidence = await fedIPRAPI.getTaskEvidence(taskId);
    return evidence;
}
```

## 🔧 服务间通信模式

### 1. 同步调用模式
- **API → 服务层**: 直接函数调用
- **服务层 → 核心引擎**: 直接对象方法调用
- **API → 数据库**: 同步查询/写入

### 2. 异步调用模式
- **API → 区块链服务**: async/await异步调用
- **区块链服务 → 智能合约**: 异步交易提交
- **事件监听**: 区块链事件异步监听

### 3. 错误处理模式
- **向上传播**: 底层异常向API层传播
- **优雅降级**: 区块链不可用时使用基础验证
- **重试机制**: 网络故障时的自动重试

## 📝 API调用最佳实践

### 1. 调用顺序建议
```
1. 健康检查 → 确保系统可用
2. 水印创建 → 生成所有权标识
3. 任务注册 → 记录到区块链（可选）
4. 模型验证 → 执行所有权验证
5. 证据查询 → 获取验证历史
```

### 2. 错误处理策略
- **网络错误**: 实现重试机制
- **验证失败**: 提供详细的失败原因
- **区块链错误**: 回退到基础验证

### 3. 性能优化建议
- **缓存策略**: 缓存频繁查询的水印信息
- **批量操作**: 支持批量验证请求
- **异步处理**: 长时间运行的区块链操作使用异步

### 4. 安全注意事项
- **输入验证**: 所有API输入都需要验证
- **访问控制**: 实现API访问权限控制
- **日志记录**: 记录所有关键操作的审计日志

## 📋 完整API端点规范

### 系统管理API组
```http
GET    /api/v1/health                              # 健康检查
GET    /api/v1                                     # API信息
GET    /api/v1/stats                               # 系统统计
```

### 水印管理API组  
```http
POST   /api/v1/watermark/create                    # 创建水印
POST   /api/v1/watermark/embed                     # 嵌入水印 (文件上传)
GET    /api/v1/watermark/{watermark_id}            # 获取水印信息
GET    /api/v1/watermark/list                      # 获取水印列表
DELETE /api/v1/watermark/{watermark_id}            # 删除水印
```

### 验证管理API组
```http
POST   /api/v1/verification/verify                 # 基础验证
POST   /api/v1/verification/enhanced               # 增强验证 (区块链)
POST   /api/v1/verification/file                   # 文件验证 (文件上传)
GET    /api/v1/verification/history                # 验证历史
GET    /api/v1/verification/{verification_id}      # 验证详情
```

### 区块链管理API组
```http
POST   /api/v1/blockchain/task/register            # 注册训练任务
POST   /api/v1/blockchain/parameter/record         # 记录参数传输
POST   /api/v1/blockchain/verification/proof       # 记录验证证明
GET    /api/v1/blockchain/task/{task_id}/evidence  # 获取任务证据
GET    /api/v1/blockchain/transaction/{tx_hash}/status # 查询交易状态
GET    /api/v1/blockchain/stats                    # 区块链统计
```

### 数据管理API组
```http
GET    /api/v1/models                              # 模型列表
GET    /api/v1/owners                              # 所有者列表
POST   /api/v1/export                              # 导出数据
POST   /api/v1/cache/clear                         # 清除缓存
```

## 🔍 API响应格式规范

### 1. 成功响应格式
```json
{
    "status": "success",
    "data": {
        // 具体业务数据
    },
    "timestamp": "2024-01-01T00:00:00Z",
    "request_id": "req_1234567890"
}
```

### 2. 错误响应格式
```json
{
    "error": "错误类型",
    "detail": "详细错误信息", 
    "code": "ERROR_CODE",
    "timestamp": "2024-01-01T00:00:00Z",
    "request_id": "req_1234567890"
}
```

### 3. 验证响应示例
```json
{
    "status": "VALID",
    "confidence": 0.95,
    "details": {
        "similarity_score": 0.92,
        "signature_valid": true,
        "verification_method": "watermark_based"
    },
    "timestamp": "2024-01-01T00:00:00Z",
    "model_id": "model_001",
    "owner_id": "owner_001", 
    "evidence": {
        "extraction_timestamp": "2024-01-01T00:00:00Z",
        "model_hash": "abc123...",
        "watermark_version": "1.0"
    }
}
```

## ⚡ 错误处理和重试策略

### 1. HTTP状态码映射
```javascript
const ERROR_MAPPINGS = {
    400: "请求参数错误",
    401: "未授权访问", 
    403: "访问被禁止",
    404: "资源不存在",
    422: "数据验证失败",
    500: "服务器内部错误",
    502: "网关错误",
    503: "服务不可用",
    504: "网关超时"
};
```

### 2. 前端错误处理示例
```javascript
class APIErrorHandler {
    static handle(error) {
        if (error.name === 'AbortError') {
            return '请求超时，请重试';
        }
        
        if (error.message.includes('HTTP')) {
            const status = parseInt(error.message.match(/\d+/)[0]);
            return ERROR_MAPPINGS[status] || '未知错误';
        }
        
        return error.message || '网络连接错误';
    }
    
    static shouldRetry(error) {
        const retryableCodes = [500, 502, 503, 504];
        if (error.message.includes('HTTP')) {
            const status = parseInt(error.message.match(/\d+/)[0]);
            return retryableCodes.includes(status);
        }
        return error.name === 'AbortError';
    }
}
```

### 3. 重试机制实现
```javascript
async function apiCallWithRetry(apiCall, maxRetries = 3) {
    let lastError;
    
    for (let i = 0; i < maxRetries; i++) {
        try {
            return await apiCall();
        } catch (error) {
            lastError = error;
            
            if (!APIErrorHandler.shouldRetry(error) || i === maxRetries - 1) {
                throw error;
            }
            
            // 指数退避
            const delay = Math.min(1000 * Math.pow(2, i), 10000);
            await new Promise(resolve => setTimeout(resolve, delay));
        }
    }
    
    throw lastError;
}
```

## 🚀 系统扩展点

### 1. 新增验证算法
- 扩展 `verification_engine.py`
- 新增API端点 `/verification/custom`
- 更新前端验证选项

### 2. 新增区块链网络
- 扩展 `blockchain_service.py`
- 新增网络配置参数
- 更新智能合约部署

### 3. 新增数据存储
- 扩展数据访问层
- 新增数据模型
- 更新API响应格式

## 🎯 完整使用场景示例

### 场景1: 完整的水印创建和验证流程

```javascript
async function completeWatermarkWorkflow() {
    const fedIPRAPI = new FedIPRAPI('http://localhost:8001');
    
    try {
        // 1. 检查系统健康状态
        console.log('1. 检查系统状态...');
        const health = await fedIPRAPI.getSystemStatus();
        if (health.status !== 'healthy') {
            throw new Error('系统不可用');
        }
        
        // 2. 创建水印
        console.log('2. 创建水印...');
        const watermarkData = {
            owner_id: "alice_001",
            model_id: "resnet18_v1",
            model_architecture: "resnet18",
            config: {
                num_bits: 20,
                weight_type: "gamma",
                loss_type: "sign",
                loss_alpha: 0.2
            }
        };
        const watermark = await fedIPRAPI.createWatermark(watermarkData);
        console.log('水印创建成功:', watermark.watermark_id);
        
        // 3. 注册训练任务到区块链（可选）
        console.log('3. 注册区块链任务...');
        const taskData = {
            task_id: `task_${Date.now()}`,
            participant_id: "alice_001",
            participant_role: "trainer",
            model_architecture: "resnet18",
            dataset_info: "CIFAR-10",
            training_config: {
                epochs: 100,
                batch_size: 32,
                learning_rate: 0.001
            }
        };
        const taskResult = await fedIPRAPI.registerTrainingTask(taskData);
        console.log('任务注册成功:', taskResult.transaction_hash);
        
        // 4. 等待区块链确认
        console.log('4. 等待区块链确认...');
        let confirmed = false;
        let attempts = 0;
        while (!confirmed && attempts < 30) {
            const status = await fedIPRAPI.getTransactionStatus(taskResult.transaction_hash);
            if (status.confirmed) {
                confirmed = true;
                console.log('区块链确认成功');
            } else {
                await new Promise(resolve => setTimeout(resolve, 2000));
                attempts++;
            }
        }
        
        // 5. 执行增强验证
        console.log('5. 执行增强验证...');
        const verificationData = {
            model_path: "/models/resnet18_v1.pth",
            watermark_data: {
                watermark_id: watermark.watermark_id,
                task_id: taskData.task_id,
                passport_kwargs: watermark.passport_kwargs,
                digital_signature: watermark.digital_signature
            },
            owner_credentials: {
                owner_id: "alice_001",
                public_key: watermark.public_key
            }
        };
        
        const verificationResult = await fedIPRAPI.performEnhancedVerification(verificationData);
        console.log('验证结果:', verificationResult);
        
        // 6. 查询区块链证据
        console.log('6. 查询区块链证据...');
        const evidence = await fedIPRAPI.getTaskEvidence(taskData.task_id);
        console.log('区块链证据数量:', evidence.length);
        
        // 7. 获取验证历史
        console.log('7. 获取验证历史...');
        const history = await fedIPRAPI.getVerificationHistory();
        console.log('历史记录数量:', history.total_count);
        
        return {
            watermark: watermark,
            task: taskResult,
            verification: verificationResult,
            evidence: evidence,
            history: history
        };
        
    } catch (error) {
        console.error('工作流程失败:', APIErrorHandler.handle(error));
        throw error;
    }
}
```

### 场景2: 批量模型验证

```javascript
async function batchModelVerification(models) {
    const fedIPRAPI = new FedIPRAPI();
    const results = [];
    
    for (const model of models) {
        try {
            console.log(`验证模型: ${model.model_id}`);
            
            // 基础验证
            const basicResult = await fedIPRAPI.verifyModel({
                model_path: model.path,
                watermark_data: model.watermark_data,
                owner_credentials: model.owner_credentials
            });
            
            // 如果基础验证通过，执行增强验证
            let enhancedResult = null;
            if (basicResult.status === 'VALID') {
                enhancedResult = await fedIPRAPI.performEnhancedVerification(
                    model.watermark_data.watermark_id,
                    model.file
                );
            }
            
            results.push({
                model_id: model.model_id,
                basic_verification: basicResult,
                enhanced_verification: enhancedResult,
                status: 'success'
            });
            
        } catch (error) {
            results.push({
                model_id: model.model_id,
                error: APIErrorHandler.handle(error),
                status: 'failed'
            });
        }
    }
    
    return results;
}
```

### 场景3: 实时监控和告警

```javascript
class FedIPRMonitor {
    constructor(apiClient) {
        this.api = apiClient;
        this.monitoring = false;
        this.alertCallbacks = [];
    }
    
    // 注册告警回调
    onAlert(callback) {
        this.alertCallbacks.push(callback);
    }
    
    // 触发告警
    triggerAlert(type, message, data) {
        const alert = {
            type: type,
            message: message,
            data: data,
            timestamp: new Date().toISOString()
        };
        
        this.alertCallbacks.forEach(callback => {
            try {
                callback(alert);
            } catch (error) {
                console.error('告警回调失败:', error);
            }
        });
    }
    
    // 开始监控
    async startMonitoring(interval = 30000) {
        this.monitoring = true;
        
        while (this.monitoring) {
            try {
                // 检查系统健康状态
                const health = await this.api.getSystemStatus();
                if (health.status !== 'healthy') {
                    this.triggerAlert('system', '系统状态异常', health);
                }
                
                // 检查区块链状态
                const blockchainStats = await this.api.getBlockchainStats();
                if (blockchainStats.failed_transactions > 10) {
                    this.triggerAlert('blockchain', '区块链交易失败过多', blockchainStats);
                }
                
                // 检查验证失败率
                const systemStats = await this.api.getSystemInfo();
                if (systemStats.verification_failure_rate > 0.1) {
                    this.triggerAlert('verification', '验证失败率过高', systemStats);
                }
                
            } catch (error) {
                this.triggerAlert('monitor', '监控检查失败', {
                    error: APIErrorHandler.handle(error)
                });
            }
            
            await new Promise(resolve => setTimeout(resolve, interval));
        }
    }
    
    // 停止监控
    stopMonitoring() {
        this.monitoring = false;
    }
}

// 使用示例
const monitor = new FedIPRMonitor(new FedIPRAPI());
monitor.onAlert(alert => {
    console.log(`🚨 告警: ${alert.type} - ${alert.message}`);
    // 可以发送邮件、短信或其他通知
});
monitor.startMonitoring();
```

## 🧪 API测试示例

### 单元测试示例

```javascript
// 使用Jest测试框架
describe('FedIPR API Tests', () => {
    let api;
    
    beforeEach(() => {
    api = new FedIPRAPI('http://localhost:8001');
    });
    
    test('健康检查应该返回正常状态', async () => {
        const health = await api.getSystemStatus();
        expect(health.status).toBe('healthy');
        expect(health.timestamp).toBeDefined();
    });
    
    test('创建水印应该返回有效的水印ID', async () => {
        const watermarkData = {
            owner_id: "test_owner",
            model_id: "test_model",
            model_architecture: "alexnet"
        };
        
        const result = await api.createWatermark(watermarkData);
        expect(result.watermark_id).toBeDefined();
        expect(result.status).toBe('success');
    });
    
    test('验证不存在的水印应该返回错误', async () => {
        const verificationData = {
            model_path: "/nonexistent/model.pth",
            watermark_data: { watermark_id: "invalid_id" },
            owner_credentials: { owner_id: "test_owner" }
        };
        
        await expect(api.verifyModel(verificationData))
            .rejects.toThrow();
    });
});
```

### 集成测试示例

```javascript
describe('FedIPR Integration Tests', () => {
    test('完整工作流程测试', async () => {
        const api = new FedIPRAPI();
        
        // 1. 创建水印
        const watermark = await api.createWatermark({
            owner_id: "integration_test",
            model_id: "integration_model",
            model_architecture: "resnet18"
        });
        
        // 2. 注册任务
        const task = await api.registerTrainingTask({
            task_id: "integration_task",
            participant_id: "integration_test",
            participant_role: "trainer",
            model_architecture: "resnet18"
        });
        
        // 3. 执行验证
        const verification = await api.verifyModel({
            model_path: "/test/model.pth",
            watermark_data: watermark,
            owner_credentials: { owner_id: "integration_test" }
        });
        
        expect(verification.status).toBe('VALID');
        expect(verification.confidence).toBeGreaterThan(0.8);
    });
});
```

## 📊 监控和诊断

### 1. 健康检查端点
- `/api/v1/health` - 系统整体健康状态
- `/api/v1/stats` - 系统使用统计
- `/api/v1/blockchain/stats` - 区块链操作统计

### 2. 日志记录
- API请求/响应日志
- 服务调用链路日志
- 错误和异常详细日志

### 3. 性能指标
- API响应时间
- 服务调用成功率
- 区块链交易确认时间

### 4. 监控仪表板数据
```javascript
async function getDashboardData() {
    const api = new FedIPRAPI();
    
    const [health, stats, blockchainStats, history] = await Promise.all([
        api.getSystemStatus(),
        api.getSystemInfo(), 
        api.getBlockchainStats(),
        api.getVerificationHistory(1, 10)
    ]);
    
    return {
        system: {
            status: health.status,
            uptime: stats.uptime,
            version: stats.version
        },
        statistics: {
            total_watermarks: stats.total_watermarks,
            total_verifications: stats.total_verifications,
            success_rate: stats.success_rate
        },
        blockchain: {
            total_tasks: blockchainStats.total_tasks,
            total_transactions: blockchainStats.total_transactions,
            confirmed_transactions: blockchainStats.confirmed_transactions
        },
        recent_activity: history.verifications.slice(0, 5)
    };
}
```

---

**更新日期**: 2024-01-01  
**版本**: v1.0.0  
**维护者**: FedIPR开发团队
