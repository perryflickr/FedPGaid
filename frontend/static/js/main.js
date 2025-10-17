// FedIPR Frontend Main JavaScript

// 全局变量
let currentSection = 'dashboard';
let watermarks = [];
let verificationHistory = [];
let statusChart = null;
let refreshInterval = null;
let isOperationInProgress = false; // 添加操作进行中标记

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    console.log('main.js: DOMContentLoaded 事件触发');
    console.log('main.js: 当前路径:', window.location.pathname);
    
    // 检查用户信息，如果没有则设置默认用户
    let storedUser = localStorage.getItem('fedIPR_user');
    if (!storedUser) {
        // 设置默认用户
        const defaultUser = {
            username: 'summie0407',
            role: 'client',
            email: 'summie0407@example.com'
        };
        localStorage.setItem('fedIPR_user', JSON.stringify(defaultUser));
        storedUser = JSON.stringify(defaultUser);
    }
    
    if (storedUser) {
        try {
            const user = JSON.parse(storedUser);
            console.log('main.js: 当前用户:', user.username);
            updateUserUI(user);
        } catch (e) {
            console.warn('main.js: 解析用户信息失败:', e);
        }
    }
    
    // 初始化应用
    initializeApp();
});

// 应用初始化
async function initializeApp() {
    // 绑定事件监听器
    bindEventListeners();
    
    // 初始化用户界面
    initializeUserInterface();
    
    // 初始化图表
    initializeChart();
    
    // 检查系统状态（仅初始化时）
    await checkSystemStatus();
    
    // 加载初始数据
    await loadInitialData();
    
    // 绑定用户交互检测事件
    bindUserInteractionEvents();
    
    // 显示欢迎消息
    showToast('欢迎使用 FedIPR 系统', 'success');
}

// 初始化用户界面
function initializeUserInterface() {
    const currentUser = getCurrentUser();
    if (currentUser) {
        // 自动填入所有者ID字段
        const ownerIdField = document.getElementById('owner-id');
        if (ownerIdField) {
            ownerIdField.value = currentUser.username;
        }
        
        // 更新用户名显示
        updateUserUI(currentUser);
    }
}

// 初始化水印管理页面
function initializeWatermarkSection() {
    const currentUser = getCurrentUser();
    if (currentUser) {
        // 自动填入所有者ID字段
        const ownerIdField = document.getElementById('owner-id');
        if (ownerIdField) {
            ownerIdField.value = currentUser.username;
        }
    }
}

// 绑定事件监听器
function bindEventListeners() {
    // 导航菜单点击事件
    document.querySelectorAll('.nav-link[data-section]').forEach(link => {
        link.addEventListener('click', function(e) {
            e.preventDefault();
            const section = this.getAttribute('data-section');
            showSection(section);
        });
    });

    // 表单提交事件 - 使用安全绑定
    const createWatermarkForm = document.getElementById('create-watermark-form');
    if (createWatermarkForm) {
        console.log('[DEBUG] 绑定 create-watermark-form submit 事件');
        createWatermarkForm.addEventListener('submit', handleCreateWatermark);
    } else {
        console.warn('[DEBUG] 未找到 create-watermark-form 元素');
    }
    
    const verifyModelForm = document.getElementById('verify-model-form');
    if (verifyModelForm) {
        verifyModelForm.addEventListener('submit', handleVerifyModel);
    }
    
    const apiSettingsForm = document.getElementById('api-settings-form');
    if (apiSettingsForm) {
        apiSettingsForm.addEventListener('submit', handleSaveSettings);
    }

    // 文件上传事件
    const modelFileInput = document.getElementById('model-file');
    if (modelFileInput) {
        modelFileInput.addEventListener('change', handleFileSelect);
    }
    
    // 联邦训练表单事件绑定
    const federatedTrainForm = document.getElementById('federated-train-form');
    if (federatedTrainForm) {
        federatedTrainForm.addEventListener('submit', handleFederatedTrain);
    }
}

// 联邦训练表单提交处理（启动训练并轮询进度）
let federatedProgressTimer = null;
async function handleFederatedTrain(e) {
    e.preventDefault();
    const modelId = document.getElementById('fed-model-id').value;
    const watermarkGroup = document.getElementById('fed-architecture').value; // 实际是水印组选择
    const weightType = document.getElementById('fed-model-config').value; // gamma | kernel
    const backdoorAlphaInput = document.getElementById('fed-backdoor-loss-alpha');
    const featureAlphaInput = document.getElementById('fed-feature-loss-alpha');
    const backdoorLossAlpha = backdoorAlphaInput ? parseFloat(backdoorAlphaInput.value) : 0.2;
    const featureLossAlpha = featureAlphaInput ? parseFloat(featureAlphaInput.value) : 0.2;

    if (!modelId || !watermarkGroup || !weightType) {
        showToast('请填写模型ID、选择水印组与权重类型', 'warning');
        return;
    }
    
    // 解析水印组选择
    const watermarkInfo = parseWatermarkGroup(watermarkGroup);
    if (!watermarkInfo) {
        showToast('无效的水印组选择', 'error');
        return;
    }
    
    // 获取模型架构
    const modelArchitecture = await getModelArchitectureFromWatermark(watermarkInfo.modelId, watermarkInfo.watermarkType);
    if (!modelArchitecture) {
        showToast('无法确定模型架构，请确保选择的水印组有效', 'error');
        return;
    }

    // 组装训练参数（后端使用默认的CIFAR-10模型初始参数）
    const trainData = {
        task_id: `task_${Date.now()}`,
        model_id: watermarkInfo.modelId,
        model_architecture: modelArchitecture,
        watermark_type: watermarkInfo.watermarkType,
        init_params: { preset: modelArchitecture === 'resnet' ? 'resnet18_cifar10' : 'alexnet_cifar10' },
        weight_type: weightType, // gamma|kernel
        loss_weights: { backdoor: backdoorLossAlpha, feature: featureLossAlpha },
        watermark_ref: { source: 'server' }, // 后端从已创建的水印中读取
        epochs: 10
    };

    try {
        showLoading(true);
        const result = await fedIPRAPI.startFederatedTraining(trainData);
        const taskId = result.task_id || trainData.task_id;
        showToast('训练已启动，任务ID: ' + taskId, 'success');

        // 展示进度面板
        document.getElementById('federated-progress-empty')?.classList.add('d-none');
        const panel = document.getElementById('federated-progress-panel');
        if (panel) panel.style.display = 'block';
        document.getElementById('current-train-task-id').textContent = taskId;
        clearTrainLogs();

        // 开始轮询进度
        if (federatedProgressTimer) clearInterval(federatedProgressTimer);
        federatedProgressTimer = setInterval(async () => {
            try {
                const progress = await fedIPRAPI.getFederatedProgress(taskId);
                renderFederatedProgress(progress);
                if (progress && (progress.status === 'completed' || progress.status === 'failed')) {
                    clearInterval(federatedProgressTimer);
                    federatedProgressTimer = null;
                }
            } catch (err) {
                console.warn('获取训练进度失败:', err);
            }
        }, 1500);
    } catch (error) {
        showToast('启动训练失败: ' + APIErrorHandler.handle(error), 'error');
    } finally {
        showLoading(false);
    }
}

function clearTrainLogs() {
    const logs = document.getElementById('train-logs');
    if (logs) logs.textContent = '';
}

function appendTrainLog(line) {
    const logs = document.getElementById('train-logs');
    if (!logs) return;
    logs.textContent += (line + '\n');
    logs.scrollTop = logs.scrollHeight;
}

function renderFederatedProgress(progress) {
    if (!progress) return;
    const { current_epoch, total_epochs, percent, loss } = progress;
    const epochEl = document.getElementById('current-epoch');
    const totalEl = document.getElementById('total-epochs');
    const percentEl = document.getElementById('train-progress-percent');
    const barEl = document.getElementById('train-progress-bar');
    const lossOriginal = document.getElementById('loss-original');
    const lossBackdoor = document.getElementById('loss-backdoor');
    const lossFeature = document.getElementById('loss-feature');
    const trainAcc = document.getElementById('train-acc');
    const valAcc = document.getElementById('val-acc');

    if (epochEl && typeof current_epoch !== 'undefined') epochEl.textContent = current_epoch;
    if (totalEl && typeof total_epochs !== 'undefined') totalEl.textContent = total_epochs;
    if (percentEl && typeof percent !== 'undefined') percentEl.textContent = `${Math.round(percent)}%`;
    if (barEl && typeof percent !== 'undefined') barEl.style.width = `${percent}%`;
    if (lossOriginal && loss && typeof loss.original !== 'undefined') lossOriginal.textContent = loss.original.toFixed(4);
    if (lossBackdoor && loss && typeof loss.backdoor !== 'undefined') lossBackdoor.textContent = loss.backdoor.toFixed(4);
    if (lossFeature && loss && typeof loss.feature !== 'undefined') lossFeature.textContent = loss.feature.toFixed(4);
    if (trainAcc && typeof progress.train_acc !== 'undefined') trainAcc.textContent = `${(progress.train_acc*100).toFixed(2)}%`;
    if (valAcc && typeof progress.val_acc !== 'undefined') valAcc.textContent = `${(progress.val_acc*100).toFixed(2)}%`;

    if (progress.logs && Array.isArray(progress.logs)) {
        progress.logs.forEach(l => appendTrainLog(l));
    }
}

