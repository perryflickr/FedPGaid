// FedIPR Frontend Main JavaScript

// 全局变量
let currentSection = 'dashboard';
let watermarks = [];
let verificationHistory = [];
let statusChart = null;
let refreshInterval = null;

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    console.log('main.js: DOMContentLoaded 事件触发');
    console.log('main.js: 当前路径:', window.location.pathname);
    
    // 简化的初始化：只检查用户信息，不进行认证检查
    const storedUser = localStorage.getItem('fedIPR_user');
    if (storedUser) {
        try {
            const user = JSON.parse(storedUser);
            console.log('main.js: 找到用户信息:', user.username);
            updateUserUI(user);
        } catch (e) {
            console.warn('main.js: 解析用户信息失败:', e);
        }
    }
    
    // 初始化应用（不检查认证状态）
    initializeApp();
});

// 应用初始化
async function initializeApp() {
    // 绑定事件监听器
    bindEventListeners();
    
    // 初始化图表
    initializeChart();
    
    // 检查系统状态
    await checkSystemStatus();
    
    // 加载初始数据
    await loadInitialData();
    
    // 启动定时刷新
    startAutoRefresh();
    
    // 显示欢迎消息
    showToast('欢迎使用 FedIPR 系统', 'success');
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
    const architecture = document.getElementById('fed-architecture').value;
    const weightType = document.getElementById('fed-model-config').value; // gamma | kernel
    const backdoorAlphaInput = document.getElementById('fed-backdoor-loss-alpha');
    const featureAlphaInput = document.getElementById('fed-feature-loss-alpha');
    const backdoorLossAlpha = backdoorAlphaInput ? parseFloat(backdoorAlphaInput.value) : 0.2;
    const featureLossAlpha = featureAlphaInput ? parseFloat(featureAlphaInput.value) : 0.2;

    if (!modelId || !architecture || !weightType) {
        showToast('请填写模型ID、模型架构与权重类型', 'warning');
        return;
    }

    // 组装训练参数（后端使用默认的CIFAR-10模型初始参数）
    const trainData = {
        task_id: `task_${Date.now()}`,
        model_id: modelId,
        model_architecture: architecture,
        init_params: { preset: architecture === 'resnet' ? 'resnet18_cifar10' : 'alexnet_cifar10' },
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
            break;
    }
}

