#!/usr/bin/env python3
"""
查询数据库中的水印配置信息
"""
import sys
import os

# 添加项目路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config.database import get_db_connection

def query_watermark_configs():
    """查询最近创建的水印配置"""
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        
        # 查询最新创建的水印配置
        query = '''
            SELECT watermark_id, watermark_type, feature_num_bits, bit_position_seed, 
                   embedding_amplitude, embedding_layers, creation_timestamp,
                   backdoor_sampling_strategy, trigger_strategy, num_samples, 
                   noise_intensity, trigger_size
            FROM watermarks 
            ORDER BY creation_timestamp DESC 
            LIMIT 5
        '''
        
        cur.execute(query)
        results = cur.fetchall()
        
        print('🔍 数据库中最近创建的水印配置:')
        print('=' * 100)
        
        if not results:
            print('❌ 数据库中没有找到任何水印记录')
            return
        
        for i, row in enumerate(results, 1):
            print(f'\n📋 水印记录 #{i}:')
            print(f'   🆔 水印ID: {row[0]}')
            print(f'   🔧 类型: {row[1]}')
            print(f'   📏 特征位数: {row[2]}')
            print(f'   🎲 位置种子: {row[3]}')
            print(f'   📊 嵌入幅度: {row[4]}')
            print(f'   🏗️ 嵌入层: {row[5]}')
            print(f'   ⏰ 创建时间: {row[6]}')
            print(f'   🎯 后门采样策略: {row[7]}')
            print(f'   🔥 触发策略: {row[8]}')
            print(f'   🔢 样本数量: {row[9]}')
            print(f'   📈 噪声强度: {row[10]}')
            print(f'   📐 触发尺寸: {row[11]}')
            print('-' * 100)
        
        # 特别检查最新的特征水印
        feature_watermarks = [row for row in results if row[1] in ['feature', 'both']]
        if feature_watermarks:
            latest_feature = feature_watermarks[0]
            print(f'\n🎯 最新特征水印分析:')
            print(f'   水印ID: {latest_feature[0]}')
            print(f'   配置的位数: {latest_feature[2]}')
            
            if latest_feature[2] == 20:
                print(f'   ⚠️  警告: 位数为默认值20，可能没有正确保存用户配置!')
            elif latest_feature[2] is None:
                print(f'   ❌ 错误: 位数为NULL，配置保存失败!')
            else:
                print(f'   ✅ 位数配置正常: {latest_feature[2]}位')
        
        cur.close()
        conn.close()
        
    except Exception as e:
        print(f'❌ 查询数据库失败: {str(e)}')

def query_specific_watermark(watermark_id):
    """查询特定水印的详细配置"""
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        
        query = '''
            SELECT * FROM watermarks WHERE watermark_id = %s
        '''
        
        cur.execute(query, (watermark_id,))
        result = cur.fetchone()
        
        if result:
            print(f'\n🔍 水印 {watermark_id} 的详细配置:')
            print('=' * 80)
            print(f'ID: {result[1]}')
            print(f'Owner: {result[2]}')
            print(f'Model: {result[3]}')
            print(f'类型: {result[4]}')
            print(f'架构: {result[5]}')
            print(f'特征位数: {result[6]}')
            print(f'位置种子: {result[7]}')
            print(f'嵌入幅度: {result[8]}')
            print(f'嵌入层: {result[9]}')
            print(f'后门采样策略: {result[10]}')
            print(f'触发策略: {result[11]}')
            print(f'样本数量: {result[12]}')
            print(f'噪声强度: {result[13]}')
            print(f'触发尺寸: {result[14]}')
            print(f'创建时间: {result[17]}')
        else:
            print(f'❌ 未找到水印ID: {watermark_id}')
        
        cur.close()
        conn.close()
        
    except Exception as e:
        print(f'❌ 查询特定水印失败: {str(e)}')

if __name__ == "__main__":
    print("🗄️  水印配置数据库查询工具")
    print("=" * 100)
    
    # 查询最近的水印配置
    query_watermark_configs()
    
    # 如果需要查询特定水印，可以取消注释下面的行
    # watermark_id = "69e644e34914fe9b"  # 替换为实际的水印ID
    # query_specific_watermark(watermark_id)