// 解析水印组选择
function parseWatermarkGroup(watermarkGroup) {
    if (!watermarkGroup) return null;
    
    // 格式: modelId_watermarkType 例如: model_003_feature 或 model_003_mixed
    const parts = watermarkGroup.split('_');
    if (parts.length < 3) return null;
    
    // 重新组合模型ID（可能包含下划线）
    const watermarkType = parts.pop(); // 最后一部分是水印类型
    const modelId = parts.join('_'); // 剩余部分组成模型ID
    
    // 将类型标签转换为API需要的格式
    let apiWatermarkType;
    switch (watermarkType) {
        case 'feature':
        case '特征水印':
            apiWatermarkType = 'feature';
            break;
        case 'backdoor':
        case '后门水印':
            apiWatermarkType = 'backdoor';
            break;
        case 'both':
        case 'mixed':
        case '混合水印':
            apiWatermarkType = 'both';
            break;
        default:
            return null;
    }
    
    return {
        modelId: modelId,
        watermarkType: apiWatermarkType
    };
}

// 根据模型ID和水印类型获取模型架构
async function getModelArchitectureFromWatermark(modelId, watermarkType) {
    try {
        // 获取当前用户的水印列表
        const currentUser = getCurrentUser();
        const owner_id = currentUser ? currentUser.username : null;
        const result = await fedIPRAPI.getWatermarks(owner_id);
        const allWatermarks = result.watermarks || [];
        
        // 找到匹配的水印
        const matchingWatermark = allWatermarks.find(watermark => 
            watermark.model_id === modelId && 
            (watermark.watermark_type === watermarkType || watermarkType === 'both')
        );
        
        if (matchingWatermark && matchingWatermark.model_architecture) {
            return matchingWatermark.model_architecture;
        }
        
        return null;
    } catch (error) {
        console.error('获取模型架构失败:', error);
        return null;
    }
}

// 加载联邦训练任务列表
async function loadFederatedTasks() {
    try {
        // 从联邦训练API获取任务列表
        const result = await fedIPRAPI.getFederatedTasks();
        const tasks = result.tasks || [];
        renderFederatedTaskList(tasks);
    } catch (error) {
        renderFederatedTaskList([]);
        showToast('加载联邦训练任务失败: ' + APIErrorHandler.handle(error), 'error');
    }
}

// 加载所有水印组（用于联邦训练页面）
async function loadAllWatermarkGroups() {
    const watermarkSelect = document.getElementById('fed-architecture');
    
    if (!watermarkSelect) {
        return;
    }
    
    try {
        // 设置加载状态
        watermarkSelect.innerHTML = '<option value="">加载水印组中...</option>';
        
        // 获取当前用户的所有水印列表
        const currentUser = getCurrentUser();
        const owner_id = currentUser ? currentUser.username : null;
        const result = await fedIPRAPI.getWatermarks(owner_id);
        const allWatermarks = result.watermarks || [];
        
        if (allWatermarks.length === 0) {
            watermarkSelect.innerHTML = '<option value="">暂无可用水印</option>';
            return;
        }
        
        // 按模型ID分组水印
        const watermarkGroups = new Map();
        
        allWatermarks.forEach(watermark => {
            const modelId = watermark.model_id;
            const watermarkType = getWatermarkTypeLabel(watermark.watermark_type);
            
            if (!watermarkGroups.has(modelId)) {
                watermarkGroups.set(modelId, new Set());
            }
            
            watermarkGroups.get(modelId).add(watermarkType);
        });
        
        // 构建下拉框选项
        let options = '<option value="">选择水印组</option>';
        
        // 遍历每个模型的水印组合
        for (const [modelId, typesSet] of watermarkGroups) {
            const types = Array.from(typesSet);
            
            if (types.length === 1) {
                // 单一类型水印
                const typeLabel = types[0];
                const value = `${modelId}_${watermark_type_map[typeLabel] || typeLabel.toLowerCase()}`;
                options += `<option value="${value}">${modelId}_${typeLabel}</option>`;
            } else {
                // 多类型水印 - 分别列出每种类型
                types.forEach(typeLabel => {
                    const value = `${modelId}_${watermark_type_map[typeLabel] || typeLabel.toLowerCase()}`;
                    options += `<option value="${value}">${modelId}_${typeLabel}</option>`;
                });
                
                // 如果有多种类型，也提供混合选项
                if (types.length > 1) {
                    const value = `${modelId}_mixed`;
                    options += `<option value="${value}">${modelId}_混合水印</option>`;
                }
            }
        }
        
        // 添加无水印选项（针对没有水印的模型）
        const modelsWithWatermarks = new Set(watermarkGroups.keys());
        // 这里可以扩展逻辑来检测所有已知模型，暂时使用现有的水印模型
        
        watermarkSelect.innerHTML = options;
        
        console.log(`已加载 ${watermarkGroups.size} 个模型的水印组`);
        
    } catch (error) {
        console.error('加载水印组失败:', error);
        watermarkSelect.innerHTML = '<option value="">加载失败，请重试</option>';
        showToast('加载水印组失败: ' + APIErrorHandler.handle(error), 'error');
    }
}

// 水印类型映射
const watermark_type_map = {
    '特征水印': 'feature',
    '后门水印': 'backdoor', 
    '混合水印': 'both'
};

// 获取水印类型标签
function getWatermarkTypeLabel(watermarkType) {
    switch (watermarkType) {
        case 'feature':
            return '特征水印';
        case 'backdoor':
            return '后门水印';
        case 'both':
            return '混合水印';
        default:
            return '未知水印';
    }
}

// 渲染联邦训练任务列表
function renderFederatedTaskList(tasks) {
    const container = document.getElementById('federated-task-list');
    if (!tasks || tasks.length === 0) {
        container.innerHTML = `<div class="text-center text-muted"><i class="fas fa-inbox fa-2x"></i><p class="mt-2">暂无训练任务</p></div>`;
        return;
    }
    container.innerHTML = tasks.map(task => `
        <div class="federated-task-item mb-2 p-2 border rounded">
            <div class="d-flex justify-content-between align-items-center">
                <div>
                    <strong>模型ID:</strong> ${task.model_id || ''} <span class="badge bg-secondary ms-2">${task.model_architecture || ''}</span><br>
                    <small>参与者: ${(task.participants || []).join(', ')}</small>
                </div>
                <div>
                    <span class="badge bg-info">状态: ${task.status || '未知'}</span>
                </div>
            </div>
            <div class="mt-1"><small class="text-muted">任务ID: ${task.task_id || ''}</small></div>
        </div>
    `).join('');
}

// 加载联邦训练进度与结果（预留，后续可扩展）
async function loadFederatedProgress() {
    // TODO: 调用后端API获取训练进度和结果，渲染到#federated-progress
}

// 显示指定部分
function showSection(sectionName) {
    // 隐藏所有部分
    document.querySelectorAll('.content-section').forEach(section => {
        section.classList.remove('active');
    });
    
    // 更新导航状态
    document.querySelectorAll('.nav-link').forEach(link => {
        link.classList.remove('active');
    });
    
    // 显示指定部分
    const targetSection = document.getElementById(`${sectionName}-section`);
    if (targetSection) {
        targetSection.classList.add('active');
        targetSection.classList.add('fade-in');
    }
    
    // 更新导航高亮
    const targetLink = document.querySelector(`[data-section="${sectionName}"]`);
    if (targetLink) {
        targetLink.classList.add('active');
    }
    
    currentSection = sectionName;
    
    // 根据部分加载数据
    loadSectionData(sectionName);
}

