#!/usr/bin/env python3
"""
Mermaid ER图 PNG 导出工具
使用 mermaid-cli 将 ER 图导出为 PNG 格式
"""

import os
import subprocess
import sys
from pathlib import Path

def check_mermaid_cli():
    """检查是否安装了 mermaid-cli"""
    try:
        result = subprocess.run(['mmdc', '--version'], 
                              capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            print(f"✓ Mermaid CLI 已安装: {result.stdout.strip()}")
            return True
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass
    
    print("✗ Mermaid CLI 未安装")
    return False

def install_mermaid_cli():
    """安装 mermaid-cli"""
    print("正在安装 Mermaid CLI...")
    try:
        # 检查 npm 是否可用
        subprocess.run(['npm', '--version'], capture_output=True, check=True)
        
        # 安装 mermaid-cli
        result = subprocess.run([
            'npm', 'install', '-g', '@mermaid-js/mermaid-cli'
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            print("✓ Mermaid CLI 安装成功")
            return True
        else:
            print(f"✗ 安装失败: {result.stderr}")
            return False
            
    except subprocess.CalledProcessError:
        print("✗ npm 未安装，请先安装 Node.js 和 npm")
        return False

def extract_mermaid_diagram(md_file_path):
    """从 Markdown 文件中提取 Mermaid 图表"""
    try:
        with open(md_file_path, 'r', encoding='utf-8') as file:
            content = file.read()
        
        # 查找 mermaid 代码块
        start_marker = '```mermaid'
        end_marker = '```'
        
        start_index = content.find(start_marker)
        if start_index == -1:
            print("✗ 未找到 Mermaid 图表")
            return None
        
        start_index += len(start_marker)
        end_index = content.find(end_marker, start_index)
        
        if end_index == -1:
            print("✗ Mermaid 图表格式不完整")
            return None
        
        diagram = content[start_index:end_index].strip()
        print("✓ 成功提取 Mermaid 图表")
        return diagram
        
    except Exception as e:
        print(f"✗ 读取文件失败: {e}")
        return None

def export_to_png(diagram, output_path):
    """将 Mermaid 图表导出为 PNG"""
    try:
        # 创建临时 .mmd 文件
        temp_mmd = Path(output_path).parent / "temp_erd.mmd"
        
        with open(temp_mmd, 'w', encoding='utf-8') as file:
            file.write(diagram)
        
        # 使用 mmdc 导出 PNG
        cmd = [
            'mmdc',
            '-i', str(temp_mmd),
            '-o', str(output_path),
            '-w', '1200',  # 宽度
            '-H', '800',   # 高度
            '--backgroundColor', 'white'
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        # 清理临时文件
        temp_mmd.unlink(missing_ok=True)
        
        if result.returncode == 0:
            print(f"✓ PNG 导出成功: {output_path}")
            return True
        else:
            print(f"✗ 导出失败: {result.stderr}")
            return False
            
    except Exception as e:
        print(f"✗ 导出过程出错: {e}")
        return False

def main():
    """主函数"""
    docs_dir = Path(__file__).parent / "docs"
    md_file = docs_dir / "database_erd.md"
    png_file = docs_dir / "database_erd.png"
    
    print("=== FedIPR ER 图 PNG 导出工具 ===\n")
    
    # 检查输入文件
    if not md_file.exists():
        print(f"✗ 文件不存在: {md_file}")
        return False
    
    # 检查或安装 mermaid-cli
    if not check_mermaid_cli():
        print("\n是否要安装 Mermaid CLI? (需要 Node.js)")
        choice = input("输入 y/n: ").lower().strip()
        if choice == 'y':
            if not install_mermaid_cli():
                print("\n手动安装命令:")
                print("npm install -g @mermaid-js/mermaid-cli")
                return False
        else:
            print("\n手动安装命令:")
            print("1. 安装 Node.js: https://nodejs.org/")
            print("2. 安装 Mermaid CLI: npm install -g @mermaid-js/mermaid-cli")
            return False
    
    # 提取并导出图表
    diagram = extract_mermaid_diagram(md_file)
    if not diagram:
        return False
    
    success = export_to_png(diagram, png_file)
    
    if success:
        print(f"\n🎉 导出完成!")
        print(f"📁 文件位置: {png_file.resolve()}")
        print(f"📄 文档位置: {md_file.resolve()}")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)