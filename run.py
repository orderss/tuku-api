#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
随机图片API系统启动脚本（稳定版）
"""

import os
import sys
from app import app, db

def create_directories():
    """创建必要的目录"""
    directories = [
        'images',
        'thumbnails', 
        'watermarks',
        'temp',
        'data',
        'images/jk',
        'images/lolita',
        'images/sweet',
        'images/anime',
        'images/landscape',
        'images/portrait',
        'images/art',
        'images/cute',
        'images/elegant',
        'images/vintage',
        'images/modern',
        'images/fantasy',
        'images/douyin',
        'images/xiaohongshu',
        'thumbnails/jk',
        'thumbnails/lolita',
        'thumbnails/sweet',
        'thumbnails/anime',
        'thumbnails/landscape',
        'thumbnails/portrait',
        'thumbnails/art',
        'thumbnails/cute',
        'thumbnails/elegant',
        'thumbnails/vintage',
        'thumbnails/modern',
        'thumbnails/fantasy',
        'thumbnails/douyin'
    ]
    
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        print(f"✓ 创建目录: {directory}")

def init_database():
    """初始化数据库"""
    with app.app_context():
        db.create_all()
        print("✓ 数据库初始化完成")

def main():
    """主函数"""
    print("🚀 启动随机图片API系统...")
    print("=" * 50)
    
    # 创建目录
    print("📁 创建必要目录...")
    create_directories()
    
    # 初始化数据库
    print("\n💾 初始化数据库...")
    init_database()
    
    print("\n🌟 系统启动成功！")
    print("=" * 50)
    print("📍 访问地址:")
    print("   本地: http://localhost:5000")
    print("   内网: http://127.0.0.1:5000")
    print("   公网: 取决于你的转发链接（如 VSCode 或 ngrok）")
    print("=" * 50)

    # 启动 Flask 应用（禁用自动重启，防止 SystemExit 3）
    try:
        app.run(
            host='0.0.0.0',   # 所有网卡可访问
            port=5000,
            debug=True,       # 开启调试信息
            use_reloader=False,  # ❗关闭自动重载，防止退出
            threaded=True
        )
    except KeyboardInterrupt:
        print("\n👋 系统已停止")
    except Exception as e:
        print(f"\n❌ 启动失败: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