// 加载部分数据
async function loadSectionData(sectionName) {
    switch (sectionName) {
        case 'watermark':
            // 初始化水印管理页面的用户信息
            initializeWatermarkSection();
            await loadWatermarks();
            break;
        case 'verify':
            await loadWatermarkOptions();
            break;
        case 'history':
            await loadVerificationHistory();
            break;
        case 'dashboard':
            await loadDashboardData();
            break;
        case 'federated':
            await loadFederatedTasks();
            await loadFederatedProgress();
            await loadAllWatermarkGroups();
            break;
    }
}

// 检查系统状态
// 参数 showModal: 是否显示阻断性全屏模态（默认 true）。
async function checkSystemStatus(showModal = true) {
    try {
        if (showModal) showLoading(true);

        // 检查API健康状态
        const healthResult = await fedIPRAPI.healthCheck();
        updateStatus('api-status', healthResult.status === 'healthy', healthResult.status);

        // 检查系统状态
        const systemStatus = await fedIPRAPI.getSystemStatus();
        updateStatus('db-status', systemStatus.database === 'connected', systemStatus.database);

        // 更新统计信息
        const stats = await fedIPRAPI.getStatistics();
        document.getElementById('watermark-count').textContent = stats.watermark_count || 0;
        document.getElementById('verification-count').textContent = stats.verification_count || 0;

        updateChart(stats);

    } catch (error) {
        console.error('Status check failed:', error);
        updateStatus('api-status', false, '连接失败');
        updateStatus('db-status', false, '未知');
        showToast('系统状态检查失败: ' + APIErrorHandler.handle(error), 'error');
    } finally {
        if (showModal) showLoading(false);
    }
}

// 更新状态显示
function updateStatus(elementId, isHealthy, status) {
    const element = document.getElementById(elementId);
    if (element) {
        element.textContent = status;
        element.className = `badge ${isHealthy ? 'bg-success' : 'bg-danger'}`;
    }
}

// 更新水印数量统计
function updateWatermarkCount(count) {
    const element = document.getElementById('watermark-count');
    if (element) {
        element.textContent = count || 0;
        // 根据数量设置不同的颜色
        if (count > 0) {
            element.className = 'badge bg-info';
        } else {
            element.className = 'badge bg-secondary';
        }
    }
}

// 初始化图表
function initializeChart() {
    const ctx = document.getElementById('statsChart').getContext('2d');
    statusChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: ['成功验证', '失败验证', '待处理'],
            datasets: [{
                data: [0, 0, 0],
                backgroundColor: [
                    '#198754',
                    '#dc3545', 
                    '#ffc107'
                ],
                borderWidth: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: {
                        padding: 10,
                        fontSize: 11
                    }
                }
            }
        }
    });
}

// 更新图表
function updateChart(stats) {
    if (statusChart && stats) {
        const successful = stats.successful_verifications || 0;
        const failed = stats.failed_verifications || 0;
        const pending = stats.pending_verifications || 0;
        
        statusChart.data.datasets[0].data = [successful, failed, pending];
        statusChart.update();
    }
}

// 加载初始数据
async function loadInitialData() {
    await loadDashboardData();
    // 加载水印数据以更新统计
    await loadWatermarks();
}

// 加载控制台数据
async function loadDashboardData() {
    try {
        // 加载通知
        updateNotifications();
    } catch (error) {
        console.error('Failed to load dashboard data:', error);
    }
}

// 更新通知
function updateNotifications() {
    const notifications = document.getElementById('notifications');
    const now = new Date().toLocaleString('zh-CN');
    
    notifications.innerHTML = `
        <div class="alert alert-info">
            <i class="fas fa-info-circle"></i>
            系统运行正常，所有服务已就绪。最后更新: ${now}
        </div>
    `;
}

// 切换水印类型配置显示
function toggleWatermarkType() {
    const watermarkType = document.getElementById('watermark-type').value;
    const backdoorConfig = document.getElementById('backdoor-config');
    const featureConfig = document.getElementById('feature-config');
    
    if (watermarkType === 'backdoor') {
        backdoorConfig.style.display = 'block';
        featureConfig.style.display = 'none';
    } else if (watermarkType === 'feature') {
        backdoorConfig.style.display = 'none';
        featureConfig.style.display = 'block';
    } else {
        backdoorConfig.style.display = 'none';
        featureConfig.style.display = 'none';
    }
}

// 创建水印处理
// 全局变量：跟踪水印创建任务
let watermarkCreationTasks = new Map();

async function handleCreateWatermark(e) {
    e.preventDefault();
    console.log('[DEBUG] handleCreateWatermark 被触发');

    // 获取当前登录用户作为 owner_id
    const currentUser = getCurrentUser();
    if (!currentUser) {
        showToast('请先登录', 'warning');
        return;
    }
    
    const owner_id = currentUser.username;
    const model_id = document.getElementById('model-id').value;
    const model_architecture = document.getElementById('model-architecture').value;

    if (!model_id) {
        showToast('请填写模型ID', 'warning');
        return;
    }

    // 检查是否已有相同模型ID的创建任务
    const taskKey = `${owner_id}_${model_id}`;
    if (watermarkCreationTasks.has(taskKey)) {
        showToast('该模型ID的水印正在创建中，请稍候...', 'warning');
        return;
    }

    // 特征水印参数 - 正确处理0值
    const feature_config = {
        num_bits: parseInt(document.getElementById('feature-num-bits').value) || 20,
        bit_position_seed: parseInt(document.getElementById('bit-position-seed').value) || 42,
        amplitude: parseFloat(document.getElementById('embedding-amplitude').value || '0'), // 允许0值
        embedding_layers: (document.getElementById('embedding-layers').value || 'conv1,conv2').split(',').map(s => s.trim()).filter(Boolean)
    };

    // 后门水印参数 - 正确处理0值
    const backdoor_config = {
        sampling_strategy: document.getElementById('sampling-strategy').value || 'random',
        trigger_strategy: document.getElementById('trigger-strategy').value || 'noise_injection',
        num_samples: parseInt(document.getElementById('num-samples').value || '0'), // 允许0值
        noise_intensity: parseFloat(document.getElementById('noise-intensity').value) || 0.1,
        trigger_size: parseInt(document.getElementById('trigger-size').value) || 4
    };
    // 移除强制限制，允许0值
    // backdoor_config.num_samples = Math.max(5, Math.min(20, backdoor_config.num_samples));

    // 创建综合水印（包含特征和后门水印）
    const watermarkRequestData = {
        owner_id,
        model_id,
        model_architecture,
        config: { 
            watermark_type: 'both',
            feature_config,
            backdoor_config 
        }
    };
    
    console.log('[DEBUG] 调用创建水印API:', watermarkRequestData);
    console.log('[DEBUG] 特征水印配置:', JSON.stringify(feature_config, null, 2));
    console.log('[DEBUG] 后门水印配置:', JSON.stringify(backdoor_config, null, 2));
    
    // 启动异步创建任务
    startWatermarkCreationTask(taskKey, watermarkRequestData);
}

// 启动水印创建异步任务
async function startWatermarkCreationTask(taskKey, requestData) {
    // 记录任务开始
    watermarkCreationTasks.set(taskKey, {
        status: 'starting',
        progress: 0,
        startTime: Date.now(),
        modelId: requestData.model_id
    });

    // 显示非阻塞进度提示
    showWatermarkCreationProgress(taskKey);
    showToast(`开始创建水印 "${requestData.model_id}"，可继续操作其他功能`, 'info');

    // 模拟渐进式进度更新
    const progressInterval = setInterval(() => {
        const task = watermarkCreationTasks.get(taskKey);
        if (!task || task.status !== 'creating') {
            clearInterval(progressInterval);
            return;
        }
        
        // 渐进式增加进度
        if (task.progress < 90) {
            task.progress += Math.random() * 10;
            task.progress = Math.min(task.progress, 90);
            watermarkCreationTasks.set(taskKey, task);
            updateWatermarkProgress(taskKey);
        }
    }, 2000);

    try {
        // 更新任务状态为创建中
        watermarkCreationTasks.set(taskKey, {
            ...watermarkCreationTasks.get(taskKey),
            status: 'creating',
            progress: 15
        });
        updateWatermarkProgress(taskKey);

        // 调用后端API（异步）
        const result = await fedIPRAPI.createWatermark(requestData);

        // 清理进度模拟
        clearInterval(progressInterval);

        // 成功完成
        watermarkCreationTasks.set(taskKey, {
            ...watermarkCreationTasks.get(taskKey),
            status: 'completed',
            progress: 100,
            result: result
        });
        updateWatermarkProgress(taskKey);

        showToast(`水印 "${requestData.model_id}" 创建成功！`, 'success');
        console.log('创建结果:', result);

        // 延迟刷新水印列表
        setTimeout(async () => {
            await loadWatermarks();
            // 3秒后自动清理任务记录
            setTimeout(() => {
                watermarkCreationTasks.delete(taskKey);
                hideWatermarkCreationProgress(taskKey);
            }, 3000);
        }, 500);

    } catch (error) {
        // 清理进度模拟
        clearInterval(progressInterval);
        
        // 失败处理
        watermarkCreationTasks.set(taskKey, {
            ...watermarkCreationTasks.get(taskKey),
            status: 'failed',
            progress: 0,
            error: error.message || 'Unknown error'
        });
        updateWatermarkProgress(taskKey);

        const message = APIErrorHandler.handle(error, 'creating watermark');
        showToast(`水印 "${requestData.model_id}" 创建失败: ${message}`, 'error');
        console.error('[DEBUG] 创建水印异常:', error);

        // 5秒后清理失败任务
        setTimeout(() => {
            watermarkCreationTasks.delete(taskKey);
            hideWatermarkCreationProgress(taskKey);
        }, 5000);
    }
}

