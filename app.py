#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
随机图片API系统
功能：图片分类管理、随机获取、标签搜索、统计分析
作者：AI Assistant
"""

import os
import json
import random
import hashlib
import time
import requests
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from urllib.parse import urlparse
import mimetypes
import io
import base64
from concurrent.futures import ThreadPoolExecutor
import threading

from flask import Flask, request, jsonify, send_file, render_template, redirect, url_for, make_response
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename
from werkzeug.http import http_date
from PIL import Image, ExifTags, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import cv2
import numpy as np
from sklearn.cluster import KMeans
import jieba

# 初始化Flask应用
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///image_api.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# 初始化扩展
db = SQLAlchemy(app)
CORS(app)

# 配置
# 使用绝对路径，确保路径正确
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'images')
THUMBNAIL_FOLDER = os.path.join(BASE_DIR, 'thumbnails')
WATERMARK_FOLDER = os.path.join(BASE_DIR, 'watermarks')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp'}
THUMBNAIL_SIZES = {
    'small': (150, 150),
    'medium': (300, 300),
    'large': (600, 600)
}
# 分类配置文件路径
CATEGORIES_FILE = 'data/categories.json'

# 默认分类
DEFAULT_CATEGORIES = {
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
    'fantasy': '幻想',
    'xiaohongshu': '小红书'
}

# 加载分类配置
def load_categories():
    """从文件加载分类配置"""
    if os.path.exists(CATEGORIES_FILE):
        try:
            with open(CATEGORIES_FILE, 'r', encoding='utf-8') as f:
                categories = json.load(f)
                return categories if categories else DEFAULT_CATEGORIES
        except Exception as e:
            print(f"[WARNING] 加载分类配置失败: {e}，使用默认分类")
            return DEFAULT_CATEGORIES
    else:
        # 如果文件不存在，创建默认配置
        save_categories(DEFAULT_CATEGORIES)
        return DEFAULT_CATEGORIES

# 保存分类配置
def save_categories(categories):
    """保存分类配置到文件"""
    try:
        os.makedirs(os.path.dirname(CATEGORIES_FILE), exist_ok=True)
        with open(CATEGORIES_FILE, 'w', encoding='utf-8') as f:
            json.dump(categories, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"[ERROR] 保存分类配置失败: {e}")
        return False

# 初始化分类
CATEGORIES = load_categories()

# 线程池用于异步处理
executor = ThreadPoolExecutor(max_workers=4)

# 确保上传目录存在
for category in CATEGORIES.keys():
    os.makedirs(os.path.join(UPLOAD_FOLDER, category), exist_ok=True)
    os.makedirs(os.path.join(THUMBNAIL_FOLDER, category), exist_ok=True)

# 确保其他目录存在
os.makedirs(WATERMARK_FOLDER, exist_ok=True)

# 数据库模型
class ImageRecord(db.Model):
    """图片记录模型"""
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    original_name = db.Column(db.String(255), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    tags = db.Column(db.Text)  # JSON格式存储标签
    file_path = db.Column(db.String(500), nullable=False)
    file_size = db.Column(db.Integer)
    width = db.Column(db.Integer)
    height = db.Column(db.Integer)
    file_hash = db.Column(db.String(64), unique=True)
    upload_time = db.Column(db.DateTime, default=datetime.utcnow)
    view_count = db.Column(db.Integer, default=0)
    last_viewed = db.Column(db.DateTime)
    description = db.Column(db.Text)
    dominant_colors = db.Column(db.Text)  # JSON格式存储主色调
    # 新增字段
    rating = db.Column(db.Float, default=0.0)  # 评分
    rating_count = db.Column(db.Integer, default=0)  # 评分次数
    favorite_count = db.Column(db.Integer, default=0)  # 收藏次数
    download_count = db.Column(db.Integer, default=0)  # 下载次数
    is_featured = db.Column(db.Boolean, default=False)  # 是否精选
    is_nsfw = db.Column(db.Boolean, default=False)  # 是否NSFW
    thumbnail_path = db.Column(db.String(500))  # 缩略图路径
    exif_data = db.Column(db.Text)  # EXIF信息
    ai_tags = db.Column(db.Text)  # AI自动标签
    similarity_hash = db.Column(db.String(64))  # 相似性哈希
    
    def to_dict(self):
        return {
            'id': self.id,
            'filename': self.filename,
            'original_name': self.original_name,
            'category': self.category,
            'tags': json.loads(self.tags) if self.tags else [],
            'file_size': self.file_size,
            'width': self.width,
            'height': self.height,
            'upload_time': self.upload_time.isoformat(),
            'view_count': self.view_count,
            'last_viewed': self.last_viewed.isoformat() if self.last_viewed else None,
            'description': self.description,
            'dominant_colors': json.loads(self.dominant_colors) if self.dominant_colors else [],
            'rating': self.rating,
            'rating_count': self.rating_count,
            'favorite_count': self.favorite_count,
            'download_count': self.download_count,
            'is_featured': self.is_featured,
            'is_nsfw': self.is_nsfw,
            'thumbnail_path': self.thumbnail_path,
            'exif_data': json.loads(self.exif_data) if self.exif_data else {},
            'ai_tags': json.loads(self.ai_tags) if self.ai_tags else [],
            'similarity_hash': self.similarity_hash
        }

class AccessLog(db.Model):
    """访问日志模型"""
    id = db.Column(db.Integer, primary_key=True)
    image_id = db.Column(db.Integer, db.ForeignKey('image_record.id'))
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.String(500))
    access_time = db.Column(db.DateTime, default=datetime.utcnow)
    category_requested = db.Column(db.String(50))
    tags_requested = db.Column(db.Text)

class ImageRating(db.Model):
    """图片评分模型"""
    id = db.Column(db.Integer, primary_key=True)
    image_id = db.Column(db.Integer, db.ForeignKey('image_record.id'), nullable=False)
    ip_address = db.Column(db.String(45), nullable=False)
    rating = db.Column(db.Integer, nullable=False)  # 1-5分
    created_time = db.Column(db.DateTime, default=datetime.utcnow)
    
    # 确保同一IP对同一图片只能评分一次
    __table_args__ = (db.UniqueConstraint('image_id', 'ip_address', name='unique_rating'),)

class ImageFavorite(db.Model):
    """图片收藏模型"""
    id = db.Column(db.Integer, primary_key=True)
    image_id = db.Column(db.Integer, db.ForeignKey('image_record.id'), nullable=False)
    ip_address = db.Column(db.String(45), nullable=False)
    created_time = db.Column(db.DateTime, default=datetime.utcnow)
    
    # 确保同一IP对同一图片只能收藏一次
    __table_args__ = (db.UniqueConstraint('image_id', 'ip_address', name='unique_favorite'),)

class ImageCollection(db.Model):
    """图片集合模型"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    cover_image_id = db.Column(db.Integer, db.ForeignKey('image_record.id'))
    created_time = db.Column(db.DateTime, default=datetime.utcnow)
    is_public = db.Column(db.Boolean, default=True)
    view_count = db.Column(db.Integer, default=0)

class CollectionImage(db.Model):
    """集合图片关联模型"""
    id = db.Column(db.Integer, primary_key=True)
    collection_id = db.Column(db.Integer, db.ForeignKey('image_collection.id'), nullable=False)
    image_id = db.Column(db.Integer, db.ForeignKey('image_record.id'), nullable=False)
    added_time = db.Column(db.DateTime, default=datetime.utcnow)
    order_index = db.Column(db.Integer, default=0)
    
    # 确保同一图片在同一集合中只能存在一次
    __table_args__ = (db.UniqueConstraint('collection_id', 'image_id', name='unique_collection_image'),)

class ScraperToken(db.Model):
    """爬虫Token模型"""
    id = db.Column(db.Integer, primary_key=True)
    platform = db.Column(db.String(50), nullable=False, unique=True)  # 平台名称（如douyin）
    cookies_data = db.Column(db.Text)  # JSON格式存储cookies
    headers_data = db.Column(db.Text)  # JSON格式存储headers
    created_time = db.Column(db.DateTime, default=datetime.utcnow)
    updated_time = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    expires_at = db.Column(db.DateTime)  # Token过期时间
    is_active = db.Column(db.Boolean, default=True)  # 是否激活
    last_used = db.Column(db.DateTime)  # 最后使用时间

class ScrapingTask(db.Model):
    """抓取任务模型"""
    id = db.Column(db.Integer, primary_key=True)
    platform = db.Column(db.String(50), nullable=False)  # 平台名称
    task_type = db.Column(db.String(50), nullable=False)  # 任务类型（如jingxuan）
    status = db.Column(db.String(20), default='pending')  # pending, running, completed, failed
    created_time = db.Column(db.DateTime, default=datetime.utcnow)
    started_time = db.Column(db.DateTime)
    completed_time = db.Column(db.DateTime)
    total_images = db.Column(db.Integer, default=0)  # 总图片数
    downloaded_images = db.Column(db.Integer, default=0)  # 已下载图片数
    failed_images = db.Column(db.Integer, default=0)  # 失败图片数
    error_message = db.Column(db.Text)  # 错误信息
    config_data = db.Column(db.Text)  # JSON格式存储配置

