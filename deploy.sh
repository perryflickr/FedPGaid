#!/bin/bash

# FedIPR系统部署脚本

set -e

echo "🚀 FedIPR系统部署脚本"
echo "========================"

# 检查Docker是否安装
if ! command -v docker &> /dev/null; then
    echo "❌ Docker未安装，请先安装Docker"
    exit 1
fi

# 检查Docker Compose是否安装
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose未安装，请先安装Docker Compose"
    exit 1
fi

# 创建必要的目录
echo "📁 创建必要的目录..."
mkdir -p data models logs monitoring/grafana/dashboards monitoring/grafana/datasources

# 设置权限
echo "🔐 设置目录权限..."
chmod -R 755 data models logs monitoring

# 构建和启动服务
echo "🏗️ 构建和启动服务..."
docker-compose down --remove-orphans
docker-compose build --no-cache
docker-compose up -d

# 等待服务启动
echo "⏳ 等待服务启动..."
sleep 30

# 检查服务状态
echo "🔍 检查服务状态..."
docker-compose ps

# 检查API健康状态
echo "🏥 检查API健康状态..."
for i in {1..10}; do
    if curl -f http://localhost:8001/api/v1/health > /dev/null 2>&1; then
        echo "✅ API服务运行正常"
        break
    else
        echo "⏳ 等待API服务启动... ($i/10)"
        sleep 10
    fi
done

# 显示服务信息
echo ""
echo "🎉 部署完成！"
echo "========================"
echo "📊 服务访问地址："
echo "  - API服务: http://localhost:8001"
echo "  - API文档: http://localhost:8001/docs"
echo "  - Prometheus: http://localhost:9090"
echo "  - Grafana: http://localhost:3000 (admin/admin)"
echo ""
echo "🔧 管理命令："
echo "  - 查看日志: docker-compose logs -f"
echo "  - 停止服务: docker-compose down"
echo "  - 重启服务: docker-compose restart"
echo "  - 更新服务: docker-compose pull && docker-compose up -d"
echo ""
echo "📋 测试命令："
echo "  - 运行测试: python test_system.py"
echo "  - 健康检查: curl http://localhost:8001/api/v1/health"
echo ""

# 运行基本测试
echo "🧪 运行基本测试..."
if command -v python3 &> /dev/null; then
    python3 test_system.py
else
    echo "⚠️ Python3未安装，跳过测试"
fi

echo "✅ 部署脚本执行完成！"

