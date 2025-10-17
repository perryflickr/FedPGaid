// FedIPR API Client
class FedIPRAPI {
    constructor(baseURL = (typeof window !== 'undefined' ? window.location.origin : 'http://localhost:8001')) {
        this.baseURL = baseURL;
        this.timeout = 30000; // 30 seconds
    }

    // 设置基础URL
    setBaseURL(url) {
        this.baseURL = url;
    }

    // 设置超时时间
    setTimeout(timeout) {
        this.timeout = timeout;
    }

    // 通用请求方法
    async request(endpoint, options = {}) {
        const url = `${this.baseURL}${endpoint}`;
        const config = {
            headers: {
                'Content-Type': 'application/json',
                ...options.headers
            },
            credentials: 'include',  // 总是包含cookies
            timeout: this.timeout,
            ...options
        };

        try {
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), this.timeout);

            const response = await fetch(url, {
                ...config,
                signal: controller.signal
            });

            clearTimeout(timeoutId);

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }

            const contentType = response.headers.get('content-type');
            if (contentType && contentType.includes('application/json')) {
                return await response.json();
            } else {
                return await response.text();
            }
        } catch (error) {
            if (error.name === 'AbortError') {
                throw new Error('请求超时');
            }
            throw error;
        }
    }

    // GET请求
    async get(endpoint) {
        return this.request(endpoint, { method: 'GET' });
    }

    // POST请求
    async post(endpoint, data) {
        return this.request(endpoint, {
            method: 'POST',
            body: JSON.stringify(data)
        });
    }

    // PUT请求
    async put(endpoint, data) {
        return this.request(endpoint, {
            method: 'PUT',
            body: JSON.stringify(data)
        });
    }

    // DELETE请求
    async delete(endpoint) {
        return this.request(endpoint, { method: 'DELETE' });
    }

    // 文件上传
    async uploadFile(endpoint, file, additionalData = {}) {
        const formData = new FormData();
        formData.append('file', file);
        
        Object.keys(additionalData).forEach(key => {
            formData.append(key, additionalData[key]);
        });

        return this.request(endpoint, {
            method: 'POST',
            body: formData,
            headers: {} // 让浏览器自动设置Content-Type
        });
    }

    // API方法定义

    // 健康检查
    async healthCheck() {
        return this.get('/api/v1/health');
    }

    // 系统状态
    async getSystemStatus() {
        return this.get('/api/v1/status');
    }

    // 创建水印
    async createWatermark(watermarkData) {
        return this.post('/api/v1/watermark/create', watermarkData);
    }

    // 生成并保存特征水印（返回保存路径）
    async generateAndSaveFeature(watermarkData) {
        return this.post('/api/v1/watermark/generate-save/feature', watermarkData);
    }

    // 生成并保存后门水印（返回保存路径）
    async generateAndSaveBackdoor(watermarkData) {
        return this.post('/api/v1/watermark/generate-save/backdoor', watermarkData);
    }

    // 获取水印列表
    async getWatermarks(owner_id = null) {
        const url = owner_id ? `/api/v1/watermark/list?owner_id=${encodeURIComponent(owner_id)}` : '/api/v1/watermark/list';
        return this.get(url);
    }

    // 获取水印详情
    async getWatermark(watermarkId) {
        return this.get(`/api/v1/watermark/${watermarkId}`);
    }

    // 获取水印可视化数据
    async getWatermarkVisualization(watermarkId, visualizationType = 'both') {
        return this.post('/api/v1/watermark/visualization', {
            watermark_id: watermarkId,
            visualization_type: visualizationType
        });
    }

    // 获取最新的可视化文件
    async getLatestVisualizationFiles(watermarkType) {
        return this.get(`/api/v1/watermark/visualization-files/${watermarkType}`);
    }

    // 删除水印
    async deleteWatermark(watermarkId) {
        return this.delete(`/api/v1/watermark/${watermarkId}`);
    }

    // 验证模型
    async verifyModel(verificationData) {
        return this.post('/api/v1/verify', verificationData);
    }

    // 模型文件验证（带文件上传）
    async verifyModelFile(watermarkId, modelFile, verificationType = 'ownership') {
        return this.uploadFile('/api/v1/verify/file', modelFile, {
            watermark_id: watermarkId,
            verification_type: verificationType
        });
    }

    // 获取验证历史
    async getVerificationHistory(page = 1, limit = 20) {
        return this.get(`/api/v1/verify/history?page=${page}&limit=${limit}`);
    }

    // 获取验证结果详情
    async getVerificationResult(verificationId) {
        return this.get(`/api/v1/verify/result/${verificationId}`);
    }

    // 获取统计信息
    async getStatistics() {
        return this.get('/api/v1/statistics');
    }

    // 导出数据
    async exportData(dataType = 'all') {
        return this.get(`/api/v1/export/${dataType}`);
    }

    // 清除缓存
    async clearCache() {
        return this.post('/api/v1/admin/clear-cache', {});
    }

    // 获取系统信息
    async getSystemInfo() {
        return this.get('/api/v1/admin/system-info');
    }

    // 获取联邦训练任务列表
    async getFederatedTasks() {
        return this.get('/api/v1/federated/tasks');
    }

    // ================================ 区块链相关API方法 ================================

    // 注册训练任务到区块链
    async registerTrainingTask(taskData) {
        return this.post('/api/v1/blockchain/task/register', taskData);
    }

    // 记录参数传输到区块链
    async recordParameterTransfer(parameterData) {
        return this.post('/api/v1/blockchain/parameter/record', parameterData);
    }

    // 记录验证证明到区块链
    async recordVerificationProof(proofData) {
        return this.post('/api/v1/blockchain/verification/proof', proofData);
    }

    // 获取任务的区块链证据
    async getTaskEvidence(taskId) {
        return this.get(`/api/v1/blockchain/task/${taskId}/evidence`);
    }

    // 查询交易状态
    async getTransactionStatus(txHash) {
        return this.get(`/api/v1/blockchain/transaction/${txHash}/status`);
    }

    // 获取区块链统计信息
    async getBlockchainStats() {
        return this.get('/api/v1/blockchain/stats');
    }

    // ================================ 联邦训练相关API方法 ================================

    // 启动联邦训练（后端会根据模型初始参数进行模拟或真实训练）
    async startFederatedTraining(trainData) {
        return this.post('/api/v1/federated/train/start', trainData);
    }

    // 轮询获取训练进度
    async getFederatedProgress(taskId) {
        return this.get(`/api/v1/federated/train/${encodeURIComponent(taskId)}/progress`);
    }

    // 执行增强验证（结合区块链证据）
    async performEnhancedVerification(watermarkId, modelFile) {
        return this.uploadFile('/api/v1/verification/enhanced', modelFile, {
            watermark_id: watermarkId
        });
    }

    // ================================ 用户认证相关API方法 ================================

    // 用户注册
    async register(userData) {
        return this.post('/api/v1/auth/register', userData);
    }

    // 用户登录
    async login(credentials) {
        return this.post('/api/v1/auth/login', credentials);
    }

    // 验证JWT令牌
    async verifyToken(token) {
        return this.post('/api/v1/auth/verify-token', { token: token });
    }

    // 用户登出
    async logout() {
        return this.get('/api/v1/auth/logout');
    }

    // 更新用户信息
    async updateUser(userId, updateData) {
        return this.put(`/api/v1/users/${userId}`, updateData);
    }

    // 获取当前用户信息
    async getCurrentUser() {
        return this.get('/api/v1/auth/me');
    }
}

// 全局API实例
const fedIPRAPI = new FedIPRAPI();

// 错误处理类
class APIErrorHandler {
    static handle(error, context = '') {
        console.error(`API Error ${context}:`, error);
        
        let message = '系统错误，请稍后重试';
        
        if (error.message.includes('Failed to fetch')) {
            message = '无法连接到服务器，请检查网络连接';
        } else if (error.message.includes('请求超时')) {
            message = '请求超时，请稍后重试';
        } else if (error.message.includes('HTTP 400')) {
            message = '请求参数错误';
        } else if (error.message.includes('HTTP 401')) {
            message = '认证失败，请重新登录';
        } else if (error.message.includes('HTTP 403')) {
            message = '权限不足';
        } else if (error.message.includes('HTTP 404')) {
            message = '资源不存在';
        } else if (error.message.includes('HTTP 500')) {
            message = '服务器内部错误';
        } else if (error.message) {
            message = error.message;
        }

        return message;
    }
}

// 导出供其他模块使用
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { FedIPRAPI, APIErrorHandler };
}