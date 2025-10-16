import torch
import torchvision
import os
from PIL import Image
import numpy as np

# 创建简单的测试图片
os.makedirs('data/trigger/pics', exist_ok=True)

# 创建几个32x32的简单测试图片
for i in range(5):
    # 创建随机彩色图片
    img_array = np.random.randint(0, 255, (32, 32, 3), dtype=np.uint8)
    img = Image.fromarray(img_array)
    img.save(f'data/trigger/pics/test_img_{i}.png')

print('Created test images')