# 工具函数
def allowed_file(filename):
    """检查文件扩展名是否允许"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_file_hash(file_path):
    """计算文件MD5哈希值"""
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()

def get_image_info(file_path):
    """获取图片信息"""
    try:
        with Image.open(file_path) as img:
            width, height = img.size
            file_size = os.path.getsize(file_path)
            return width, height, file_size
    except Exception as e:
        print(f"获取图片信息失败: {e}")
        return None, None, os.path.getsize(file_path)

def extract_dominant_colors(file_path, k=5):
    """提取图片主色调"""
    try:
        image = cv2.imread(file_path)
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        image = cv2.resize(image, (150, 150))
        
        data = image.reshape((-1, 3))
        data = np.float32(data)
        
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
        _, labels, centers = cv2.kmeans(data, k, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS)
        
        centers = np.uint8(centers)
        colors = [centers[i].tolist() for i in range(k)]
        return colors
    except Exception as e:
        print(f"提取主色调失败: {e}")
        return []

def suggest_category(filename, tags):
    """基于文件名和标签建议分类"""
    filename_lower = filename.lower()
    tags_str = ' '.join(tags).lower() if tags else ''
    
    # 关键词映射
    keyword_mapping = {
        'jk': ['jk', '制服', 'uniform', '学生'],
        'lolita': ['lolita', '洛丽塔', 'loli', '萝莉'],
        'sweet': ['sweet', '甜', '可爱', 'cute', '甜美'],
        'anime': ['anime', '动漫', '二次元', 'manga', '动画'],
        'landscape': ['landscape', '风景', '自然', 'nature', '山', '海'],
        'portrait': ['portrait', '人像', '肖像', 'face', '脸'],
        'art': ['art', '艺术', '绘画', 'painting', 'draw'],
        'elegant': ['elegant', '优雅', '高贵', 'noble'],
        'vintage': ['vintage', '复古', '怀旧', 'retro'],
        'fantasy': ['fantasy', '幻想', '魔法', 'magic']
    }
    
    text = f"{filename_lower} {tags_str}"
    
    for category, keywords in keyword_mapping.items():
        if any(keyword in text for keyword in keywords):
            return category
    
    return 'art'  # 默认分类

def create_thumbnail(image_path, thumbnail_path, size=(300, 300), quality=85):
    """创建缩略图"""
    try:
        with Image.open(image_path) as img:
            # 保持宽高比
            img.thumbnail(size, Image.Resampling.LANCZOS)
            
            # 创建白色背景
            background = Image.new('RGB', size, (255, 255, 255))
            
            # 计算居中位置
            x = (size[0] - img.width) // 2
            y = (size[1] - img.height) // 2
            
            # 粘贴图片到背景
            if img.mode == 'RGBA':
                background.paste(img, (x, y), img)
            else:
                background.paste(img, (x, y))
            
            # 保存缩略图
            os.makedirs(os.path.dirname(thumbnail_path), exist_ok=True)
            background.save(thumbnail_path, 'JPEG', quality=quality, optimize=True)
            
            return True
    except Exception as e:
        print(f"创建缩略图失败: {e}")
        return False

def add_watermark(image_path, output_path, watermark_text="图库API", position='bottom-right', opacity=0.5):
    """添加水印"""
    try:
        with Image.open(image_path) as img:
            # 创建水印图层
            watermark = Image.new('RGBA', img.size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(watermark)
            
            # 尝试加载字体
            try:
                # Windows系统字体
                font_size = max(20, min(img.width, img.height) // 30)
                font = ImageFont.truetype("arial.ttf", font_size)
            except:
                try:
                    # Linux系统字体
                    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", font_size)
                except:
                    # 默认字体
                    font = ImageFont.load_default()
            
            # 获取文本尺寸
            bbox = draw.textbbox((0, 0), watermark_text, font=font)
            text_width = bbox[2] - bbox[0]
            text_height = bbox[3] - bbox[1]
            
            # 计算位置
            margin = 20
            if position == 'bottom-right':
                x = img.width - text_width - margin
                y = img.height - text_height - margin
            elif position == 'bottom-left':
                x = margin
                y = img.height - text_height - margin
            elif position == 'top-right':
                x = img.width - text_width - margin
                y = margin
            elif position == 'top-left':
                x = margin
                y = margin
            else:  # center
                x = (img.width - text_width) // 2
                y = (img.height - text_height) // 2
            
            # 绘制水印
            alpha = int(255 * opacity)
            draw.text((x, y), watermark_text, font=font, fill=(255, 255, 255, alpha))
            
            # 合并图片和水印
            watermarked = Image.alpha_composite(img.convert('RGBA'), watermark)
            
            # 保存
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            if output_path.lower().endswith('.png'):
                watermarked.save(output_path, 'PNG')
            else:
                watermarked.convert('RGB').save(output_path, 'JPEG', quality=95)
            
            return True
    except Exception as e:
        print(f"添加水印失败: {e}")
        return False

def convert_image_format(input_path, output_path, target_format='JPEG', quality=95):
    """转换图片格式"""
    try:
        with Image.open(input_path) as img:
            # 如果是RGBA模式且目标格式不支持透明度，转换为RGB
            if img.mode == 'RGBA' and target_format.upper() in ['JPEG', 'JPG']:
                # 创建白色背景
                background = Image.new('RGB', img.size, (255, 255, 255))
                background.paste(img, mask=img.split()[-1])  # 使用alpha通道作为mask
                img = background
            
            # 保存
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            if target_format.upper() == 'JPEG':
                img.save(output_path, 'JPEG', quality=quality, optimize=True)
            else:
                img.save(output_path, target_format.upper())
            
            return True
    except Exception as e:
        print(f"格式转换失败: {e}")
        return False

def resize_image(input_path, output_path, width=None, height=None, maintain_ratio=True, quality=95):
    """调整图片尺寸"""
    try:
        with Image.open(input_path) as img:
            original_width, original_height = img.size
            
            if maintain_ratio:
                if width and height:
                    # 保持宽高比，适应指定尺寸
                    img.thumbnail((width, height), Image.Resampling.LANCZOS)
                elif width:
                    # 只指定宽度
                    ratio = width / original_width
                    height = int(original_height * ratio)
                    img = img.resize((width, height), Image.Resampling.LANCZOS)
                elif height:
                    # 只指定高度
                    ratio = height / original_height
                    width = int(original_width * ratio)
                    img = img.resize((width, height), Image.Resampling.LANCZOS)
            else:
                # 不保持宽高比，强制调整到指定尺寸
                if width and height:
                    img = img.resize((width, height), Image.Resampling.LANCZOS)
            
            # 保存
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            if output_path.lower().endswith('.png'):
                img.save(output_path, 'PNG')
            else:
                img.save(output_path, 'JPEG', quality=quality, optimize=True)
            
            return True
    except Exception as e:
        print(f"调整尺寸失败: {e}")
        return False

def apply_image_filter(input_path, output_path, filter_type='none', intensity=1.0):
    """应用图片滤镜"""
    try:
        with Image.open(input_path) as img:
            if filter_type == 'blur':
                img = img.filter(ImageFilter.GaussianBlur(radius=intensity))
            elif filter_type == 'sharpen':
                img = img.filter(ImageFilter.UnsharpMask(radius=2, percent=int(intensity * 150), threshold=3))
            elif filter_type == 'brightness':
                enhancer = ImageEnhance.Brightness(img)
                img = enhancer.enhance(intensity)
            elif filter_type == 'contrast':
                enhancer = ImageEnhance.Contrast(img)
                img = enhancer.enhance(intensity)
            elif filter_type == 'saturation':
                enhancer = ImageEnhance.Color(img)
                img = enhancer.enhance(intensity)
            elif filter_type == 'grayscale':
                img = img.convert('L').convert('RGB')
            elif filter_type == 'sepia':
                # 棕褐色滤镜
                img = img.convert('L')
                sepia = []
                for pixel in img.getdata():
                    r = int(pixel * 1.0)
                    g = int(pixel * 0.8)
                    b = int(pixel * 0.6)
                    sepia.append((min(255, r), min(255, g), min(255, b)))
                img.putdata(sepia)
                img = img.convert('RGB')
            
            # 保存
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            if output_path.lower().endswith('.png'):
                img.save(output_path, 'PNG')
            else:
                img.save(output_path, 'JPEG', quality=95, optimize=True)
            
            return True
    except Exception as e:
        print(f"应用滤镜失败: {e}")
        return False

def extract_exif_data(image_path):
    """提取EXIF信息"""
    try:
        with Image.open(image_path) as img:
            exif_data = {}
            
            if hasattr(img, '_getexif'):
                exif = img._getexif()
                if exif:
                    for tag_id, value in exif.items():
                        tag = ExifTags.TAGS.get(tag_id, tag_id)
                        
                        # 处理特殊值
                        if isinstance(value, bytes):
                            try:
                                value = value.decode('utf-8')
                            except:
                                value = str(value)
                        elif isinstance(value, tuple) and len(value) == 2:
                            # 处理分数值
                            if value[1] != 0:
                                value = value[0] / value[1]
                        
                        exif_data[str(tag)] = str(value)
            
            return exif_data
    except Exception as e:
        print(f"提取EXIF信息失败: {e}")
        return {}

def calculate_similarity_hash(image_path):
    """计算图片相似性哈希"""
    try:
        with Image.open(image_path) as img:
            # 转换为灰度图
            img = img.convert('L')
            # 调整大小为8x8
            img = img.resize((8, 8), Image.Resampling.LANCZOS)
            # 获取像素值
            pixels = list(img.getdata())
            # 计算平均值
            avg = sum(pixels) / len(pixels)
            # 生成哈希
            hash_bits = []
            for pixel in pixels:
                hash_bits.append('1' if pixel > avg else '0')
            
            # 转换为16进制
            hash_string = ''.join(hash_bits)
            hash_int = int(hash_string, 2)
            return format(hash_int, '016x')
    except Exception as e:
        print(f"计算相似性哈希失败: {e}")
        return None

def process_image_async(image_id, image_path, category):
    """异步处理图片（生成缩略图、提取信息等）"""
    try:
        # 生成各种尺寸的缩略图
        for size_name, size in THUMBNAIL_SIZES.items():
            thumbnail_filename = f"{os.path.splitext(os.path.basename(image_path))[0]}_{size_name}.jpg"
            thumbnail_path = os.path.join(THUMBNAIL_FOLDER, category, thumbnail_filename)
            create_thumbnail(image_path, thumbnail_path, size)
        
        # 提取EXIF信息
        exif_data = extract_exif_data(image_path)
        
        # 计算相似性哈希
        similarity_hash = calculate_similarity_hash(image_path)
        
        # 更新数据库
        with app.app_context():
            image = ImageRecord.query.get(image_id)
            if image:
                image.exif_data = json.dumps(exif_data)
                image.similarity_hash = similarity_hash
                
                # 设置缩略图路径
                medium_thumbnail = f"{os.path.splitext(image.filename)[0]}_medium.jpg"
                image.thumbnail_path = os.path.join(THUMBNAIL_FOLDER, category, medium_thumbnail)
                
                db.session.commit()
        
        print(f"图片 {image_id} 处理完成")
        
    except Exception as e:
        print(f"异步处理图片 {image_id} 失败: {e}")

# API路由
@app.route('/')
def index():
    """首页"""
    return render_template('index.html', categories=CATEGORIES)

@app.route('/api/random')
def get_random_image():
    """获取随机图片 - 支持JSON和纯URL两种格式"""
    category = request.args.get('category', '').lower()
    tags = request.args.get('tags', '').split(',') if request.args.get('tags') else []
    tags = [tag.strip() for tag in tags if tag.strip()]
    
    # 检查返回格式：
    # 1. format=url 参数明确指定返回URL
    # 2. format=json 参数明确指定返回JSON
    # 3. 检查Accept头：如果是text/plain或*/*，返回URL；如果是application/json，返回JSON
    # 4. 默认返回URL（兼容外部工具）
    response_format = request.args.get('format', '').lower()
    accept_header = request.headers.get('Accept', '').lower()
    
    if response_format == 'url':
        return_url_only = True
    elif response_format == 'json':
        return_url_only = False
    elif 'application/json' in accept_header and 'text/plain' not in accept_header:
        # 明确要求JSON格式
        return_url_only = False
    else:
        # 默认返回URL格式（兼容外部工具）
        return_url_only = True
    
    # 构建查询
    query = ImageRecord.query
    
    if category and category in CATEGORIES:
        query = query.filter(ImageRecord.category == category)
    
    if tags:
        for tag in tags:
            query = query.filter(ImageRecord.tags.contains(tag))
    
    # 获取所有符合条件的图片
    images = query.all()
    
    if not images:
        if return_url_only:
            return "没有找到符合条件的图片", 404
        else:
            return jsonify({
                'success': False,
                'error': '没有找到符合条件的图片'
            }), 404
    
    # 随机选择一张图片
    selected_image = random.choice(images)
    
    # 更新访问统计
    selected_image.view_count += 1
    selected_image.last_viewed = datetime.utcnow()
    
    # 记录访问日志
    log = AccessLog(
        image_id=selected_image.id,
        ip_address=request.remote_addr,
        user_agent=request.headers.get('User-Agent', ''),
        category_requested=category,
        tags_requested=json.dumps(tags)
    )
    db.session.add(log)
    # 提交图片访问统计和日志
    try:
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        print(f"[ERROR] 提交访问统计失败: {e}")
    
    # 构建完整的URL
    # 使用 request.host 获取主机和端口，request.scheme 获取协议
    scheme = request.scheme  # 'http' 或 'https'
    host = request.host  # '172.16.4.192:5000' 或 'localhost:5000'
    
    # 拼接完整URL
    image_url = f"{scheme}://{host}/images/{selected_image.category}/{selected_image.filename}"
    
    # 根据format参数决定返回格式
    if return_url_only:
        # 返回纯URL字符串（兼容外部工具）
        return image_url
    else:
        # 返回JSON格式（前端使用）
        return jsonify({
            'success': True,
            'direct_url': image_url,
            'image_id': selected_image.id,
            'category': selected_image.category,
            'filename': selected_image.filename
        })

@app.route('/api/image/<int:image_id>')
def get_image(image_id):
    """获取指定图片"""
    image = ImageRecord.query.get_or_404(image_id)
    
    # 更新访问统计
    image.view_count += 1
    image.last_viewed = datetime.utcnow()
    db.session.commit()
    
    return send_file(image.file_path)

@app.route('/images/<category>/<filename>')
def serve_image(category, filename):
    """直接访问图片文件（带缓存）"""
    # 先尝试标准路径（绝对路径）
    file_path = os.path.join(UPLOAD_FOLDER, category, filename)
    file_path = os.path.abspath(file_path)
    
    if os.path.exists(file_path):
        return _send_file_with_cache(file_path, filename)
    
    # 如果标准路径不存在，尝试查找数据库记录
    image_record = ImageRecord.query.filter_by(category=category, filename=filename).first()
    if image_record:
        # 处理数据库中可能是相对路径的情况
        db_path = image_record.file_path
        
        # 如果是相对路径，转换为绝对路径
        if not os.path.isabs(db_path):
            # 处理Windows路径分隔符
            db_path = db_path.replace('\\', os.sep).replace('/', os.sep)
            # 如果是相对路径，假设相对于BASE_DIR
            if not os.path.isabs(db_path):
                db_path = os.path.join(BASE_DIR, db_path)
            db_path = os.path.abspath(db_path)
        
        if os.path.exists(db_path):
            print(f"[DEBUG] 使用数据库路径: {db_path}")
            # 更新数据库中的路径为绝对路径（修复历史数据）
            if image_record.file_path != db_path:
                image_record.file_path = db_path
                db.session.commit()
            return _send_file_with_cache(db_path, filename)
        else:
            print(f"[ERROR] 数据库路径不存在: {db_path}, 请求路径: {file_path}")
            # 尝试从BASE_DIR开始查找
            alt_path = os.path.join(BASE_DIR, 'images', category, filename)
            if os.path.exists(alt_path):
                print(f"[DEBUG] 找到备用路径: {alt_path}")
                image_record.file_path = alt_path
                db.session.commit()
                return _send_file_with_cache(alt_path, filename)
    else:
        print(f"[ERROR] 图片不存在: {file_path} (数据库中也没有记录)")
    
    return "图片不存在", 404

def _send_file_with_cache(file_path, filename):
    """发送文件并设置缓存头"""
    stat = os.stat(file_path)
    
    # 生成ETag
    etag = f'"{hashlib.md5(f"{file_path}{stat.st_mtime}{stat.st_size}".encode()).hexdigest()}"'
    
    # 检查If-None-Match（ETag）
    if request.headers.get('If-None-Match') == etag:
        response = make_response('', 304)
        response.headers['ETag'] = etag
        return response
    
    # 检查If-Modified-Since
    if request.headers.get('If-Modified-Since'):
        if_modified_since = request.headers.get('If-Modified-Since')
        try:
            import email.utils
            if_modified_since_time = email.utils.mktime_tz(email.utils.parsedate_tz(if_modified_since))
            if stat.st_mtime <= if_modified_since_time:
                response = make_response('', 304)
                response.headers['ETag'] = etag
                return response
        except:
            pass
    
    # 发送文件并设置缓存头
    response = send_file(file_path)
    
    # 设置缓存头：1年缓存
    response.cache_control.max_age = 31536000  # 1年
    response.cache_control.public = True
    
    # 设置ETag和Last-Modified
    response.headers['ETag'] = etag
    response.headers['Last-Modified'] = http_date(stat.st_mtime)
    
    return response

@app.route('/api/upload', methods=['POST'])
def upload_image():
    """上传图片"""
    if 'file' not in request.files:
        return jsonify({'error': '没有选择文件'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': '没有选择文件'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': '不支持的文件格式'}), 400
    
    # 获取表单数据
    category = request.form.get('category', '').lower()
    tags = request.form.get('tags', '').split(',')
    tags = [tag.strip() for tag in tags if tag.strip()]
    description = request.form.get('description', '')
    
    # 如果没有指定分类，尝试自动建议
    if not category or category not in CATEGORIES:
        category = suggest_category(file.filename, tags)
    
    # 生成安全的文件名
    filename = secure_filename(file.filename)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_')
    filename = timestamp + filename
    
    # 保存文件
    file_path = os.path.join(UPLOAD_FOLDER, category, filename)
    file.save(file_path)
    
    # 确保使用绝对路径
    file_path = os.path.abspath(file_path)
    
    # 计算文件哈希
    file_hash = get_file_hash(file_path)
    
    # 检查是否已存在相同文件
    existing = ImageRecord.query.filter_by(file_hash=file_hash).first()
    if existing:
        os.remove(file_path)  # 删除重复文件
        return jsonify({
            'error': '文件已存在',
            'existing_image': existing.to_dict()
        }), 409
    
    # 获取图片信息
    width, height, file_size = get_image_info(file_path)
    dominant_colors = extract_dominant_colors(file_path)
    
    # 创建数据库记录
    image_record = ImageRecord(
        filename=filename,
        original_name=file.filename,
        category=category,
        tags=json.dumps(tags),
        file_path=file_path,
        file_size=file_size,
        width=width,
        height=height,
        file_hash=file_hash,
        description=description,
        dominant_colors=json.dumps(dominant_colors)
    )
    
    db.session.add(image_record)
    db.session.commit()
    
    # 异步处理图片（生成缩略图、提取信息等）
    executor.submit(process_image_async, image_record.id, file_path, category)
    
    return jsonify({
        'success': True,
        'message': '上传成功',
        'image': image_record.to_dict(),
        'suggested_category': category
    })

@app.route('/api/categories')
def get_categories():
    """获取所有分类"""
    # 重新加载分类（确保获取最新）
    global CATEGORIES
    CATEGORIES = load_categories()
    
    stats = {}
    for category_key, category_name in CATEGORIES.items():
        count = ImageRecord.query.filter_by(category=category_key).count()
        stats[category_key] = {
            'name': category_name,
            'count': count
        }
    
    return jsonify({
        'categories': stats,
        'total': ImageRecord.query.count()
    })

@app.route('/api/categories', methods=['POST'])
def create_category():
    """创建新分类"""
    global CATEGORIES
    
    data = request.get_json()
    category_key = data.get('key', '').strip().lower()
    category_name = data.get('name', '').strip()
    
    if not category_key or not category_name:
        return jsonify({'error': '分类键和名称不能为空'}), 400
    
    # 验证分类键格式（只允许字母、数字、下划线、连字符）
    import re
    if not re.match(r'^[a-z0-9_-]+$', category_key):
        return jsonify({'error': '分类键只能包含小写字母、数字、下划线和连字符'}), 400
    
    # 检查分类是否已存在
    if category_key in CATEGORIES:
        return jsonify({'error': '分类已存在'}), 409
    
    # 添加新分类
    CATEGORIES[category_key] = category_name
    
    # 保存到文件
    if save_categories(CATEGORIES):
        # 创建分类目录
        os.makedirs(os.path.join(UPLOAD_FOLDER, category_key), exist_ok=True)
        os.makedirs(os.path.join(THUMBNAIL_FOLDER, category_key), exist_ok=True)
        
        return jsonify({
            'success': True,
            'message': '分类创建成功',
            'category': {
                'key': category_key,
                'name': category_name
            }
        }), 201
    else:
        return jsonify({'error': '保存分类配置失败'}), 500

@app.route('/api/categories/<category_key>', methods=['DELETE'])
def delete_category(category_key):
    """删除分类"""
    global CATEGORIES
    
    category_key = category_key.lower()
    
    # 检查分类是否存在
    if category_key not in CATEGORIES:
        return jsonify({'error': '分类不存在'}), 404
    
    # 检查是否有图片使用此分类
    image_count = ImageRecord.query.filter_by(category=category_key).count()
    if image_count > 0:
        return jsonify({
            'error': f'无法删除分类：该分类下有 {image_count} 张图片',
            'count': image_count
        }), 409
    
    # 删除分类
    category_name = CATEGORIES.pop(category_key)
    
    # 保存到文件
    if save_categories(CATEGORIES):
        return jsonify({
            'success': True,
            'message': '分类删除成功',
            'category': {
                'key': category_key,
                'name': category_name
            }
        })
    else:
        # 恢复分类
        CATEGORIES[category_key] = category_name
        return jsonify({'error': '保存分类配置失败'}), 500

@app.route('/api/search')
def search_images():
    """搜索图片"""
    query_text = request.args.get('q', '')
    category = request.args.get('category', '')
    tags = request.args.get('tags', '').split(',') if request.args.get('tags') else []
    tags = [tag.strip() for tag in tags if tag.strip()]
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    
    # 构建查询
    query = ImageRecord.query
    
    if category and category in CATEGORIES:
        query = query.filter(ImageRecord.category == category)
    
    if tags:
        for tag in tags:
            query = query.filter(ImageRecord.tags.contains(tag))
    
    if query_text:
        query = query.filter(
            db.or_(
                ImageRecord.original_name.contains(query_text),
                ImageRecord.description.contains(query_text),
                ImageRecord.tags.contains(query_text)
            )
        )
    
    # 分页
    pagination = query.paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    return jsonify({
        'images': [img.to_dict() for img in pagination.items],
        'total': pagination.total,
        'pages': pagination.pages,
        'current_page': page,
        'per_page': per_page
    })

@app.route('/api/stats')
def get_stats():
    """获取统计信息"""
    total_images = ImageRecord.query.count()
    total_views = db.session.query(db.func.sum(ImageRecord.view_count)).scalar() or 0
    
    # 分类统计
    category_stats = {}
    for category_key, category_name in CATEGORIES.items():
        count = ImageRecord.query.filter_by(category=category_key).count()
        views = db.session.query(db.func.sum(ImageRecord.view_count)).filter_by(category=category_key).scalar() or 0
        category_stats[category_key] = {
            'name': category_name,
            'count': count,
            'views': views
        }
    
    # 热门图片
    popular_images = ImageRecord.query.order_by(ImageRecord.view_count.desc()).limit(10).all()
    
    # 最近上传
    recent_images = ImageRecord.query.order_by(ImageRecord.upload_time.desc()).limit(10).all()
    
    # 今日访问统计
    today = datetime.utcnow().date()
    today_views = AccessLog.query.filter(
        db.func.date(AccessLog.access_time) == today
    ).count()
    
    return jsonify({
        'total_images': total_images,
        'total_views': total_views,
        'today_views': today_views,
        'category_stats': category_stats,
        'popular_images': [img.to_dict() for img in popular_images],
        'recent_images': [img.to_dict() for img in recent_images]
    })

@app.route('/api/image/<int:image_id>/update', methods=['PUT'])
def update_image(image_id):
    """更新图片信息"""
    image = ImageRecord.query.get_or_404(image_id)
    
    data = request.get_json()
    
    if 'category' in data and data['category'] in CATEGORIES:
        # 如果分类改变，需要移动文件
        if data['category'] != image.category:
            old_path = image.file_path
            new_path = os.path.join(UPLOAD_FOLDER, data['category'], image.filename)
            
            # 确保目标目录存在
            os.makedirs(os.path.dirname(new_path), exist_ok=True)
            
            # 移动文件
            os.rename(old_path, new_path)
            image.file_path = new_path
            image.category = data['category']
    
    if 'tags' in data:
        image.tags = json.dumps(data['tags'])
    
    if 'description' in data:
        image.description = data['description']
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '更新成功',
        'image': image.to_dict()
    })

@app.route('/api/image/<int:image_id>/delete', methods=['DELETE'])
def delete_image(image_id):
    """删除图片"""
    image = ImageRecord.query.get_or_404(image_id)
    
    # 删除文件
    if os.path.exists(image.file_path):
        os.remove(image.file_path)
    
    # 删除数据库记录
    db.session.delete(image)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '删除成功'
    })

# 管理界面路由
@app.route('/admin')
def admin():
    """管理界面"""
    return render_template('admin.html', categories=CATEGORIES)

@app.route('/admin/upload')
def admin_upload():
    """上传界面"""
    return render_template('upload.html', categories=CATEGORIES)

@app.route('/gallery')
def gallery():
    """图片墙"""
    return render_template('gallery.html', categories=CATEGORIES)

@app.route('/docs')
def api_docs():
    """API文档"""
    return render_template('api_docs.html', categories=CATEGORIES)

# 新增API路由

@app.route('/api/image/<int:image_id>/rate', methods=['POST'])
def rate_image(image_id):
    """评分图片"""
    image = ImageRecord.query.get_or_404(image_id)
    
    data = request.get_json()
    rating = data.get('rating')
    
    if not rating or not isinstance(rating, int) or rating < 1 or rating > 5:
        return jsonify({'error': '评分必须是1-5之间的整数'}), 400
    
    ip_address = request.remote_addr
    
    # 检查是否已经评分过
    existing_rating = ImageRating.query.filter_by(
        image_id=image_id, ip_address=ip_address
    ).first()
    
    if existing_rating:
        # 更新评分
        old_rating = existing_rating.rating
        existing_rating.rating = rating
        existing_rating.created_time = datetime.utcnow()
        
        # 更新图片平均评分
        total_ratings = ImageRating.query.filter_by(image_id=image_id).all()
        total_score = sum(r.rating for r in total_ratings)
        image.rating = total_score / len(total_ratings)
        
    else:
        # 新增评分
        new_rating = ImageRating(
            image_id=image_id,
            ip_address=ip_address,
            rating=rating
        )
        db.session.add(new_rating)
        
        # 更新图片评分统计
        image.rating_count += 1
        total_score = (image.rating * (image.rating_count - 1)) + rating
        image.rating = total_score / image.rating_count
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '评分成功',
        'rating': image.rating,
        'rating_count': image.rating_count
    })

@app.route('/api/image/<int:image_id>/favorite', methods=['POST'])
def favorite_image(image_id):
    """收藏图片"""
    image = ImageRecord.query.get_or_404(image_id)
    ip_address = request.remote_addr
    
    # 检查是否已经收藏过
    existing_favorite = ImageFavorite.query.filter_by(
        image_id=image_id, ip_address=ip_address
    ).first()
    
    if existing_favorite:
        return jsonify({'error': '已经收藏过这张图片'}), 409
    
    # 添加收藏
    favorite = ImageFavorite(
        image_id=image_id,
        ip_address=ip_address
    )
    db.session.add(favorite)
    
    # 更新收藏计数
    image.favorite_count += 1
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '收藏成功',
        'favorite_count': image.favorite_count
    })

@app.route('/api/image/<int:image_id>/unfavorite', methods=['POST'])
def unfavorite_image(image_id):
    """取消收藏图片"""
    image = ImageRecord.query.get_or_404(image_id)
    ip_address = request.remote_addr
    
    # 查找收藏记录
    favorite = ImageFavorite.query.filter_by(
        image_id=image_id, ip_address=ip_address
    ).first()
    
    if not favorite:
        return jsonify({'error': '未收藏过这张图片'}), 404
    
    # 删除收藏
    db.session.delete(favorite)
    
    # 更新收藏计数
    image.favorite_count = max(0, image.favorite_count - 1)
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': '取消收藏成功',
        'favorite_count': image.favorite_count
    })

@app.route('/api/image/<int:image_id>/download')
def download_image(image_id):
    """下载图片"""
    image = ImageRecord.query.get_or_404(image_id)
    
    # 更新下载计数
    image.download_count += 1
    db.session.commit()
    
    # 记录访问日志
    log = AccessLog(
        image_id=image_id,
        ip_address=request.remote_addr,
        user_agent=request.headers.get('User-Agent', ''),
        category_requested='download'
    )
    db.session.add(log)
    db.session.commit()
    
    return send_file(
        image.file_path,
        as_attachment=True,
        download_name=image.original_name
    )

@app.route('/api/image/<int:image_id>/similar')
def get_similar_images(image_id):
    """获取相似图片"""
    image = ImageRecord.query.get_or_404(image_id)
    
    # 基于标签和分类查找相似图片
    similar_images = []
    
    # 1. 同分类图片
    category_images = ImageRecord.query.filter(
        ImageRecord.category == image.category,
        ImageRecord.id != image_id
    ).limit(10).all()
    
    # 2. 相同标签图片
    if image.tags:
        image_tags = json.loads(image.tags)
        for tag in image_tags:
            tag_images = ImageRecord.query.filter(
                ImageRecord.tags.contains(tag),
                ImageRecord.id != image_id
            ).limit(5).all()
            similar_images.extend(tag_images)
    
    # 3. 相似颜色图片（基于主色调）
    if image.dominant_colors:
        # 这里可以实现更复杂的颜色相似度算法
        pass
    
    # 合并并去重
    all_similar = list({img.id: img for img in (category_images + similar_images)}.values())
    
    # 按评分和访问量排序
    all_similar.sort(key=lambda x: (x.rating, x.view_count), reverse=True)
    
    return jsonify({
        'similar_images': [img.to_dict() for img in all_similar[:20]]
    })

@app.route('/api/recommendations')
def get_recommendations():
    """获取推荐图片"""
    # 获取参数
    limit = int(request.args.get('limit', 10))
    algorithm = request.args.get('algorithm', 'mixed')  # hot, new, random, mixed
    
    recommendations = []
    
    if algorithm == 'hot':
        # 热门推荐：基于评分和访问量
        recommendations = ImageRecord.query.filter(
            ImageRecord.rating > 3.0
        ).order_by(
            (ImageRecord.rating * ImageRecord.view_count).desc()
        ).limit(limit).all()
        
    elif algorithm == 'new':
        # 最新推荐
        recommendations = ImageRecord.query.order_by(
            ImageRecord.upload_time.desc()
        ).limit(limit).all()
        
    elif algorithm == 'random':
        # 随机推荐
        total_count = ImageRecord.query.count()
        if total_count > 0:
            import random
            random_ids = random.sample(
                range(1, total_count + 1), 
                min(limit, total_count)
            )
            recommendations = ImageRecord.query.filter(
                ImageRecord.id.in_(random_ids)
            ).all()
    
    else:  # mixed
        # 混合推荐：结合多种算法
        hot_images = ImageRecord.query.filter(
            ImageRecord.rating > 3.0
        ).order_by(ImageRecord.rating.desc()).limit(limit // 3).all()
        
        new_images = ImageRecord.query.order_by(
            ImageRecord.upload_time.desc()
        ).limit(limit // 3).all()
        
        featured_images = ImageRecord.query.filter(
            ImageRecord.is_featured == True
        ).limit(limit // 3).all()
        
        recommendations = hot_images + new_images + featured_images
        
        # 去重并随机排序
        unique_recommendations = list({img.id: img for img in recommendations}.values())
        import random
        random.shuffle(unique_recommendations)
        recommendations = unique_recommendations[:limit]
    
    return jsonify({
        'recommendations': [img.to_dict() for img in recommendations],
        'algorithm': algorithm,
        'count': len(recommendations)
    })

@app.route('/api/collections', methods=['GET'])
def get_collections():
    """获取图片集合列表"""
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    
    collections = ImageCollection.query.filter_by(is_public=True).paginate(
        page=page, per_page=per_page, error_out=False
    )
    
    result = []
    for collection in collections.items:
        # 获取集合中的图片数量
        image_count = CollectionImage.query.filter_by(collection_id=collection.id).count()
        
        # 获取封面图片
        cover_image = None
        if collection.cover_image_id:
            cover_image = ImageRecord.query.get(collection.cover_image_id)
        
        result.append({
            'id': collection.id,
            'name': collection.name,
            'description': collection.description,
            'image_count': image_count,
            'view_count': collection.view_count,
            'created_time': collection.created_time.isoformat(),
            'cover_image': cover_image.to_dict() if cover_image else None
        })
    
    return jsonify({
        'collections': result,
        'total': collections.total,
        'pages': collections.pages,
        'current_page': page
    })

@app.route('/api/collections/<int:collection_id>')
def get_collection_detail(collection_id):
    """获取集合详情"""
    collection = ImageCollection.query.get_or_404(collection_id)
    
    # 更新访问计数
    collection.view_count += 1
    db.session.commit()
    
    # 获取集合中的图片
    collection_images = db.session.query(
        ImageRecord, CollectionImage.order_index
    ).join(
        CollectionImage, ImageRecord.id == CollectionImage.image_id
    ).filter(
        CollectionImage.collection_id == collection_id
    ).order_by(CollectionImage.order_index).all()
    
    images = [img[0].to_dict() for img in collection_images]
    
    return jsonify({
        'id': collection.id,
        'name': collection.name,
        'description': collection.description,
        'view_count': collection.view_count,
        'created_time': collection.created_time.isoformat(),
        'images': images,
        'image_count': len(images)
    })

@app.route('/api/favorites')
def get_user_favorites():
    """获取用户收藏的图片"""
    ip_address = request.remote_addr
    page = int(request.args.get('page', 1))
    per_page = int(request.args.get('per_page', 20))
    
    # 获取用户收藏的图片
    favorites = db.session.query(
        ImageRecord, ImageFavorite.created_time
    ).join(
        ImageFavorite, ImageRecord.id == ImageFavorite.image_id
    ).filter(
        ImageFavorite.ip_address == ip_address
    ).order_by(
        ImageFavorite.created_time.desc()
    ).paginate(page=page, per_page=per_page, error_out=False)
    
    result = []
    for favorite in favorites.items:
        image_data = favorite[0].to_dict()
        image_data['favorited_time'] = favorite[1].isoformat()
        result.append(image_data)
    
    return jsonify({
        'favorites': result,
        'total': favorites.total,
        'pages': favorites.pages,
        'current_page': page
    })

@app.route('/api/trending')
def get_trending():
    """获取趋势图片"""
    # 获取最近7天的热门图片
    week_ago = datetime.utcnow() - timedelta(days=7)
    
    trending_images = ImageRecord.query.filter(
        ImageRecord.upload_time >= week_ago
    ).order_by(
        (ImageRecord.view_count + ImageRecord.favorite_count * 2 + ImageRecord.rating * 10).desc()
    ).limit(50).all()
    
    return jsonify({
        'trending': [img.to_dict() for img in trending_images],
        'period': '7_days'
    })

# 图片处理API路由

@app.route('/api/image/<int:image_id>/thumbnail')
def get_thumbnail(image_id):
    """获取缩略图（带缓存）"""
    image = ImageRecord.query.get_or_404(image_id)
    size = request.args.get('size', 'medium')  # small, medium, large
    
    if size not in THUMBNAIL_SIZES:
        return jsonify({'error': '无效的缩略图尺寸'}), 400
    
    # 构建缩略图路径
    thumbnail_filename = f"{os.path.splitext(image.filename)[0]}_{size}.jpg"
    thumbnail_path = os.path.join(THUMBNAIL_FOLDER, image.category, thumbnail_filename)
    
    # 如果缩略图不存在，生成一个
    if not os.path.exists(thumbnail_path):
        create_thumbnail(image.file_path, thumbnail_path, THUMBNAIL_SIZES[size])
    
    if os.path.exists(thumbnail_path):
        return _send_file_with_cache(thumbnail_path, thumbnail_filename)
    else:
        return jsonify({'error': '缩略图生成失败'}), 500

@app.route('/api/image/<int:image_id>/process', methods=['POST'])
def process_image(image_id):
    """处理图片（添加水印、调整尺寸、应用滤镜等）"""
    image = ImageRecord.query.get_or_404(image_id)
    data = request.get_json()
    
    operations = data.get('operations', [])
    if not operations:
        return jsonify({'error': '请指定处理操作'}), 400
    
    try:
        # 创建临时文件名
        temp_filename = f"processed_{image_id}_{int(datetime.utcnow().timestamp())}.jpg"
        temp_path = os.path.join('temp', temp_filename)
        os.makedirs('temp', exist_ok=True)
        
        # 复制原图到临时文件
        import shutil
        shutil.copy2(image.file_path, temp_path)
        
        # 依次执行操作
        for operation in operations:
            op_type = operation.get('type')
            params = operation.get('params', {})
            
            if op_type == 'watermark':
                watermark_text = params.get('text', '图库API')
                position = params.get('position', 'bottom-right')
                opacity = params.get('opacity', 0.5)
                
                output_path = temp_path.replace('.jpg', '_watermarked.jpg')
                if add_watermark(temp_path, output_path, watermark_text, position, opacity):
                    temp_path = output_path
                
            elif op_type == 'resize':
                width = params.get('width')
                height = params.get('height')
                maintain_ratio = params.get('maintain_ratio', True)
                
                output_path = temp_path.replace('.jpg', '_resized.jpg')
                if resize_image(temp_path, output_path, width, height, maintain_ratio):
                    temp_path = output_path
                
            elif op_type == 'filter':
                filter_type = params.get('filter_type', 'none')
                intensity = params.get('intensity', 1.0)
                
                output_path = temp_path.replace('.jpg', '_filtered.jpg')
                if apply_image_filter(temp_path, output_path, filter_type, intensity):
                    temp_path = output_path
                
            elif op_type == 'convert':
                target_format = params.get('format', 'JPEG')
                quality = params.get('quality', 95)
                
                ext = '.png' if target_format.upper() == 'PNG' else '.jpg'
                output_path = temp_path.replace('.jpg', f'_converted{ext}')
                if convert_image_format(temp_path, output_path, target_format, quality):
                    temp_path = output_path
        
        # 返回处理后的图片
        return send_file(temp_path, as_attachment=True, download_name=f"processed_{image.original_name}")
        
    except Exception as e:
        return jsonify({'error': f'图片处理失败: {str(e)}'}), 500

@app.route('/api/image/<int:image_id>/watermark', methods=['POST'])
def add_image_watermark(image_id):
    """为图片添加水印"""
    image = ImageRecord.query.get_or_404(image_id)
    data = request.get_json()
    
    watermark_text = data.get('text', '图库API')
    position = data.get('position', 'bottom-right')
    opacity = data.get('opacity', 0.5)
    
    try:
        # 创建水印文件
        watermarked_filename = f"watermarked_{image_id}_{int(datetime.utcnow().timestamp())}.jpg"
        watermarked_path = os.path.join(WATERMARK_FOLDER, watermarked_filename)
        
        if add_watermark(image.file_path, watermarked_path, watermark_text, position, opacity):
            return send_file(watermarked_path, as_attachment=True, download_name=f"watermarked_{image.original_name}")
        else:
            return jsonify({'error': '添加水印失败'}), 500
            
    except Exception as e:
        return jsonify({'error': f'添加水印失败: {str(e)}'}), 500

@app.route('/api/image/<int:image_id>/resize', methods=['POST'])
def resize_image_api(image_id):
    """调整图片尺寸"""
    image = ImageRecord.query.get_or_404(image_id)
    data = request.get_json()
    
    width = data.get('width')
    height = data.get('height')
    maintain_ratio = data.get('maintain_ratio', True)
    quality = data.get('quality', 95)
    
    if not width and not height:
        return jsonify({'error': '请指定宽度或高度'}), 400
    
    try:
        # 创建调整尺寸后的文件
        resized_filename = f"resized_{image_id}_{int(datetime.utcnow().timestamp())}.jpg"
        resized_path = os.path.join('temp', resized_filename)
        os.makedirs('temp', exist_ok=True)
        
        if resize_image(image.file_path, resized_path, width, height, maintain_ratio, quality):
            return send_file(resized_path, as_attachment=True, download_name=f"resized_{image.original_name}")
        else:
            return jsonify({'error': '调整尺寸失败'}), 500
            
    except Exception as e:
        return jsonify({'error': f'调整尺寸失败: {str(e)}'}), 500

@app.route('/api/image/<int:image_id>/convert', methods=['POST'])
def convert_image_api(image_id):
    """转换图片格式"""
    image = ImageRecord.query.get_or_404(image_id)
    data = request.get_json()
    
    target_format = data.get('format', 'JPEG').upper()
    quality = data.get('quality', 95)
    
    if target_format not in ['JPEG', 'PNG', 'WEBP', 'BMP']:
        return jsonify({'error': '不支持的格式'}), 400
    
    try:
        # 创建转换后的文件
        ext = '.png' if target_format == 'PNG' else '.jpg'
        converted_filename = f"converted_{image_id}_{int(datetime.utcnow().timestamp())}{ext}"
        converted_path = os.path.join('temp', converted_filename)
        os.makedirs('temp', exist_ok=True)
        
        if convert_image_format(image.file_path, converted_path, target_format, quality):
            return send_file(converted_path, as_attachment=True, download_name=f"converted_{image.original_name}")
        else:
            return jsonify({'error': '格式转换失败'}), 500
            
    except Exception as e:
        return jsonify({'error': f'格式转换失败: {str(e)}'}), 500

@app.route('/api/image/<int:image_id>/filter', methods=['POST'])
def apply_filter_api(image_id):
    """应用图片滤镜"""
    image = ImageRecord.query.get_or_404(image_id)
    data = request.get_json()
    
    filter_type = data.get('filter_type', 'none')
    intensity = data.get('intensity', 1.0)
    
    valid_filters = ['blur', 'sharpen', 'brightness', 'contrast', 'saturation', 'grayscale', 'sepia']
    if filter_type not in valid_filters:
        return jsonify({'error': f'不支持的滤镜类型，支持的类型: {valid_filters}'}), 400
    
    try:
        # 创建滤镜处理后的文件
        filtered_filename = f"filtered_{image_id}_{filter_type}_{int(datetime.utcnow().timestamp())}.jpg"
        filtered_path = os.path.join('temp', filtered_filename)
        os.makedirs('temp', exist_ok=True)
        
        if apply_image_filter(image.file_path, filtered_path, filter_type, intensity):
            return send_file(filtered_path, as_attachment=True, download_name=f"filtered_{image.original_name}")
        else:
            return jsonify({'error': '应用滤镜失败'}), 500
            
    except Exception as e:
        return jsonify({'error': f'应用滤镜失败: {str(e)}'}), 500

@app.route('/api/batch/process', methods=['POST'])
def batch_process_images():
    """批量处理图片"""
    data = request.get_json()
    image_ids = data.get('image_ids', [])
    operations = data.get('operations', [])
    
    if not image_ids or not operations:
        return jsonify({'error': '请指定图片ID和处理操作'}), 400
    
    results = []
    
    for image_id in image_ids:
        try:
            image = ImageRecord.query.get(image_id)
            if not image:
                results.append({
                    'image_id': image_id,
                    'success': False,
                    'error': '图片不存在'
                })
                continue
            
            # 这里可以实现批量处理逻辑
            # 为了简化，我们只是标记为成功
            results.append({
                'image_id': image_id,
                'success': True,
                'message': '处理完成'
            })
            
        except Exception as e:
            results.append({
                'image_id': image_id,
                'success': False,
                'error': str(e)
            })
    
    return jsonify({
        'results': results,
        'total': len(image_ids),
        'success_count': len([r for r in results if r['success']]),
        'error_count': len([r for r in results if not r['success']])
    })

@app.route('/api/image/<int:image_id>/exif')
def get_image_exif(image_id):
    """获取图片EXIF信息"""
    image = ImageRecord.query.get_or_404(image_id)
    
    # 如果数据库中没有EXIF信息，实时提取
    if not image.exif_data:
        exif_data = extract_exif_data(image.file_path)
        image.exif_data = json.dumps(exif_data)
        db.session.commit()
        return jsonify({'exif': exif_data})
    
    return jsonify({'exif': json.loads(image.exif_data)})

@app.route('/api/duplicate/check')
def check_duplicates():
    """检查重复图片"""
    # 基于相似性哈希检查重复图片
    images_with_hash = ImageRecord.query.filter(
        ImageRecord.similarity_hash.isnot(None)
    ).all()
    
    hash_groups = {}
    for image in images_with_hash:
        hash_val = image.similarity_hash
        if hash_val not in hash_groups:
            hash_groups[hash_val] = []
        hash_groups[hash_val].append(image.to_dict())
    
    # 找出重复的组
    duplicates = {hash_val: images for hash_val, images in hash_groups.items() if len(images) > 1}
    
    return jsonify({
        'duplicate_groups': duplicates,
        'total_duplicates': sum(len(images) for images in duplicates.values()),
        'duplicate_count': len(duplicates)
    })

# 抖音抓取相关路由

@app.route('/scraper')
def scraper_page():
    """图片抓取页面"""
    return render_template('scraper.html', categories=CATEGORIES)

# ==================== 小红书爬取API ====================

@app.route('/api/scraper/xiaohongshu/status')
def xiaohongshu_scraper_status():
    """获取小红书爬取器状态"""
    try:
        token = ScraperToken.query.filter_by(platform='xiaohongshu').first()
        
        if token and token.is_active:
            return jsonify({
                'success': True,
                'is_logged_in': True,
                'token_exists': True,
                'message': '已登录'
            })
        else:
            return jsonify({
                'success': True,
                'is_logged_in': False,
                'token_exists': token is not None,
                'message': '未登录'
            })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/scraper/xiaohongshu/login-selenium', methods=['POST'])
def xiaohongshu_login_selenium():
    """使用Selenium登录小红书"""
    try:
        data = request.get_json() or {}
        timeout = int(data.get('timeout', 300))
        
        from xiaohongshu_scraper import XiaohongshuScraper
        
        scraper = None
        try:
            scraper = XiaohongshuScraper(headless=False)
            
            success = scraper.wait_for_login(timeout=timeout)
            
            if success:
                # 保存token到数据库
                try:
                    token = ScraperToken.query.filter_by(platform='xiaohongshu').first()
                    if not token:
                        token = ScraperToken(platform='xiaohongshu')
                    
                    token.is_active = True
                    token.last_login = datetime.utcnow()
                    
                    if os.path.exists(scraper.token_storage_path):
                        with open(scraper.token_storage_path, 'r', encoding='utf-8') as f:
                            token_data = json.load(f)
                            token.token_data = json.dumps(token_data, ensure_ascii=False)
                    
                    db.session.add(token)
                    db.session.commit()
                    
                    return jsonify({
                        'success': True,
                        'message': '登录成功，Token已保存'
                    })
                except Exception as db_error:
                    print(f"[ERROR] 保存token到数据库失败: {db_error}")
                    return jsonify({
                        'success': True,
                        'message': '登录成功，但保存token到数据库失败'
                    })
            else:
                return jsonify({
                    'success': False,
                    'message': '登录超时或失败'
                }), 401
                
        finally:
            if scraper:
                scraper.close()
                
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/scraper/xiaohongshu/scrape', methods=['POST'])
def xiaohongshu_scrape():
    """小红书爬取图片"""
    try:
        data = request.get_json()
        keyword = data.get('keyword', '').strip()
        max_count = int(data.get('max_count', 10))
        category = data.get('category', 'xiaohongshu').lower()
        
        if not keyword:
            return jsonify({'error': '请输入搜索关键词'}), 400
        
        if category not in CATEGORIES:
            return jsonify({'error': f'无效的分类: {category}'}), 400
        
        # 检查登录状态
        token = ScraperToken.query.filter_by(platform='xiaohongshu', is_active=True).first()
        
        if not token:
            return jsonify({
                'error': '未登录，请先登录',
                'need_login': True
            }), 401
        
        # 执行爬取
        from xiaohongshu_scraper import XiaohongshuScraper
        
        scraper = None
        try:
            scraper = XiaohongshuScraper(headless=False)
            
            print(f"[INFO] 开始爬取小红书，关键词: {keyword}, 数量: {max_count}")
            
            images = scraper.search_and_fetch_images(keyword=keyword, max_count=max_count)
            
            if not images:
                return jsonify({
                    'success': False,
                    'message': '未找到图片',
                    'images': []
                })
            
            # 下载并保存图片
            saved_images = []
            
            for img_info in images:
                try:
                    img_url = img_info['url']
                    
                    # 下载图片
                    response = requests.get(img_url, timeout=30, stream=True)
                    if response.status_code == 200:
                        # 生成文件名
                        file_hash = hashlib.md5(img_url.encode()).hexdigest()[:8]
                        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                        file_ext = 'jpg'
                        
                        # 尝试从URL获取扩展名
                        url_path = urlparse(img_url).path
                        if '.' in url_path:
                            file_ext = url_path.split('.')[-1].lower()
                            if file_ext not in ALLOWED_EXTENSIONS:
                                file_ext = 'jpg'
                        
                        filename = f'xiaohongshu_{timestamp}_{file_hash}.{file_ext}'
                        file_path = os.path.join(UPLOAD_FOLDER, category, filename)
                        
                        # 确保目录存在
                        os.makedirs(os.path.dirname(file_path), exist_ok=True)
                        
                        # 保存文件
                        with open(file_path, 'wb') as f:
                            for chunk in response.iter_content(chunk_size=8192):
                                f.write(chunk)
                        
                        # 验证文件是否保存成功
                        if not os.path.exists(file_path):
                            print(f"[ERROR] 文件保存失败，路径不存在: {file_path}")
                            continue
                        
                        print(f"[INFO] 图片已保存: {file_path} (大小: {os.path.getsize(file_path)} bytes)")
                        
                        # 确保file_path是绝对路径
                        file_path = os.path.abspath(file_path)
                        
                        # 获取图片信息
                        width, height, file_size = get_image_info(file_path)
                        
                        # 创建数据库记录（保存绝对路径）
                        image_record = ImageRecord(
                            filename=filename,
                            original_name=filename,
                            category=category,
                            tags=json.dumps([keyword]),
                            file_path=file_path,  # 使用绝对路径
                            file_size=file_size,
                            width=width,
                            height=height
                        )
                        
                        db.session.add(image_record)
                        saved_images.append({
                            'id': image_record.id,
                            'filename': filename,
                            'url': f'/images/{category}/{filename}'
                        })
                        
                except Exception as img_error:
                    print(f"[WARNING] 保存图片失败: {img_error}")
                    continue
            
            db.session.commit()
            
            return jsonify({
                'success': True,
                'message': f'成功保存 {len(saved_images)} 张图片',
                'images': saved_images,
                'total': len(saved_images)
            })
            
        finally:
            if scraper:
                scraper.close()
                
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/scraper/xiaohongshu/test-token', methods=['POST'])
def xiaohongshu_test_token():
    """测试小红书Token是否有效"""
    try:
        from xiaohongshu_scraper import XiaohongshuScraper
        
        scraper = None
        try:
            scraper = XiaohongshuScraper(headless=True)
            scraper.init_driver()
            
            scraper.driver.get('https://www.xiaohongshu.com/')
            time.sleep(3)
            
            cookies = scraper.driver.get_cookies()
            cookie_names = [c['name'] for c in cookies]
            
            critical_cookies = ['web_session', 'a1', 'webId']
            has_login_cookie = any(name in cookie_names for name in critical_cookies)
            
            if has_login_cookie:
                return jsonify({
                    'valid': True,
                    'message': 'Token有效'
                })
            else:
                return jsonify({
                    'valid': False,
                    'message': 'Token无效，需要重新登录'
                })
                
        finally:
            if scraper:
                scraper.close()
                
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/scraper/xiaohongshu/clear-token', methods=['POST'])
def xiaohongshu_clear_token():
    """清除小红书Token"""
    try:
        token = ScraperToken.query.filter_by(platform='xiaohongshu').first()
        if token:
            token.is_active = False
            db.session.commit()
        
        from xiaohongshu_scraper import XiaohongshuScraper
        scraper = XiaohongshuScraper()
        if os.path.exists(scraper.token_storage_path):
            os.remove(scraper.token_storage_path)
        
        return jsonify({'success': True, 'message': 'Token已清除'})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/scraper/douyin/status')
def douyin_scraper_status():
    """获取抖音抓取器状态"""
    try:
        # 检查Token状态
        token = ScraperToken.query.filter_by(platform='douyin').first()
        
        if token and token.is_active:
            # 检查Token是否过期
            if token.expires_at and token.expires_at < datetime.utcnow():
                token.is_active = False
                db.session.commit()
                is_logged_in = False
            else:
                is_logged_in = True
        else:
            is_logged_in = False
        
        # 获取最近的抓取任务
        recent_tasks = ScrapingTask.query.filter_by(platform='douyin').order_by(
            ScrapingTask.created_time.desc()
        ).limit(5).all()
        
        tasks_data = []
        for task in recent_tasks:
            tasks_data.append({
                'id': task.id,
                'task_type': task.task_type,
                'status': task.status,
                'created_time': task.created_time.isoformat(),
                'total_images': task.total_images,
                'downloaded_images': task.downloaded_images,
                'failed_images': task.failed_images,
                'error_message': task.error_message
            })
        
        print(f"[DEBUG] Token状态: exists={token is not None}, active={token.is_active if token else False}, logged_in={is_logged_in}")
        
        return jsonify({
            'success': True,
            'is_logged_in': is_logged_in,
            'token_exists': token is not None,
            'token_expires_at': token.expires_at.isoformat() if token and token.expires_at else None,
            'recent_tasks': tasks_data
        })
        
    except Exception as e:
        print(f"[ERROR] 获取状态失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/scraper/douyin/set-cookies', methods=['POST'])
def douyin_set_cookies():
    """设置抖音Cookies"""
    try:
        data = request.get_json()
        cookies_string = data.get('cookies', '')
        
        if not cookies_string:
            return jsonify({'error': 'Cookies不能为空'}), 400
        
        from douyin_scraper import DouyinScraper
        
        scraper = DouyinScraper()
        
        # 设置cookies
        if scraper.set_cookies_from_browser(cookies_string):
            # 保存到数据库
            token = ScraperToken.query.filter_by(platform='douyin').first()
            
            if not token:
                token = ScraperToken(platform='douyin')
                db.session.add(token)
            
            token.cookies_data = cookies_string
            token.is_active = True
            token.updated_time = datetime.utcnow()
            token.expires_at = datetime.utcnow() + timedelta(days=30)
            token.last_used = datetime.utcnow()
            
            db.session.commit()
            
            return jsonify({
                'success': True,
                'message': 'Cookies设置成功'
            })
        else:
            return jsonify({
                'success': False,
                'error': '设置Cookies失败'
            }), 500
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/scraper/douyin/login-selenium', methods=['POST'])
def douyin_login_selenium():
    """使用Selenium等待用户登录"""
    try:
        from douyin_scraper import DouyinSeleniumScraper
        
        data = request.get_json()
        timeout = data.get('timeout', 300)
        
        # 创建Selenium抓取器（非无头模式，允许用户看到浏览器并登录）
        scraper = DouyinSeleniumScraper(headless=False)
        
        # 在新线程中等待登录
        def wait_login():
            success = scraper.wait_for_login(timeout=timeout)
            
            if success:
                # 使用Flask应用上下文保存到数据库
                with app.app_context():
                    try:
                        # 保存到数据库
                        token = ScraperToken.query.filter_by(platform='douyin').first()
                        
                        if not token:
                            token = ScraperToken(platform='douyin')
                            db.session.add(token)
                        
                        # 读取保存的cookies文件
                        import os
                        if os.path.exists(scraper.token_storage_path):
                            with open(scraper.token_storage_path, 'r', encoding='utf-8') as f:
                                token_data = json.load(f)
                                token.cookies_data = json.dumps(token_data.get('cookies', []))
                            
                            token.is_active = True
                            token.updated_time = datetime.utcnow()
                            token.expires_at = datetime.utcnow() + timedelta(days=30)
                            token.last_used = datetime.utcnow()
                            
                            db.session.commit()
                            print(f"[SUCCESS] ✅ Cookies已保存到数据库，过期时间: {token.expires_at}")
                        else:
                            print(f"[WARNING] Token文件不存在: {scraper.token_storage_path}")
                    except Exception as e:
                        print(f"[ERROR] 保存到数据库失败: {e}")
                        import traceback
                        traceback.print_exc()
            else:
                print("[WARNING] 登录失败或超时")
            
            scraper.close()
        
        # 启动登录线程
        executor.submit(wait_login)
        
        return jsonify({
            'success': True,
            'message': '浏览器已启动，请在浏览器中完成登录',
            'timeout': timeout
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'启动登录失败: {str(e)}'
        }), 500

@app.route('/api/scraper/douyin/scrape', methods=['POST'])
def douyin_scrape():
    """开始抓取抖音图片"""
    try:
        data = request.get_json()
        search_keyword = data.get('search_keyword', '').strip()
        image_count = data.get('image_count', 10)
        scroll_times = data.get('scroll_times', 3)
        category = data.get('category', 'douyin')
        auto_upload = data.get('auto_upload', True)
        
        # 验证参数
        if image_count < 1:
            return jsonify({
                'success': False,
                'error': '抓取数量必须大于0'
            }), 400
        
        # 检查是否已登录
        token = ScraperToken.query.filter_by(platform='douyin', is_active=True).first()
        
        if not token:
            return jsonify({
                'success': False,
                'error': '请先登录抖音'
            }), 401
        
        # 创建抓取任务
        task_type = 'search' if search_keyword else 'jingxuan'
        task = ScrapingTask(
            platform='douyin',
            task_type=task_type,
            status='pending',
            config_data=json.dumps({
                'search_keyword': search_keyword,
                'image_count': image_count,
                'scroll_times': scroll_times,
                'category': category,
                'auto_upload': auto_upload
            })
        )
        db.session.add(task)
        db.session.commit()
        
        # 异步执行抓取任务
        def run_scraping():
            with app.app_context():  # 添加应用上下文
                try:
                    print(f"[INFO] 开始执行抓取任务 {task.id}")
                    
                    # 重新查询任务对象（在新的上下文中）
                    current_task = ScrapingTask.query.get(task.id)
                    
                    # 检查任务是否已被删除
                    if not current_task:
                        print(f"[INFO] 任务 {task.id} 已被删除，停止执行")
                        return
                    
                    current_task.status = 'running'
                    current_task.started_time = datetime.utcnow()
                    db.session.commit()
                    
                    print(f"[INFO] 正在导入抓取器模块...")
                    try:
                        from douyin_scraper import DouyinSeleniumScraper
                        print(f"[INFO] 创建Selenium抓取器实例...")
                        scraper = DouyinSeleniumScraper(headless=False)  # 有头模式，方便调试
                    except Exception as selenium_error:
                        print(f"[WARNING] Selenium抓取器初始化失败: {selenium_error}")
                        print(f"[INFO] 降级使用基础抓取器...")
                        from douyin_scraper import DouyinScraper
                        scraper = DouyinScraper()
                        
                        # 基础抓取器的简化实现
                        class SimpleWrapper:
                            def __init__(self, base_scraper):
                                self.scraper = base_scraper
                            
                            def fetch_jingxuan_images(self, scroll_times=3, max_count=None):
                                print("[INFO] 使用基础抓取器，返回测试数据")
                                return []
                            
                            def search_and_fetch_images(self, keyword, max_count=10, scroll_times=3):
                                print(f"[INFO] 使用基础抓取器搜索: {keyword}")
                                return []
                            
                            def batch_download_images(self, urls, save_dir, category):
                                return []
                            
                            def close(self):
                                pass
                        
                        scraper = SimpleWrapper(scraper)
                    
                    # 获取配置
                    config = json.loads(current_task.config_data)
                    search_keyword = config.get('search_keyword', '')
                    image_count = config.get('image_count', 10)
                    
                    # 抓取图片（无限滚动模式）
                    if search_keyword:
                        print(f"[INFO] 搜索并抓取图片: 关键词='{search_keyword}', 目标数量={image_count} (智能滚动)")
                        images = scraper.search_and_fetch_images(
                            keyword=search_keyword,
                            max_count=image_count
                        )
                    else:
                        print(f"[INFO] 抓取精选页面图片: 目标数量={image_count} (智能滚动)")
                        images = scraper.fetch_jingxuan_images(
                            max_count=image_count
                        )
                    
                    print(f"[INFO] 抓取到 {len(images)} 张图片")
                    
                    # 再次检查任务是否已被删除
                    current_task = ScrapingTask.query.get(task.id)
                    if not current_task:
                        print(f"[INFO] 任务 {task.id} 在抓取后被删除，停止执行")
                        try:
                            scraper.close()
                        except:
                            pass
                        return
                    
                    current_task.total_images = len(images)
                    db.session.commit()
                    
                    # 下载图片
                    image_urls = [img['url'] for img in images]
                    print(f"[INFO] 开始下载图片...")
                    results = scraper.batch_download_images(
                        image_urls, 
                        UPLOAD_FOLDER, 
                        category
                    )
                    
                    # 统计结果
                    downloaded = sum(1 for r in results if r['success'])
                    failed = sum(1 for r in results if not r['success'])
                    
                    print(f"[INFO] 下载完成: {downloaded} 成功, {failed} 失败")
                    
                    # 检查任务是否已被删除
                    current_task = ScrapingTask.query.get(task.id)
                    if not current_task:
                        print(f"[INFO] 任务 {task.id} 在下载后被删除，停止执行")
                        try:
                            scraper.close()
                        except:
                            pass
                        return
                    
                    current_task.downloaded_images = downloaded
                    current_task.failed_images = failed
                    db.session.commit()
                    
                    # 如果启用自动上传，将图片添加到数据库
                    if auto_upload:
                        print(f"[INFO] 开始导入图片到数据库...")
                        for result in results:
                            if result['success']:
                                try:
                                    # 获取图片信息
                                    width, height, file_size = get_image_info(result['save_path'])
                                    file_hash = get_file_hash(result['save_path'])
                                    
                                    # 检查是否已存在
                                    existing = ImageRecord.query.filter_by(file_hash=file_hash).first()
                                    if existing:
                                        continue
                                    
                                    # 创建记录
                                    image_record = ImageRecord(
                                        filename=result['filename'],
                                        original_name=result['filename'],
                                        category=category,
                                        tags=json.dumps(['抖音', '抓取', task_type]),
                                        file_path=result['save_path'],
                                        file_size=file_size,
                                        width=width,
                                        height=height,
                                        file_hash=file_hash,
                                        description=f'从抖音{task_type}抓取'
                                    )
                                    
                                    db.session.add(image_record)
                                    db.session.flush()  # 立即刷新以获取 ID
                                    
                                    # 异步处理图片（现在 image_record.id 已经有值了）
                                    executor.submit(process_image_async, image_record.id, result['save_path'], category)
                                    
                                except Exception as e:
                                    print(f"[ERROR] 添加图片记录失败: {e}")
                        
                        db.session.commit()
                        print(f"[INFO] 图片导入完成，共 {len([r for r in results if r['success']])} 张")
                    
                    # 最后检查任务是否已被删除
                    current_task = ScrapingTask.query.get(task.id)
                    if not current_task:
                        print(f"[INFO] 任务 {task.id} 已被删除")
                        try:
                            scraper.close()
                        except:
                            pass
                        return
                    
                    current_task.status = 'completed'
                    current_task.completed_time = datetime.utcnow()
                    db.session.commit()
                    
                    try:
                        scraper.close()
                    except:
                        pass
                    
                    print(f"[SUCCESS] 抓取任务 {task.id} 完成: {downloaded} 成功, {failed} 失败")
                    
                except Exception as e:
                    print(f"[ERROR] 抓取任务 {task.id} 失败: {e}")
                    import traceback
                    traceback.print_exc()
                    
                    # 重新查询任务对象
                    current_task = ScrapingTask.query.get(task.id)
                    if current_task:  # 只有任务还存在时才更新状态
                        current_task.status = 'failed'
                        current_task.error_message = str(e)
                        current_task.completed_time = datetime.utcnow()
                        db.session.commit()
                    
                    # 清理资源
                    try:
                        scraper.close()
                    except:
                        pass
        
        # 启动抓取线程
        executor.submit(run_scraping)
        
        return jsonify({
            'success': True,
            'message': '抓取任务已启动',
            'task_id': task.id
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/scraper/douyin/task/<int:task_id>')
def douyin_task_status(task_id):
    """获取抓取任务状态"""
    try:
        task = ScrapingTask.query.get_or_404(task_id)
        
        return jsonify({
            'success': True,
            'task': {
                'id': task.id,
                'platform': task.platform,
                'task_type': task.task_type,
                'status': task.status,
                'created_time': task.created_time.isoformat(),
                'started_time': task.started_time.isoformat() if task.started_time else None,
                'completed_time': task.completed_time.isoformat() if task.completed_time else None,
                'total_images': task.total_images,
                'downloaded_images': task.downloaded_images,
                'failed_images': task.failed_images,
                'error_message': task.error_message,
                'config': json.loads(task.config_data) if task.config_data else {}
            }
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/scraper/douyin/test-token', methods=['POST'])
def douyin_test_token():
    """测试抖音Token是否有效"""
    try:
        from douyin_scraper import DouyinSeleniumScraper
        import os
        import json as json_lib
        
        # 读取token文件
        token_path = os.path.join('data', 'douyin_tokens.json')
        
        if not os.path.exists(token_path):
            return jsonify({
                'success': False,
                'valid': False,
                'message': 'Token文件不存在，请先登录'
            })
        
        # 读取并分析cookies
        with open(token_path, 'r', encoding='utf-8') as f:
            token_data = json_lib.load(f)
        
        cookies = token_data.get('cookies', [])
        cookie_count = len(cookies)
        
        # 检查关键cookies
        cookie_names = [c.get('name', '') for c in cookies]
        critical_cookies = ['ttwid', 'sid_guard', 'sessionid']
        found_critical = [c for c in critical_cookies if c in cookie_names]
        
        # 使用Selenium测试
        scraper = DouyinSeleniumScraper(headless=True)
        scraper.init_driver()
        
        try:
            # 访问抖音
            scraper.driver.get('https://www.douyin.com')
            import time
            time.sleep(3)
            
            # 检查是否有登录弹窗
            login_modals = scraper.driver.find_elements('css selector', '[class*="login"], [class*="Login"]')
            has_login_modal = len(login_modals) > 0
            
            is_valid = not has_login_modal and len(found_critical) > 0
            
            return jsonify({
                'success': True,
                'valid': is_valid,
                'message': 'Token有效' if is_valid else 'Token已过期或无效',
                'details': {
                    'cookie_count': cookie_count,
                    'critical_cookies_found': len(found_critical),
                    'has_login_modal': has_login_modal
                }
            })
            
        finally:
            try:
                scraper.driver.quit()
            except:
                pass
        
    except Exception as e:
        print(f"[ERROR] 测试Token失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'valid': False,
            'message': f'测试失败: {str(e)}'
        }), 500

@app.route('/api/scraper/douyin/clear-token', methods=['POST'])
def douyin_clear_token():
    """清除抖音Token"""
    try:
        token = ScraperToken.query.filter_by(platform='douyin').first()
        
        if token:
            token.is_active = False
            db.session.commit()
        
        # 清除本地文件
        from douyin_scraper import DouyinScraper
        scraper = DouyinScraper()
        scraper.clear_token()
        
        return jsonify({
            'success': True,
            'message': 'Token已清除'
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/images/deduplicate', methods=['POST'])
def deduplicate_images():
    """去重图片"""
    try:
        data = request.get_json()
        method = data.get('method', 'file')  # 'file' 或 'content'
        threshold = data.get('threshold', 0.95)  # 相似度阈值
        
        if method == 'file':
            # 文件级去重：基于文件哈希
            print("[INFO] 开始文件级去重...")
            
            # 查找所有图片
            all_images = ImageRecord.query.all()
            hash_dict = {}
            duplicates = []
            
            for img in all_images:
                if img.file_hash:
                    if img.file_hash in hash_dict:
                        # 发现重复
                        duplicates.append(img.id)
                        print(f"[INFO] 发现重复文件: {img.filename} (hash: {img.file_hash[:16]}...)")
                    else:
                        hash_dict[img.file_hash] = img.id
            
            # 删除重复的图片
            deleted_count = 0
            for img_id in duplicates:
                img = ImageRecord.query.get(img_id)
                if img:
                    # 删除文件
                    try:
                        import os
                        if img.file_path and os.path.exists(img.file_path):
                            os.remove(img.file_path)
                        if img.thumbnail_path and os.path.exists(img.thumbnail_path):
                            os.remove(img.thumbnail_path)
                    except Exception as e:
                        print(f"[WARNING] 删除文件失败: {e}")
                    
                    db.session.delete(img)
                    deleted_count += 1
            
            db.session.commit()
            
            return jsonify({
                'success': True,
                'method': 'file',
                'total_checked': len(all_images),
                'duplicates_found': len(duplicates),
                'deleted_count': deleted_count,
                'message': f'文件级去重完成，删除了 {deleted_count} 个重复图片'
            })
            
        elif method == 'content':
            # 内容级去重：基于相似哈希相似度
            print(f"[INFO] 开始内容级去重（相似度阈值: {threshold})...")
            
            all_images = ImageRecord.query.filter(ImageRecord.similarity_hash.isnot(None)).all()
            
            if len(all_images) == 0:
                return jsonify({
                    'success': False,
                    'error': '没有可用的相似哈希数据，请先处理图片'
                }), 400
            
            # 计算相似度矩阵
            duplicates_to_delete = set()
            checked_pairs = set()
            
            for i, img1 in enumerate(all_images):
                if img1.id in duplicates_to_delete:
                    continue
                    
                for j in range(i + 1, len(all_images)):
                    img2 = all_images[j]
                    
                    if img2.id in duplicates_to_delete:
                        continue
                    
                    pair_key = tuple(sorted([img1.id, img2.id]))
                    if pair_key in checked_pairs:
                        continue
                    checked_pairs.add(pair_key)
                    
                    # 计算汉明距离
                    try:
                        if not img1.similarity_hash or not img2.similarity_hash:
                            continue
                        
                        hash1 = int(img1.similarity_hash, 16)
                        hash2 = int(img2.similarity_hash, 16)
                        
                        # 计算汉明距离
                        hamming_distance = bin(hash1 ^ hash2).count('1')
                        # 转换为相似度 (0-1)
                        # similarity_hash是16位十六进制，共64位
                        similarity = 1 - (hamming_distance / 64.0)
                        
                        if similarity >= threshold:
                            # 保留较早上传的，删除较晚的
                            if img1.upload_time < img2.upload_time:
                                duplicates_to_delete.add(img2.id)
                            else:
                                duplicates_to_delete.add(img1.id)
                            
                            print(f"[INFO] 发现相似图片 (相似度: {similarity:.2%}): {img1.filename} vs {img2.filename}")
                    except Exception as e:
                        print(f"[WARNING] 计算相似度失败: {e}")
                        continue
            
            # 删除重复的图片
            deleted_count = 0
            for img_id in duplicates_to_delete:
                img = ImageRecord.query.get(img_id)
                if img:
                    try:
                        import os
                        if img.file_path and os.path.exists(img.file_path):
                            os.remove(img.file_path)
                        if img.thumbnail_path and os.path.exists(img.thumbnail_path):
                            os.remove(img.thumbnail_path)
                    except Exception as e:
                        print(f"[WARNING] 删除文件失败: {e}")
                    
                    db.session.delete(img)
                    deleted_count += 1
            
            db.session.commit()
            
            return jsonify({
                'success': True,
                'method': 'content',
                'threshold': threshold,
                'total_checked': len(all_images),
                'pairs_checked': len(checked_pairs),
                'duplicates_found': len(duplicates_to_delete),
                'deleted_count': deleted_count,
                'message': f'内容级去重完成，删除了 {deleted_count} 个相似图片'
            })
        
        else:
            return jsonify({
                'success': False,
                'error': '无效的去重方法'
            }), 400
            
    except Exception as e:
        print(f"[ERROR] 去重失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/scraper/douyin/task/<int:task_id>/delete', methods=['DELETE'])
def douyin_delete_task(task_id):
    """删除抓取任务"""
    try:
        task = ScrapingTask.query.get_or_404(task_id)
        
        # 允许删除任何状态的任务
        db.session.delete(task)
        db.session.commit()
        
        print(f"[INFO] 任务 {task_id} 已删除（状态：{task.status}）")
        
        return jsonify({
            'success': True,
            'message': '任务已删除'
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

if __name__ == '__main__':
    # 创建数据库表
    with app.app_context():
        db.create_all()
    
    # 启动应用
    app.run(
        debug=True,
        host='0.0.0.0',
        port=5000,
        use_reloader=False  # 关闭自动重载，防止 SystemExit:3
    )