// 显示水印创建进度
function showWatermarkCreationProgress(taskKey) {
    const task = watermarkCreationTasks.get(taskKey);
    if (!task) return;

    // 检查是否已有进度条
    let progressContainer = document.getElementById(`watermark-progress-${taskKey}`);
    if (!progressContainer) {
        // 创建进度显示容器
        const tasksContainer = document.getElementById('watermark-tasks-container');
        if (!tasksContainer) return;

        const progressHtml = `
            <div id="watermark-progress-${taskKey}" class="alert alert-info mb-3" style="border-left: 4px solid #0d6efd; transition: opacity 0.3s;">
                <div class="d-flex justify-content-between align-items-center">
                    <div>
                        <i class="fas fa-spinner fa-spin me-2"></i>
                        <strong>创建水印:</strong> ${task.modelId}
                        <span id="progress-status-${taskKey}" class="ms-2 badge bg-primary">准备中</span>
                    </div>
                    <button class="btn btn-sm btn-outline-secondary" onclick="cancelWatermarkCreation('${taskKey}')" title="取消任务">
                        <i class="fas fa-times"></i>
                    </button>
                </div>
                <div class="mt-2">
                    <div class="progress" style="height: 8px;">
                        <div id="progress-bar-${taskKey}" class="progress-bar progress-bar-striped progress-bar-animated bg-info" 
                             role="progressbar" style="width: 0%"></div>
                    </div>
                    <small id="progress-text-${taskKey}" class="text-muted mt-1 d-block">正在初始化...</small>
                </div>
            </div>
        `;

        // 插入到任务容器
        tasksContainer.insertAdjacentHTML('beforeend', progressHtml);
    }

    updateWatermarkProgress(taskKey);
}

// 更新水印创建进度
function updateWatermarkProgress(taskKey) {
    const task = watermarkCreationTasks.get(taskKey);
    if (!task) return;

    const statusElement = document.getElementById(`progress-status-${taskKey}`);
    const progressBar = document.getElementById(`progress-bar-${taskKey}`);
    const progressText = document.getElementById(`progress-text-${taskKey}`);

    if (!statusElement || !progressBar || !progressText) return;

    // 计算耗时
    const elapsed = task.startTime ? Math.round((Date.now() - task.startTime) / 1000) : 0;

    // 更新状态和进度
    switch (task.status) {
        case 'starting':
            statusElement.textContent = '准备中';
            statusElement.className = 'ms-2 badge bg-info';
            progressBar.style.width = '5%';
            progressBar.className = 'progress-bar progress-bar-striped progress-bar-animated bg-info';
            progressText.textContent = '正在初始化水印创建参数...';
            break;
        case 'creating':
            statusElement.textContent = '创建中';
            statusElement.className = 'ms-2 badge bg-warning';
            progressBar.style.width = `${Math.round(task.progress)}%`;
            progressBar.className = 'progress-bar progress-bar-striped progress-bar-animated bg-warning';
            
            // 根据进度显示不同的阶段
            if (task.progress < 30) {
                progressText.textContent = '正在生成特征水印位模式...';
            } else if (task.progress < 60) {
                progressText.textContent = '正在创建后门触发集样本...';
            } else if (task.progress < 90) {
                progressText.textContent = '正在计算嵌入矩阵和验证密钥...';
            } else {
                progressText.textContent = '正在保存水印数据...';
            }
            
            if (elapsed > 0) {
                progressText.textContent += ` (${elapsed}秒)`;
            }
            break;
        case 'completed':
            statusElement.textContent = '已完成';
            statusElement.className = 'ms-2 badge bg-success';
            progressBar.style.width = '100%';
            progressBar.className = 'progress-bar bg-success';
            progressText.textContent = `水印创建成功！ (耗时 ${elapsed}秒)`;
            // 更改图标
            const container = document.getElementById(`watermark-progress-${taskKey}`);
            if (container) {
                const icon = container.querySelector('.fa-spinner');
                if (icon) {
                    icon.className = 'fas fa-check-circle text-success me-2';
                }
                container.classList.remove('alert-info');
                container.classList.add('alert-success');
                container.style.borderLeft = '4px solid #198754';
            }
            break;
        case 'failed':
            statusElement.textContent = '失败';
            statusElement.className = 'ms-2 badge bg-danger';
            progressBar.style.width = '0%';
            progressBar.className = 'progress-bar bg-danger';
            progressText.textContent = `创建失败: ${task.error}`;
            if (elapsed > 0) {
                progressText.textContent += ` (耗时 ${elapsed}秒)`;
            }
            // 更改图标和样式
            const failContainer = document.getElementById(`watermark-progress-${taskKey}`);
            if (failContainer) {
                const icon = failContainer.querySelector('.fa-spinner');
                if (icon) {
                    icon.className = 'fas fa-exclamation-triangle text-danger me-2';
                }
                failContainer.classList.remove('alert-info');
                failContainer.classList.add('alert-danger');
                failContainer.style.borderLeft = '4px solid #dc3545';
            }
            break;
        case 'cancelled':
            statusElement.textContent = '已取消';
            statusElement.className = 'ms-2 badge bg-secondary';
            progressBar.style.width = '0%';
            progressBar.className = 'progress-bar bg-secondary';
            progressText.textContent = `任务已取消 (耗时 ${elapsed}秒)`;
            // 更改图标和样式
            const cancelContainer = document.getElementById(`watermark-progress-${taskKey}`);
            if (cancelContainer) {
                const icon = cancelContainer.querySelector('.fa-spinner');
                if (icon) {
                    icon.className = 'fas fa-ban text-secondary me-2';
                }
                cancelContainer.classList.remove('alert-info');
                cancelContainer.classList.add('alert-secondary');
                cancelContainer.style.borderLeft = '4px solid #6c757d';
            }
            break;
    }
}

// 取消水印创建任务
function cancelWatermarkCreation(taskKey) {
    const task = watermarkCreationTasks.get(taskKey);
    if (!task) return;

    if (task.status === 'creating' || task.status === 'starting') {
        watermarkCreationTasks.set(taskKey, {
            ...task,
            status: 'cancelled',
            progress: 0
        });
        
        updateWatermarkProgress(taskKey);
        showToast(`已取消水印 "${task.modelId}" 的创建任务`, 'warning');
        
        // 禁用取消按钮
        const cancelBtn = document.querySelector(`#watermark-progress-${taskKey} button`);
        if (cancelBtn) {
            cancelBtn.disabled = true;
            cancelBtn.innerHTML = '<i class="fas fa-check"></i> 已取消';
        }
        
        // 2秒后清理
        setTimeout(() => {
            watermarkCreationTasks.delete(taskKey);
            hideWatermarkCreationProgress(taskKey);
        }, 2000);
    }
}

// 隐藏水印创建进度
function hideWatermarkCreationProgress(taskKey) {
    const progressContainer = document.getElementById(`watermark-progress-${taskKey}`);
    if (progressContainer) {
        progressContainer.style.opacity = '0';
        setTimeout(() => {
            progressContainer.remove();
        }, 300);
    }
}

// 备用：在前端模拟生成（如后端不可用时）
async function parameterWatermarkGenerator(owner_id, model_id, feature_config) {
    // 这里以最小实现示意：仅把参数组织为文本返回
    const payload = {
        owner_id, model_id,
        feature_config,
        generated_at: new Date().toISOString()
    };
    return JSON.stringify(payload, null, 2);
}

