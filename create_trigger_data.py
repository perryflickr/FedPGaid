import torch
import torchvision
import os
from PIL import Image
import numpy as np

def create_trigger_dataset():
    # 创建CIFAR-10类别的目录结构
    base_path = 'data/trigger/cifar10'
    
    # CIFAR-10类别
    classes = ['class_0', 'class_1', 'class_2', 'class_3', 'class_4', 
               'class_5', 'class_6', 'class_7', 'class_8', 'class_9']
    
    for class_name in classes:
        class_dir = os.path.join(base_path, class_name)
        os.makedirs(class_dir, exist_ok=True)
        
        # 为每个类别创建几个示例图片
        for i in range(5):
            # 创建32x32的随机图片，模拟CIFAR-10
            img_array = np.random.randint(0, 255, (32, 32, 3), dtype=np.uint8)
            img = Image.fromarray(img_array)
            img.save(os.path.join(class_dir, f'trigger_{i}.png'))
    
    print('Created CIFAR-10 trigger dataset structure')

def create_cifar100_dataset():
    # 创建CIFAR-100类别的目录结构
    base_path = 'data/trigger/cifar100'
    
    # 创建一些CIFAR-100类别示例
    for class_id in range(10):  # 只创建前10个类别作为示例
        class_dir = os.path.join(base_path, f'class_{class_id}')
        os.makedirs(class_dir, exist_ok=True)
        
        # 为每个类别创建几个示例图片
        for i in range(3):
            img_array = np.random.randint(0, 255, (32, 32, 3), dtype=np.uint8)
            img = Image.fromarray(img_array)
            img.save(os.path.join(class_dir, f'trigger_{i}.png'))
    
    print('Created CIFAR-100 trigger dataset structure')

if __name__ == '__main__':
    create_trigger_dataset()
    create_cifar100_dataset()