// 检查系统状态
async function checkSystemStatus() {
    try {
        showLoading(true);
        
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
        showLoading(false);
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
async function handleCreateWatermark(e) {
    e.preventDefault();
    console.log('[DEBUG] handleCreateWatermark 被触发');

    const owner_id = document.getElementById('owner-id').value;
    const model_id = document.getElementById('model-id').value;
    const model_architecture = document.getElementById('model-architecture').value;

    if (!owner_id || !model_id) {
        showToast('请填写所有者ID与模型ID', 'warning');
        return;
    }

    // 特征水印参数
    const feature_config = {
        num_bits: parseInt(document.getElementById('feature-num-bits').value) || 20,
        bit_position_seed: parseInt(document.getElementById('bit-position-seed').value) || 42,
        amplitude: parseFloat(document.getElementById('embedding-amplitude').value) || 0.01,
        embedding_layers: (document.getElementById('embedding-layers').value || 'conv1,conv2').split(',').map(s => s.trim()).filter(Boolean)
    };

    // 后门水印参数
    const backdoor_config = {
        sampling_strategy: document.getElementById('sampling-strategy').value || 'random',
        trigger_strategy: document.getElementById('trigger-strategy').value || 'noise_injection',
        num_samples: parseInt(document.getElementById('num-samples').value) || 10,
        noise_intensity: parseFloat(document.getElementById('noise-intensity').value) || 0.1,
        trigger_size: parseInt(document.getElementById('trigger-size').value) || 4
    };
    backdoor_config.num_samples = Math.max(5, Math.min(20, backdoor_config.num_samples));

    try {
        showLoading(true);

        // 1) 生成并保存特征水印（txt）
        const featureRequestData = {
            owner_id,
            model_id,
            model_architecture,
            config: { watermark_type: 'feature', feature_config }
        };
        console.log('[DEBUG] 调用生成并保存特征水印:', featureRequestData);
        const featureSave = await fedIPRAPI.generateAndSaveFeature(featureRequestData);

        // 2) 生成并保存后门水印（png）
        const backdoorRequestData = {
            owner_id,
            model_id,
            model_architecture,
            config: { watermark_type: 'backdoor', backdoor_config }
        };
        console.log('[DEBUG] 调用生成并保存后门水印:', backdoorRequestData);
        console.log('[DEBUG] 后门水印配置详情:', JSON.stringify(backdoor_config, null, 2));
        console.log('[DEBUG] noise_intensity 参数值:', backdoor_config.noise_intensity);
        const backdoorSave = await fedIPRAPI.generateAndSaveBackdoor(backdoorRequestData);

        showToast('两种水印生成并保存成功！', 'success');
        console.log('保存结果:', featureSave, backdoorSave);

        // 可选：刷新列表或展示路径
        await loadWatermarks();
    } catch (error) {
        const message = APIErrorHandler.handle(error, 'creating watermark');
        showToast('创建水印失败: ' + message, 'error');
        console.error('[DEBUG] 创建水印异常:', error);
    } finally {
        showLoading(false);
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
        const result = await fedIPRAPI.getWatermarks();
        watermarks = result.watermarks || [];
        
        renderWatermarkList();
        updateWatermarkOptions();
        
    } catch (error) {
        console.error('Failed to load watermarks:', error);
        showToast('加载水印列表失败: ' + APIErrorHandler.handle(error), 'error');
    }
}

// 显示水印可视化
async function displayWatermarkVisualization(watermarkId) {
    try {
        showLoading(true);
        const result = await fedIPRAPI.getWatermarkVisualization(watermarkId, 'both');
        
        const visualizationArea = document.getElementById('visualization-area');
        if (!visualizationArea) return;
        
        let content = '<h5>水印可视化</h5>';
        
        if (result.backdoor_visualization) {
            content += `
                <div class="mb-3">
                    <h6>后门水印样本</h6>
                    <img src="data:image/png;base64,${result.backdoor_visualization}" 
                         class="img-fluid" alt="后门水印样本" style="max-width: 400px;">
                </div>
            `;
        }
        
        if (result.feature_visualization) {
            content += `
                <div class="mb-3">
                    <h6>特征水印位置热力图</h6>
                    <img src="data:image/png;base64,${result.feature_visualization}" 
                         class="img-fluid" alt="特征水印热力图" style="max-width: 400px;">
                </div>
            `;
        }
        
        if (result.statistics) {
            content += `
                <div class="mb-3">
                    <h6>统计信息</h6>
                    <pre class="bg-light p-2 small">${JSON.stringify(result.statistics, null, 2)}</pre>
                </div>
            `;
        }
        
        visualizationArea.innerHTML = content;
        visualizationArea.style.display = 'block';
        
    } catch (error) {
        console.error('Failed to get visualization:', error);
        showToast('获取可视化失败: ' + APIErrorHandler.handle(error), 'error');
    } finally {
        showLoading(false);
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
            </div>
        `;
        return;
    }
    
    container.innerHTML = watermarks.map(watermark => {
        const watermarkTypeText = watermark.watermark_type === 'backdoor' ? '后门水印' : '特征水印';
        const typeClass = watermark.watermark_type === 'backdoor' ? 'bg-warning' : 'bg-success';
        
        let configInfo = '';
        if (watermark.watermark_type === 'backdoor' && watermark.backdoor_config) {
            configInfo = `
                <span class="badge bg-info">${watermark.backdoor_config.sampling_strategy}</span>
                <span class="badge bg-secondary">${watermark.backdoor_config.sample_size} 样本</span>
            `;
        } else if (watermark.watermark_type === 'feature' && watermark.feature_config) {
            configInfo = `
                <span class="badge bg-info">${watermark.feature_config.num_bits} bits</span>
                <span class="badge bg-secondary">强度: ${watermark.feature_config.embedding_strength}</span>
            `;
        }
        
        return `
            <div class="watermark-item">
                <div class="d-flex justify-content-between align-items-start">
                    <div>
                        <h6 class="mb-1">${watermark.model_id}</h6>
                        <p class="mb-1 text-muted">${watermark.owner_id}</p>
                        <div class="watermark-meta">
                            <span class="badge bg-primary">${watermark.model_architecture}</span>
                            <span class="badge ${typeClass}">${watermarkTypeText}</span>
                            ${configInfo}
                        </div>
                    </div>
                    <div>
                        <button class="btn btn-sm btn-outline-info me-1" onclick="displayWatermarkVisualization('${watermark.id}')">
                            <i class="fas fa-eye"></i>
                        </button>
                        <button class="btn btn-sm btn-outline-danger" onclick="deleteWatermark('${watermark.id}')">
                            <i class="fas fa-trash"></i>
                        </button>
                    </div>
                </div>
                <div class="mt-2">
                    <small class="text-muted">
                        创建时间: ${new Date(watermark.created_at).toLocaleString('zh-CN')}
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
}

// 删除水印
async function deleteWatermark(watermarkId) {
    if (!confirm('确定要删除这个水印吗？此操作不可撤销。')) {
        return;
    }
    
    try {
        showLoading(true);
        await fedIPRAPI.deleteWatermark(watermarkId);
        showToast('水印删除成功！', 'success');
        await loadWatermarks();
    } catch (error) {
        showToast('删除水印失败: ' + APIErrorHandler.handle(error), 'error');
    } finally {
        showLoading(false);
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
    
    // 更新自动刷新
    if (autoRefresh) {
        startAutoRefresh();
    } else {
        stopAutoRefresh();
    }
    
    showToast('设置已保存', 'success');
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
    if (show) {
        bootstrap.Modal.getOrCreateInstance(modal).show();
    } else {
        bootstrap.Modal.getInstance(modal)?.hide();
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

// 启动自动刷新
function startAutoRefresh() {
    stopAutoRefresh();
    refreshInterval = setInterval(async () => {
        if (document.visibilityState === 'visible') {
            await checkSystemStatus();
        }
    }, 30000); // 每30秒刷新一次
}

// 停止自动刷新
function stopAutoRefresh() {
    if (refreshInterval) {
        clearInterval(refreshInterval);
        refreshInterval = null;
    }
}

// 页面可见性变化处理
document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') {
        checkSystemStatus();
    }
});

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
        
        if (settings.autoRefresh) {
            startAutoRefresh();
        }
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