async function backdoorWatermarkGenerator(owner_id, model_id, backdoor_config) {
    // 示例：返回一个透明 1x1 PNG 的 base64，用于占位
    const pngBase64 =
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFugK6mWm3tQAAAABJRU5ErkJggg==';
    return pngBase64;
}

// 加载水印列表
async function loadWatermarks() {
    try {
        // 获取当前登录用户的ID
        const currentUser = getCurrentUser();
        const owner_id = currentUser ? currentUser.username : null;
        
        // 如果有当前用户，只加载该用户的水印
        const result = await fedIPRAPI.getWatermarks(owner_id);
        watermarks = result.watermarks || [];
        
        console.log(`加载水印列表完成: ${watermarks.length} 个水印 ${owner_id ? `(用户: ${owner_id})` : '(所有用户)'}`);
        
        // 更新水印数量统计
        updateWatermarkCount(watermarks.length);
        
        renderWatermarkList();
        updateWatermarkOptions();
        
    } catch (error) {
        console.error('Failed to load watermarks:', error);
        showToast('加载水印列表失败: ' + APIErrorHandler.handle(error), 'error');
        // 加载失败时将水印数量设为0
        updateWatermarkCount(0);
    }
}

// 获取当前用户信息
function getCurrentUser() {
    const storedUser = localStorage.getItem('fedIPR_user');
    if (storedUser) {
        try {
            return JSON.parse(storedUser);
        } catch (e) {
            console.warn('解析用户信息失败:', e);
            return null;
        }
    }
    return null;
}

// 切换用户
function switchUser(username) {
    const user = {
        username: username,
        role: 'client',
        email: `${username}@example.com`
    };
    
    // 保存到localStorage
    localStorage.setItem('fedIPR_user', JSON.stringify(user));
    
    // 更新UI
    updateUserUI(user);
    
    // 初始化用户界面
    initializeUserInterface();
    
    // 重新加载水印列表
    if (currentSection === 'watermark') {
        loadWatermarks();
    }
    
    showToast(`已切换到用户: ${username}`, 'success');
}

// 更新用户UI
function updateUserUI(user) {
    const usernameElement = document.getElementById('current-username');
    if (usernameElement) {
        usernameElement.textContent = user.username;
    }
}

// 显示水印可视化
async function displayWatermarkVisualization(watermarkId) {
    try {
        // 查找对应的水印数据
        const watermark = watermarks.find(w => w.watermark_id === watermarkId);
        if (!watermark) {
            showToast('未找到指定的水印数据', 'warning');
            return;
        }
        
        // 确定水印类型
        let visualizationType = '';
        if (watermark.watermark_type === 'backdoor') {
            visualizationType = 'backdoor';
        } else if (watermark.watermark_type === 'feature') {
            visualizationType = 'feature';
        } else if (watermark.watermark_type === 'both') {
            // 对于混合水印，优先显示特征水印（更丰富的可视化效果）
            visualizationType = 'feature';
        } else {
            showToast('未知的水印类型', 'warning');
            return;
        }
        
        // 切换到水印管理面板（如果不在的话）
        const currentSection = document.querySelector('.content-section.active');
        const watermarkSection = document.getElementById('watermark-section');
        if (currentSection && currentSection.id !== 'watermark-section') {
            // 隐藏当前面板
            currentSection.classList.remove('active');
            // 显示水印管理面板
            watermarkSection.classList.add('active');
            // 更新导航状态
            document.querySelectorAll('.nav-link').forEach(link => link.classList.remove('active'));
            document.querySelector('[data-section="watermark"]').classList.add('active');
        }
        
        // 设置可视化类型选择器
        const visualizationSelect = document.getElementById('visualization-watermark-select');
        if (visualizationSelect) {
            visualizationSelect.value = visualizationType;
        }
        
        // 滚动到可视化面板
        const visualizationPanel = document.querySelector('#watermark-section .row.mt-4');
        if (visualizationPanel) {
            visualizationPanel.scrollIntoView({ 
                behavior: 'smooth', 
                block: 'start' 
            });
        }
        
        // 等待一下再加载可视化，确保面板切换完成
        setTimeout(async () => {
            try {
                // 直接调用可视化函数，传入水印ID和类型
                if (typeof loadWatermarkVisualization === 'function') {
                    await loadWatermarkVisualization(watermarkId, visualizationType);
                } else {
                    // 如果函数不存在，直接调用对应的渲染函数
                    if (visualizationType === 'backdoor') {
                        await renderBackdoorWatermarkVisualization(watermarkId);
                    } else {
                        await renderFeatureWatermarkVisualization(watermarkId);
                    }
                }
                
                // 显示成功提示
                showToast(`已显示水印 "${watermark.model_id}" 的${visualizationType === 'backdoor' ? '后门' : '特征'}水印可视化`, 'success');
                
            } catch (error) {
                console.error('可视化加载失败:', error);
                showToast('可视化加载失败: ' + error.message, 'error');
            }
        }, 300);
        
    } catch (error) {
        console.error('显示水印可视化失败:', error);
        showToast('显示可视化失败: ' + APIErrorHandler.handle(error), 'error');
    }
}

// 渲染水印列表
function renderWatermarkList() {
    const container = document.getElementById('watermark-list');
    
    if (watermarks.length === 0) {
        container.innerHTML = `
            <div class="text-center text-muted">
                <i class="fas fa-inbox fa-2x"></i>
                <p class="mt-2">暂无水印记录</p>
                <p class="small">请先创建水印</p>
            </div>
        `;
        return;
    }
    
    container.innerHTML = watermarks.map(watermark => {
        // 根据实际配置参数动态确定水印类型
        let watermarkTypeText, typeClass;
        
        // 获取配置参数值
        let featureAmplitude = 0;
        let backdoorSamples = 0;
        
        // 检查特征水印嵌入强度
        if (watermark.config && watermark.config.feature && 
            watermark.config.feature.embedding_amplitude !== undefined && 
            watermark.config.feature.embedding_amplitude !== null) {
            featureAmplitude = watermark.config.feature.embedding_amplitude;
        }
        
        // 检查后门水印采样数量
        if (watermark.config && watermark.config.backdoor && 
            watermark.config.backdoor.num_samples !== undefined && 
            watermark.config.backdoor.num_samples !== null) {
            backdoorSamples = watermark.config.backdoor.num_samples;
        }
        
        // 根据判断标准设置标签
        if (featureAmplitude !== 0 && backdoorSamples !== 0) {
            // 特征水印嵌入强度不为0 且 后门水印采样数量不为0
            watermarkTypeText = '混合水印';
            typeClass = 'bg-primary';
        } else if (featureAmplitude === 0 && backdoorSamples !== 0) {
            // 特征水印嵌入强度为0 且 后门水印采样数量不为0
            watermarkTypeText = '后门水印';
            typeClass = 'bg-warning';
        } else if (featureAmplitude !== 0 && backdoorSamples === 0) {
            // 特征水印嵌入强度不为0 且 后门水印采样数量为0
            watermarkTypeText = '特征水印';
            typeClass = 'bg-success';
        } else {
            // 特征水印嵌入强度为0 且 后门水印采样数量为0
            watermarkTypeText = '无水印';
            typeClass = 'bg-secondary';
        }
        
        // 构建配置信息显示 - 根据水印类型显示不同的标签
        let configInfo = '';
        
        if (watermarkTypeText === '无水印') {
            // 无水印：不显示任何配置标签
            configInfo = '';
        } else if (watermarkTypeText === '特征水印') {
            // 特征水印：只显示位数和嵌入强度
            if (watermark.config && watermark.config.feature) {
                const fc = watermark.config.feature;
                configInfo += `<span class="badge bg-info me-1">位数: ${fc.num_bits || 20}</span>`;
                if (fc.embedding_amplitude !== undefined) {
                    configInfo += `<span class="badge bg-secondary me-1">强度: ${fc.embedding_amplitude}</span>`;
                }
            }
        } else if (watermarkTypeText === '后门水印') {
            // 后门水印：只显示采样数量和触发器
            if (watermark.config && watermark.config.backdoor) {
                const bc = watermark.config.backdoor;
                configInfo += `<span class="badge bg-warning me-1">采样: ${bc.num_samples || 10}</span>`;
                if (bc.trigger_size) {
                    configInfo += `<span class="badge bg-secondary me-1">触发器: ${bc.trigger_size}px</span>`;
                }
            }
        } else if (watermarkTypeText === '混合水印') {
            // 混合水印：显示所有标签
            if (watermark.config) {
                if (watermark.config.feature) {
                    const fc = watermark.config.feature;
                    configInfo += `<span class="badge bg-info me-1">位数: ${fc.num_bits || 20}</span>`;
                    if (fc.embedding_amplitude !== undefined) {
                        configInfo += `<span class="badge bg-secondary me-1">强度: ${fc.embedding_amplitude}</span>`;
                    }
                }
                if (watermark.config.backdoor) {
                    const bc = watermark.config.backdoor;
                    configInfo += `<span class="badge bg-warning me-1">采样: ${bc.num_samples || 10}</span>`;
                    if (bc.trigger_size) {
                        configInfo += `<span class="badge bg-secondary me-1">触发器: ${bc.trigger_size}px</span>`;
                    }
                }
            }
        }
        
        return `
            <div class="watermark-item border rounded p-3 mb-2">
                <div class="d-flex justify-content-between align-items-start">
                    <div class="flex-grow-1">
                        <h6 class="mb-1">
                            <i class="fas fa-fingerprint text-primary me-1"></i>
                            ${watermark.model_id}
                        </h6>
                        <p class="mb-1 text-muted small">
                            <i class="fas fa-user me-1"></i>
                            所有者: ${watermark.owner_id}
                        </p>
                        <p class="mb-2 text-muted small">
                            <i class="fas fa-key me-1"></i>
                            ID: <code>${watermark.watermark_id}</code>
                        </p>
                        <div class="watermark-meta">
                            <span class="badge bg-outline-primary me-1">${watermark.model_architecture || 'unknown'}</span>
                            <span class="badge ${typeClass} me-1 watermark-type-badge">${watermarkTypeText}</span>
                            ${configInfo}
                        </div>
                    </div>
                    <div class="d-flex flex-column">
                        <button class="btn btn-sm btn-outline-info mb-1" onclick="displayWatermarkVisualization('${watermark.watermark_id}')" title="在可视化面板中显示">
                            <i class="fas fa-eye"></i>
                        </button>
                        <button class="btn btn-sm btn-outline-danger" onclick="deleteWatermark('${watermark.watermark_id}')" title="删除水印">
                            <i class="fas fa-trash"></i>
                        </button>
                    </div>
                </div>
                <div class="mt-2 pt-2 border-top">
                    <small class="text-muted">
                        <i class="fas fa-clock me-1"></i>
                        创建时间: ${new Date(watermark.creation_timestamp).toLocaleString('zh-CN')}
                    </small>
                </div>
            </div>
        `;
    }).join('');
}

