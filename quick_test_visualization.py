#!/usr/bin/env python3
"""
简单的水印可视化测试脚本
"""
import requests
import json

def test_feature_watermark_visualization():
    """测试特征水印可视化"""
    base_url = "http://127.0.0.1:8000"
    
    # 获取现有水印列表
    print("📋 获取水印列表...")
    response = requests.get(f"{base_url}/api/v1/watermark/list?owner_id=summie0407")
    
    if response.status_code != 200:
        print(f"❌ 获取水印列表失败: {response.status_code}")
        return
    
    watermarks = response.json().get('watermarks', [])
    print(f"✅ 找到 {len(watermarks)} 个水印")
    
    # 寻找特征水印
    feature_watermarks = [wm for wm in watermarks if wm['watermark_type'] in ['feature', 'both']]
    
    if not feature_watermarks:
        print("❌ 没有找到特征水印")
        return
    
    # 测试第一个特征水印
    watermark = feature_watermarks[0]
    watermark_id = watermark['watermark_id']
    print(f"🎯 测试水印: {watermark_id} (类型: {watermark['watermark_type']})")
    
    # 请求可视化
    vis_data = {
        "watermark_id": watermark_id,
        "visualization_type": "feature"
    }
    
    print("🎨 请求特征水印可视化...")
    response = requests.post(f"{base_url}/api/v1/watermark/visualization", json=vis_data)
    
    if response.status_code == 200:
        result = response.json()
        print("✅ 可视化请求成功!")
        print(f"📁 文件路径: {result.get('file_path', 'N/A')}")
        
        if result.get('feature_data'):
            feature_data = result['feature_data']
            bit_pattern_len = len(feature_data.get('bit_pattern', []))
            embedding_matrix = feature_data.get('embedding_matrix', [])
            matrix_shape = f"{len(embedding_matrix)}x{len(embedding_matrix[0]) if embedding_matrix else 0}"
            print(f"📊 特征数据: bit_pattern长度={bit_pattern_len}, embedding_matrix维度={matrix_shape}")
            print("🎉 特征水印可视化生成成功!")
        else:
            print("⚠️ 响应中没有feature_data")
    else:
        print(f"❌ 可视化请求失败: {response.status_code}")
        try:
            error_detail = response.json()
            print(f"错误详情: {error_detail}")
        except:
            print(f"错误文本: {response.text}")

if __name__ == "__main__":
    print("🚀 开始测试特征水印可视化...")
    test_feature_watermark_visualization()
    print("🏁 测试完成!")