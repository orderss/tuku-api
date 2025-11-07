#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
随机图片API系统配置文件
"""

import os
from datetime import timedelta

class Config:
    """基础配置"""
    
    # 应用配置
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'your-secret-key-change-in-production'
    
    # 数据库配置
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///image_api.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_timeout': 20,
        'pool_recycle': -1,
        'pool_pre_ping': True
    }
    
    # 文件上传配置
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB
    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER') or 'images'
    THUMBNAIL_FOLDER = os.environ.get('THUMBNAIL_FOLDER') or 'thumbnails'
    WATERMARK_FOLDER = os.environ.get('WATERMARK_FOLDER') or 'watermarks'
    TEMP_FOLDER = os.environ.get('TEMP_FOLDER') or 'temp'
    
    # 允许的文件扩展名
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp'}
    
    # 缩略图尺寸配置
    THUMBNAIL_SIZES = {
        'small': (150, 150),
        'medium': (300, 300),
        'large': (600, 600)
    }
    
    # 图片分类配置
    CATEGORIES = {
        'jk': 'JK制服',
        'lolita': '洛丽塔',
        'sweet': '甜妹',
        'anime': '二次元',
        'landscape': '风景',
        'portrait': '人像',
        'art': '艺术',
        'cute': '可爱',
        'elegant': '优雅',
        'vintage': '复古',
        'modern': '现代',
        'fantasy': '幻想'
    }
    
    # 线程池配置
    THREAD_POOL_MAX_WORKERS = int(os.environ.get('THREAD_POOL_MAX_WORKERS') or 4)
    
    # 缓存配置
    CACHE_TYPE = os.environ.get('CACHE_TYPE') or 'simple'
    CACHE_DEFAULT_TIMEOUT = int(os.environ.get('CACHE_DEFAULT_TIMEOUT') or 300)
    
    # Redis配置（如果使用Redis缓存）
    REDIS_URL = os.environ.get('REDIS_URL') or 'redis://localhost:6379/0'
    
    # 频率限制配置
    RATELIMIT_STORAGE_URL = os.environ.get('REDIS_URL') or 'memory://'
    RATELIMIT_DEFAULT = "1000 per hour"
    RATELIMIT_HEADERS_ENABLED = True
    
    # API配置
    API_TITLE = "随机图片API系统"
    API_VERSION = "1.0.0"
    API_DESCRIPTION = "一个功能强大的图片管理和API服务系统"
    
    # 分页配置
    DEFAULT_PAGE_SIZE = 20
    MAX_PAGE_SIZE = 100
    
    # 图片处理配置
    DEFAULT_THUMBNAIL_QUALITY = 85
    DEFAULT_WATERMARK_OPACITY = 0.5
    DEFAULT_WATERMARK_POSITION = 'bottom-right'
    
    # 安全配置
    CORS_ORIGINS = os.environ.get('CORS_ORIGINS', '*').split(',')
    
    # 日志配置
    LOG_LEVEL = os.environ.get('LOG_LEVEL') or 'INFO'
    LOG_FILE = os.environ.get('LOG_FILE') or 'app.log'

class DevelopmentConfig(Config):
    """开发环境配置"""
    DEBUG = True
    TESTING = False

class ProductionConfig(Config):
    """生产环境配置"""
    DEBUG = False
    TESTING = False
    
    # 生产环境安全配置
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # 更严格的CORS配置
    CORS_ORIGINS = os.environ.get('CORS_ORIGINS', 'https://yourdomain.com').split(',')

class TestingConfig(Config):
    """测试环境配置"""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    WTF_CSRF_ENABLED = False

# 配置映射
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}