// 更新水印选项
function updateWatermarkOptions() {
    const select = document.getElementById('verify-watermark-id');
    select.innerHTML = '<option value="">选择要验证的水印</option>';
    
    watermarks.forEach(watermark => {
        const option = document.createElement('option');
        option.value = watermark.id;
        option.textContent = `${watermark.model_id} (${watermark.owner_id})`;
        select.appendChild(option);
    });
    
    // 同时更新可视化面板的特定水印选择器
    updateVisualizationWatermarkOptions();
}

// 更新可视化面板的水印选择器
function updateVisualizationWatermarkOptions() {
    const select = document.getElementById('visualization-specific-watermark-select');
    if (!select) return;
    
    select.innerHTML = '<option value="">选择特定水印 (可选)</option>';
    
    watermarks.forEach(watermark => {
        const option = document.createElement('option');
        option.value = watermark.watermark_id;
        
        // 根据实际配置参数动态判断水印类型
        let typeLabel = '';
        
        // 获取配置参数值
        let featureAmplitude = 0;
        let backdoorSamples = 0;
        
        // 检查特征水印嵌入强度
        if (watermark.config && watermark.config.feature && 
            watermark.config.feature.embedding_amplitude !== undefined && 
            watermark.config.feature.embedding_amplitude !== null) {
            featureAmplitude = watermark.config.feature.embedding_amplitude;
        }
        
        // 检查后门水印采样数量
        if (watermark.config && watermark.config.backdoor && 
            watermark.config.backdoor.num_samples !== undefined && 
            watermark.config.backdoor.num_samples !== null) {
            backdoorSamples = watermark.config.backdoor.num_samples;
        }
        
        // 根据判断标准设置类型标签
        if (featureAmplitude !== 0 && backdoorSamples !== 0) {
            typeLabel = '[混合]';
        } else if (featureAmplitude === 0 && backdoorSamples !== 0) {
            typeLabel = '[后门]';
        } else if (featureAmplitude !== 0 && backdoorSamples === 0) {
            typeLabel = '[特征]';
        } else {
            typeLabel = '[无水印]';
        }
        
        option.textContent = `${typeLabel} ${watermark.model_id} (${watermark.owner_id})`;
        select.appendChild(option);
    });
}

// 删除水印
async function deleteWatermark(watermarkId) {
    if (!confirm('确定要删除这个水印吗？此操作不可撤销。')) {
        return;
    }
    
    console.log('开始删除水印:', watermarkId);
    
    // 设置操作进行中标记，避免交互检测干扰
    isOperationInProgress = true;
    
    try {
        showLoading(true);
        console.log('显示加载模态框');
        
        const response = await fedIPRAPI.deleteWatermark(watermarkId);
        console.log('删除水印API响应:', response);
        
        showToast('水印删除成功！', 'success');
        await loadWatermarks();
        console.log('刷新水印列表完成');
        
    } catch (error) {
        console.error('删除水印失败:', error);
        showToast('删除水印失败: ' + APIErrorHandler.handle(error), 'error');
    } finally {
        console.log('隐藏加载模态框');
        showLoading(false);
        
        // 重置操作标记
        isOperationInProgress = false;
        console.log('删除水印操作完成');
    }
}

// 加载水印选项（用于验证页面）
async function loadWatermarkOptions() {
    if (watermarks.length === 0) {
        await loadWatermarks();
    }
}

// 显示验证结果
function showVerificationResult(result) {
    const container = document.getElementById('verification-results');
    const content = document.getElementById('verification-results-content');
    
    const statusClass = result.verified ? 'success' : 'failure';
    const statusIcon = result.verified ? 'check-circle' : 'times-circle';
    const statusText = result.verified ? '验证通过' : '验证失败';
    
    content.innerHTML = `
        <div class="verification-result ${statusClass}">
            <div class="row">
                <div class="col-md-6">
                    <h5><i class="fas fa-${statusIcon}"></i> ${statusText}</h5>
                    <p><strong>置信度:</strong> ${(result.confidence * 100).toFixed(2)}%</p>
                    <p><strong>验证类型:</strong> ${result.verification_type}</p>
                    <p><strong>处理时间:</strong> ${result.processing_time}ms</p>
                </div>
                <div class="col-md-6">
                    <h6>详细信息:</h6>
                    <ul>
                        ${result.details ? result.details.map(detail => `<li>${detail}</li>`).join('') : '<li>无详细信息</li>'}
                    </ul>
                </div>
            </div>
        </div>
    `;
    
    container.style.display = 'block';
    container.scrollIntoView({ behavior: 'smooth' });
}

// 加载验证历史
async function loadVerificationHistory() {
    try {
        const result = await fedIPRAPI.getVerificationHistory();
        verificationHistory = result.verifications || [];
        
        renderVerificationHistory();
        
    } catch (error) {
        console.error('Failed to load verification history:', error);
        showToast('加载验证历史失败: ' + APIErrorHandler.handle(error), 'error');
    }
}

