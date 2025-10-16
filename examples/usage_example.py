"""
FedIPR系统使用示例
"""
import requests
import json
import time
from typing import Dict, Any


class FedIPRClient:
    """FedIPR系统客户端"""
    
    def __init__(self, base_url: str = "http://localhost:8001"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api/v1"
    
    def create_watermark(self, owner_id: str, model_id: str, 
                        model_architecture: str = "alexnet") -> Dict[str, Any]:
        """创建水印"""
        payload = {
            "owner_id": owner_id,
            "model_id": model_id,
            "model_architecture": model_architecture,
            "config": {
                "num_bits": 20,
                "weight_type": "gamma",
                "loss_type": "sign",
                "loss_alpha": 0.2
            }
        }
        
        response = requests.post(f"{self.api_url}/watermark/create", json=payload)
        response.raise_for_status()
        return response.json()
    
    def verify_ownership(self, model_path: str, watermark_data: Dict[str, Any], 
                        owner_credentials: Dict[str, Any]) -> Dict[str, Any]:
        """验证所有权"""
        payload = {
            "model_path": model_path,
            "watermark_data": watermark_data,
            "owner_credentials": owner_credentials
        }
        
        response = requests.post(f"{self.api_url}/verification/verify", json=payload)
        response.raise_for_status()
        return response.json()
    
    def get_verification_history(self) -> Dict[str, Any]:
        """获取验证历史"""
        response = requests.get(f"{self.api_url}/verification/history")
        response.raise_for_status()
        return response.json()
    
    def get_system_stats(self) -> Dict[str, Any]:
        """获取系统统计"""
        response = requests.get(f"{self.api_url}/stats")
        response.raise_for_status()
        return response.json()


def main():
    """主函数 - 演示系统使用"""
    print("FedIPR系统使用示例")
    print("=" * 50)
    
    # 创建客户端
    client = FedIPRClient()
    
    try:
        # 1. 创建水印
        print("1. 创建水印...")
        watermark_data = client.create_watermark(
            owner_id="research_lab_a",
            model_id="alexnet_cifar10_v1",
            model_architecture="alexnet"
        )
        print(f"✅ 水印创建成功: {watermark_data['watermark_id']}")
        print()
        
        # 2. 验证所有权
        print("2. 验证模型所有权...")
        verification_result = client.verify_ownership(
            model_path="/path/to/model.pth",
            watermark_data=watermark_data,
            owner_credentials={
                "owner_id": "research_lab_a",
                "public_key": "test_public_key"
            }
        )
        print(f"✅ 验证结果: {verification_result['status']}")
        print(f"   置信度: {verification_result['confidence']:.3f}")
        print()
        
        # 3. 获取验证历史
        print("3. 获取验证历史...")
        history = client.get_verification_history()
        print(f"✅ 验证历史: {history['total_count']} 条记录")
        print()
        
        # 4. 获取系统统计
        print("4. 获取系统统计...")
        stats = client.get_system_stats()
        print(f"✅ 系统统计:")
        print(f"   总模型数: {stats['total_models']}")
        print(f"   总所有者数: {stats['total_owners']}")
        print(f"   总验证次数: {stats['total_verifications']}")
        print(f"   成功验证次数: {stats['successful_verifications']}")
        print()
        
        print("🎉 示例执行完成！")
        
    except requests.exceptions.RequestException as e:
        print(f"❌ 请求失败: {e}")
    except Exception as e:
        print(f"❌ 执行失败: {e}")


def demonstrate_watermark_workflow():
    """演示完整的水印工作流程"""
    print("\n水印工作流程演示")
    print("=" * 50)
    
    client = FedIPRClient()
    
    # 步骤1: 模型所有者注册
    print("步骤1: 模型所有者注册")
    owner_id = "university_research_lab"
    model_id = "federated_learning_model_v2"
    print(f"所有者ID: {owner_id}")
    print(f"模型ID: {model_id}")
    print()
    
    # 步骤2: 创建水印
    print("步骤2: 创建水印")
    watermark_data = client.create_watermark(
        owner_id=owner_id,
        model_id=model_id,
        model_architecture="resnet"
    )
    print(f"水印ID: {watermark_data['watermark_id']}")
    print(f"数字签名: {watermark_data['digital_signature'][:20]}...")
    print()
    
    # 步骤3: 水印嵌入（模拟）
    print("步骤3: 水印嵌入到模型")
    print("在实际应用中，这里会将水印嵌入到模型参数中")
    print("使用PassportPrivateBlock在模型层中嵌入数字签名")
    print()
    
    # 步骤4: 所有权验证
    print("步骤4: 验证模型所有权")
    verification_result = client.verify_ownership(
        model_path="/models/federated_learning_model_v2.pth",
        watermark_data=watermark_data,
        owner_credentials={
            "owner_id": owner_id,
            "public_key": "university_public_key_123"
        }
    )
    
    print(f"验证状态: {verification_result['status']}")
    print(f"置信度: {verification_result['confidence']:.3f}")
    print(f"验证时间: {verification_result['timestamp']}")
    
    if verification_result['status'] == 'valid':
        print("✅ 模型所有权验证成功！")
    elif verification_result['status'] == 'suspicious':
        print("⚠️ 模型所有权验证可疑，需要进一步检查")
    else:
        print("❌ 模型所有权验证失败")
    
    print()
    
    # 步骤5: 证据链展示
    print("步骤5: 证据链信息")
    evidence = verification_result.get('evidence', {})
    print(f"模型哈希: {evidence.get('model_hash', 'N/A')}")
    print(f"水印版本: {evidence.get('watermark_version', 'N/A')}")
    print(f"验证方法: {evidence.get('verification_method', 'N/A')}")
    print(f"提取层数: {len(evidence.get('extracted_layers', []))}")
    print()
    
    print("🎯 水印工作流程演示完成！")


if __name__ == "__main__":
    # 运行基本示例
    main()
    
    # 运行工作流程演示
    demonstrate_watermark_workflow()