// 渲染验证历史
function renderVerificationHistory() {
    const tbody = document.getElementById('history-table-body');
    
    if (verificationHistory.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="8" class="text-center text-muted">
                    <i class="fas fa-inbox fa-2x"></i>
                    <p class="mt-2">暂无验证记录</p>
                </td>
            </tr>
        `;
        return;
    }
    
    tbody.innerHTML = verificationHistory.map(record => {
        const statusBadge = record.verified ? 
            '<span class="badge bg-success">通过</span>' : 
            '<span class="badge bg-danger">失败</span>';
        
        return `
            <tr>
                <td>${record.id}</td>
                <td>${record.model_id}</td>
                <td>${record.owner_id}</td>
                <td>${record.verification_type}</td>
                <td>${statusBadge}</td>
                <td>${(record.confidence * 100).toFixed(1)}%</td>
                <td>${new Date(record.created_at).toLocaleString('zh-CN')}</td>
                <td>
                    <button class="btn btn-sm btn-outline-info" onclick="viewVerificationDetail('${record.id}')">
                        <i class="fas fa-eye"></i>
                    </button>
                </td>
            </tr>
        `;
    }).join('');
}

// 查看验证详情
async function viewVerificationDetail(verificationId) {
    try {
        showLoading(true);
        const result = await fedIPRAPI.getVerificationResult(verificationId);
        showVerificationDetailModal(result);
    } catch (error) {
        showToast('获取验证详情失败: ' + APIErrorHandler.handle(error), 'error');
    } finally {
        showLoading(false);
    }
}

// 显示验证详情模态框
function showVerificationDetailModal(result) {
    // 创建模态框HTML
    const modalHtml = `
        <div class="modal fade" id="verificationDetailModal" tabindex="-1">
            <div class="modal-dialog modal-lg">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">验证详情</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    <div class="modal-body">
                        ${formatVerificationDetail(result)}
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">关闭</button>
                    </div>
                </div>
            </div>
        </div>
    `;
    
    // 添加到页面并显示
    document.body.insertAdjacentHTML('beforeend', modalHtml);
    const modal = new bootstrap.Modal(document.getElementById('verificationDetailModal'));
    modal.show();
    
    // 模态框关闭后移除
    document.getElementById('verificationDetailModal').addEventListener('hidden.bs.modal', function() {
        this.remove();
    });
}

// 格式化验证详情
function formatVerificationDetail(result) {
    return `
        <div class="row">
            <div class="col-md-6">
                <h6>基本信息</h6>
                <table class="table table-sm">
                    <tr><td>验证ID:</td><td>${result.id}</td></tr>
                    <tr><td>模型ID:</td><td>${result.model_id}</td></tr>
                    <tr><td>所有者:</td><td>${result.owner_id}</td></tr>
                    <tr><td>验证类型:</td><td>${result.verification_type}</td></tr>
                    <tr><td>结果:</td><td>${result.verified ? '通过' : '失败'}</td></tr>
                    <tr><td>置信度:</td><td>${(result.confidence * 100).toFixed(2)}%</td></tr>
                </table>
            </div>
            <div class="col-md-6">
                <h6>技术详情</h6>
                <table class="table table-sm">
                    <tr><td>处理时间:</td><td>${result.processing_time}ms</td></tr>
                    <tr><td>算法版本:</td><td>${result.algorithm_version || 'N/A'}</td></tr>
                    <tr><td>创建时间:</td><td>${new Date(result.created_at).toLocaleString('zh-CN')}</td></tr>
                </table>
            </div>
        </div>
        ${result.details ? `
            <div class="mt-3">
                <h6>详细信息</h6>
                <ul>
                    ${result.details.map(detail => `<li>${detail}</li>`).join('')}
                </ul>
            </div>
        ` : ''}
    `;
}

// 刷新历史记录
function refreshHistory() {
    loadVerificationHistory();
    showToast('历史记录已刷新', 'info');
}

// 保存设置
function handleSaveSettings(e) {
    e.preventDefault();
    
    const baseURL = document.getElementById('api-base-url').value;
    const timeout = parseInt(document.getElementById('api-timeout').value) * 1000;
    const autoRefresh = document.getElementById('auto-refresh').checked;
    
    // 更新API配置
    fedIPRAPI.setBaseURL(baseURL);
    fedIPRAPI.setTimeout(timeout);
    
    // 保存到本地存储
    localStorage.setItem('fedIPR_settings', JSON.stringify({
        baseURL,
        timeout,
        autoRefresh
    }));
    
    // 自动刷新功能已改为基于用户交互，不再依赖此选项
    showToast('设置已保存（注：系统状态检查已改为基于用户交互触发）', 'success');
}

// 测试连接
async function testConnection() {
    try {
        showLoading(true);
        await fedIPRAPI.healthCheck();
        showToast('连接测试成功！', 'success');
    } catch (error) {
        showToast('连接测试失败: ' + APIErrorHandler.handle(error), 'error');
    } finally {
        showLoading(false);
    }
}

// 清除缓存
async function clearCache() {
    if (!confirm('确定要清除所有缓存吗？')) {
        return;
    }
    
    try {
        showLoading(true);
        await fedIPRAPI.clearCache();
        showToast('缓存已清除', 'success');
    } catch (error) {
        showToast('清除缓存失败: ' + APIErrorHandler.handle(error), 'error');
    } finally {
        showLoading(false);
    }
}

// 导出数据
async function exportData() {
    try {
        showLoading(true);
        const data = await fedIPRAPI.exportData();
        
        // 创建下载链接
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `fedipr_export_${new Date().toISOString().split('T')[0]}.json`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
        
        showToast('数据导出成功', 'success');
    } catch (error) {
        showToast('数据导出失败: ' + APIErrorHandler.handle(error), 'error');
    } finally {
        showLoading(false);
    }
}

// 显示系统信息
async function showSystemInfo() {
    try {
        showLoading(true);
        const info = await fedIPRAPI.getSystemInfo();
        
        const infoHtml = `
            <div class="modal fade" id="systemInfoModal" tabindex="-1">
                <div class="modal-dialog">
                    <div class="modal-content">
                        <div class="modal-header">
                            <h5 class="modal-title">系统信息</h5>
                            <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                        </div>
                        <div class="modal-body">
                            <table class="table table-sm">
                                <tr><td>系统版本:</td><td>${info.version || 'N/A'}</td></tr>
                                <tr><td>Python版本:</td><td>${info.python_version || 'N/A'}</td></tr>
                                <tr><td>运行时间:</td><td>${info.uptime || 'N/A'}</td></tr>
                                <tr><td>内存使用:</td><td>${info.memory_usage || 'N/A'}</td></tr>
                                <tr><td>CPU使用:</td><td>${info.cpu_usage || 'N/A'}</td></tr>
                            </table>
                        </div>
                        <div class="modal-footer">
                            <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">关闭</button>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        document.body.insertAdjacentHTML('beforeend', infoHtml);
        const modal = new bootstrap.Modal(document.getElementById('systemInfoModal'));
        modal.show();
        
        document.getElementById('systemInfoModal').addEventListener('hidden.bs.modal', function() {
            this.remove();
        });
        
    } catch (error) {
        showToast('获取系统信息失败: ' + APIErrorHandler.handle(error), 'error');
    } finally {
        showLoading(false);
    }
}

// 显示/隐藏加载状态
function showLoading(show) {
    const modal = document.getElementById('loadingModal');
    if (!modal) {
        console.error('找不到 loadingModal 元素');
        return;
    }
    
    if (show) {
        // 显示模态框
        try {
            const modalInstance = bootstrap.Modal.getOrCreateInstance(modal);
            modalInstance.show();
            console.log('显示加载模态框');
        } catch (error) {
            console.error('显示模态框失败:', error);
        }
    } else {
        // 隐藏模态框
        try {
            console.log('开始隐藏加载模态框');
            
            // 方法1: 尝试获取现有实例并隐藏
            const modalInstance = bootstrap.Modal.getInstance(modal);
            if (modalInstance) {
                modalInstance.hide();
                console.log('通过现有实例隐藏模态框');
            } else {
                // 方法2: 创建新实例并隐藏
                const newInstance = bootstrap.Modal.getOrCreateInstance(modal);
                newInstance.hide();
                console.log('通过新实例隐藏模态框');
            }
            
        } catch (error) {
            console.error('隐藏模态框失败:', error);
        }
        
        // 方法3: 强制清理模态框状态 (作为最后的保险措施)
        setTimeout(() => {
            try {
                // 移除 Bootstrap 添加的类和样式
                modal.classList.remove('show');
                modal.style.display = 'none';
                modal.setAttribute('aria-hidden', 'true');
                modal.removeAttribute('aria-modal');
                
                // 清理 body 的模态状态
                document.body.classList.remove('modal-open');
                document.body.style.overflow = '';
                document.body.style.paddingRight = '';
                
                // 移除可能残留的背景遮罩
                const backdrops = document.querySelectorAll('.modal-backdrop');
                backdrops.forEach(backdrop => backdrop.remove());
                
                console.log('强制清理模态框状态完成');
            } catch (cleanupError) {
                console.error('清理模态框状态失败:', cleanupError);
            }
        }, 200); // 给 Bootstrap 动画一些时间
    }
}

// 显示提示消息
function showToast(message, type = 'info') {
    const toastHtml = `
        <div class="toast" role="alert">
            <div class="toast-header">
                <i class="fas fa-${getToastIcon(type)} text-${getToastColor(type)}"></i>
                <strong class="ms-2 me-auto">FedIPR</strong>
                <small>刚刚</small>
                <button type="button" class="btn-close" data-bs-dismiss="toast"></button>
            </div>
            <div class="toast-body">
                ${message}
            </div>
        </div>
    `;
    
    const container = document.getElementById('toast-container');
    container.insertAdjacentHTML('beforeend', toastHtml);
    
    const toast = container.lastElementChild;
    const bsToast = new bootstrap.Toast(toast);
    bsToast.show();
    
    // 自动移除
    toast.addEventListener('hidden.bs.toast', () => toast.remove());
}

// 获取提示图标
function getToastIcon(type) {
    const icons = {
        success: 'check-circle',
        error: 'exclamation-circle',
        warning: 'exclamation-triangle',
        info: 'info-circle'
    };
    return icons[type] || 'info-circle';
}

// 获取提示颜色
function getToastColor(type) {
    const colors = {
        success: 'success',
        error: 'danger',
        warning: 'warning',
        info: 'info'
    };
    return colors[type] || 'info';
}

// 绑定用户交互检测事件
function bindUserInteractionEvents() {
    // 用户交互类型列表
    const interactionEvents = ['click', 'submit', 'change', 'focus'];
    
    // 添加全局交互监听器
    interactionEvents.forEach(eventType => {
        document.addEventListener(eventType, debounce(onUserInteraction, 1000), true);
    });
    
    // 导航切换时也检测
    document.querySelectorAll('.nav-link[data-section]').forEach(link => {
        link.addEventListener('click', debounce(onUserInteraction, 500));
    });
}

// 用户交互处理函数
async function onUserInteraction() {
    // 如果有操作正在进行中，跳过状态检查
    if (isOperationInProgress) {
        console.log('操作进行中，跳过状态检查');
        return;
    }
    
    // 静默检查系统状态（不显示阻断模态）
    try {
        await checkSystemStatus(false);
    } catch (error) {
        console.log('背景状态检查失败:', error);
        // 不显示错误提示，避免干扰用户
    }
}

// 防抖函数，避免频繁检查
function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func.apply(this, args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

// 启动自动刷新（已禁用）
function startAutoRefresh() {
    // 不再启动定时刷新，改为基于用户交互
    console.log('自动刷新已禁用，改为基于用户交互的状态检查');
    stopAutoRefresh();
}

// 停止自动刷新
function stopAutoRefresh() {
    if (refreshInterval) {
        clearInterval(refreshInterval);
        refreshInterval = null;
    }
}

// 移除页面可见性变化处理（不再需要）
// document.addEventListener('visibilitychange', () => {
//     if (document.visibilityState === 'visible') {
//         checkSystemStatus(false);
//     }
// });

// 加载保存的设置
function loadSavedSettings() {
    const saved = localStorage.getItem('fedIPR_settings');
    if (saved) {
        const settings = JSON.parse(saved);
        fedIPRAPI.setBaseURL(settings.baseURL);
        fedIPRAPI.setTimeout(settings.timeout);
        
        // 更新UI
        document.getElementById('api-base-url').value = settings.baseURL;
        document.getElementById('api-timeout').value = settings.timeout / 1000;
        document.getElementById('auto-refresh').checked = settings.autoRefresh;
        
        // 注：自动刷新功能已改为基于用户交互，不再使用定时器
    }
}

// ================================ 用户认证相关功能 ================================

// 检查用户认证状态
async function checkAuthStatus() {
    // 不再检查localStorage的token，因为现在使用session cookie
    console.log('checkAuthStatus: 开始检查认证状态');
    console.log('checkAuthStatus: 当前路径:', window.location.pathname);
    
    try {
        // 如果页面能正常加载（即没有被重定向到登录页），说明已认证
        // 我们可以通过检查当前页面URL来判断
        if (window.location.pathname === '/login.html') {
            console.log('checkAuthStatus: 当前在登录页面，跳过认证检查');
            return;
        }
        
        console.log('checkAuthStatus: 检查localStorage中的用户信息');
        // 尝试获取用户信息从localStorage（如果有的话）
        const storedUser = localStorage.getItem('fedIPR_user');
        if (storedUser) {
            try {
                const user = JSON.parse(storedUser);
                console.log('checkAuthStatus: 找到用户信息，更新UI:', user.username);
                updateUserUI(user);
            } catch (e) {
                console.warn('checkAuthStatus: 解析用户信息失败:', e);
            }
        } else {
            console.log('checkAuthStatus: 没有找到localStorage中的用户信息');
        }
        
        console.log('checkAuthStatus: 认证检查完成，认为已认证');
        // 如果能到达这里，说明认证成功（因为服务器端已验证session cookie）
    } catch (error) {
        console.error('checkAuthStatus: 认证检查失败:', error);
        // 如果有错误，重定向到登录页面
        window.location.href = '/login.html';
    }
}

// 更新用户界面
function updateUserUI(user) {
    const usernameElement = document.getElementById('current-username');
    if (usernameElement) {
        usernameElement.textContent = user.username;
    }
    
    // 根据用户角色显示或隐藏某些功能
    updateUIByRole(user.role);
}

// 根据用户角色更新界面
function updateUIByRole(role) {
    // 根据用户角色显示或隐藏功能
    if (role === 'client') {
        // 客户端用户只能看到部分功能
        // 可以在这里隐藏某些管理功能
    } else if (role === 'admin') {
        // 管理员可以看到所有功能
    }
}

// 显示用户资料模态框
function showUserProfile() {
    const user = JSON.parse(localStorage.getItem('fedIPR_user') || '{}');
    
    const profileHtml = `
        <div class="modal fade" id="userProfileModal" tabindex="-1">
            <div class="modal-dialog">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title"><i class="fas fa-user"></i> 用户资料</h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    <div class="modal-body">
                        <div class="row">
                            <div class="col-md-6">
                                <p><strong>用户名:</strong> ${user.username || 'N/A'}</p>
                                <p><strong>邮箱:</strong> ${user.email || 'N/A'}</p>
                                <p><strong>角色:</strong> ${getRoleDisplayName(user.role) || 'N/A'}</p>
                            </div>
                            <div class="col-md-6">
                                <p><strong>机构:</strong> ${user.organization || 'N/A'}</p>
                                <p><strong>状态:</strong> <span class="badge bg-success">${getStatusDisplayName(user.status) || 'N/A'}</span></p>
                                <p><strong>注册时间:</strong> ${user.created_at ? new Date(user.created_at).toLocaleString('zh-CN') : 'N/A'}</p>
                            </div>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">关闭</button>
                    </div>
                </div>
            </div>
        </div>
    `;
    
    // 移除旧的模态框
    const existingModal = document.getElementById('userProfileModal');
    if (existingModal) {
        existingModal.remove();
    }
    
    // 添加新的模态框
    document.body.insertAdjacentHTML('beforeend', profileHtml);
    const modal = new bootstrap.Modal(document.getElementById('userProfileModal'));
    modal.show();
    
    // 模态框关闭后移除
    document.getElementById('userProfileModal').addEventListener('hidden.bs.modal', function() {
        this.remove();
    });
}

// 获取角色显示名称
function getRoleDisplayName(role) {
    const roleNames = {
        'client': '客户端',
        'server': '服务端',
        'admin': '管理员'
    };
    return roleNames[role] || role;
}

// 获取状态显示名称
function getStatusDisplayName(status) {
    const statusNames = {
        'active': '活跃',
        'inactive': '非活跃',
        'suspended': '已暂停'
    };
    return statusNames[status] || status;
}

// 用户登出
async function logout() {
    if (!confirm('确定要退出登录吗？')) {
        return;
    }
    
    try {
        // 调用登出API
        await fedIPRAPI.logout();
        
        // 清除本地认证数据
        clearAuthData();
        
        // 显示登出成功消息
        showToast('已成功退出登录', 'success');
        
        // 延迟跳转到登录页面
        setTimeout(() => {
            window.location.href = '/login.html';
        }, 1000);
        
    } catch (error) {
        console.error('登出失败:', error);
        // 即使API调用失败，也清除本地数据
        clearAuthData();
        window.location.href = '/login.html';
    }
}

// 清除认证数据
function clearAuthData() {
    // 只清除用户信息，不再清除token（因为现在使用session cookie）
    localStorage.removeItem('fedIPR_user');
    // session cookie会在用户登出或过期时由服务器处理
}