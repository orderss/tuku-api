# 随机图片API系统

一个功能强大、易于使用的图片管理和API服务系统，支持智能分类、标签管理、图片处理、用户交互等丰富功能。

## ✨ 功能特色

### 🌟 图片抓取（新功能）
- **多平台支持**：目前支持抖音精选页面抓取，后续可扩展更多平台
- **Token持久化**：首次登录后自动保存登录信息，30天内免登录
- **多种登录方式**：支持Cookies导入和浏览器自动登录
- **智能抓取**：自动滚动加载，批量下载图片
- **任务管理**：实时查看抓取进度和状态
- **自动去重**：基于哈希值自动过滤重复图片
- **自动分类**：抓取的图片自动归类并导入图库

### 🧠 智能分类
- 基于AI的智能图片分类
- 支持JK、洛丽塔、甜妹、二次元等多种风格
- 自动识别和建议分类

### 🎨 图片处理
- **缩略图生成**：多种尺寸自动生成
- **水印添加**：自定义文字水印，支持多种位置和透明度
- **格式转换**：支持PNG、JPG、WebP等格式互转
- **尺寸调整**：智能缩放，保持宽高比
- **滤镜效果**：模糊、锐化、亮度、对比度、饱和度、灰度、复古等

### 💖 用户交互
- **评分系统**：5星评分，实时统计
- **收藏功能**：个人收藏夹管理
- **下载统计**：记录下载次数
- **分享功能**：一键分享图片链接

### 📊 数据分析
- **访问统计**：详细的访问记录和分析
- **热门排行**：基于评分和访问量的热门图片
- **趋势分析**：7天热门趋势
- **重复检测**：基于相似性哈希的重复图片检测

### 🔍 搜索推荐
- **智能搜索**：支持关键词、标签、分类搜索
- **相似推荐**：基于标签和分类的相似图片推荐
- **个性化推荐**：热门、最新、随机、混合推荐算法
- **标签系统**：灵活的多标签管理

### 🖼️ 展示界面
- **瀑布流布局**：Pinterest风格的图片墙
- **网格布局**：整齐的网格展示
- **灯箱效果**：全屏图片浏览
- **响应式设计**：完美适配各种设备

## 🚀 快速开始

### 环境要求
- Python 3.8+
- SQLite 3
- 现代浏览器
- Chrome浏览器（使用图片抓取功能时需要）

### 安装步骤

1. **克隆项目**
```bash
git clone <repository-url>
cd 图库api
```

2. **安装依赖**
```bash
pip install -r requirements.txt
```

**注意**：如果需要使用图片抓取功能，请确保安装了Selenium相关依赖：
```bash
pip install selenium webdriver-manager
```

3. **运行应用**
```bash
python app.py
```

4. **访问系统**
- 主页：http://localhost:5000
- 图片墙：http://localhost:5000/gallery
- 管理后台：http://localhost:5000/admin
- 上传页面：http://localhost:5000/admin/upload
- 图片抓取：http://localhost:5000/scraper（新功能）
- API文档：http://localhost:5000/docs

> 💡 **使用图片抓取功能**：首次使用需要登录抖音账号，详细使用说明请查看 [SCRAPER_GUIDE.md](SCRAPER_GUIDE.md)

## 📁 项目结构

```
图库api/
├── app.py                 # 主应用文件
├── run.py                 # 启动脚本
├── config.py              # 配置文件
├── douyin_scraper.py      # 抖音抓取模块（新增）
├── requirements.txt       # Python依赖
├── README.md              # 项目说明
├── SCRAPER_GUIDE.md       # 抓取功能使用指南（新增）
├── templates/             # HTML模板
│   ├── base.html          # 基础模板
│   ├── index.html         # 首页
│   ├── gallery.html       # 图片墙
│   ├── admin.html         # 管理后台
│   ├── upload.html        # 上传页面
│   ├── scraper.html       # 图片抓取页面（新增）
│   └── api_docs.html      # API文档
├── images/                # 图片存储目录
│   ├── jk/                # JK制服分类
│   ├── lolita/            # 洛丽塔分类
│   ├── sweet/             # 甜妹分类
│   ├── douyin/            # 抖音抓取分类（新增）
│   └── ...                # 其他分类
├── thumbnails/            # 缩略图目录
├── data/                  # 数据存储目录（新增）
│   └── douyin_tokens.json # Token存储文件
├── watermarks/           # 水印文件目录
└── temp/                # 临时文件目录
```

## 🔧 API接口

### 基础信息
- **基础URL**：`http://localhost:5000`
- **响应格式**：JSON
- **支持格式**：PNG, JPG, JPEG, GIF, WebP, BMP
- **最大文件**：16MB

### 主要接口

#### 获取随机图片
```http
GET /api/random?category=jk&tags=可爱,甜美
```

#### 搜索图片
```http
GET /api/search?q=甜美&category=sweet&page=1
```

#### 上传图片
```http
POST /api/upload
Content-Type: multipart/form-data

file: [图片文件]
category: jk
tags: 可爱,制服
description: 可爱的JK制服照片
```

#### 图片处理
```http
# 获取缩略图
GET /api/image/{id}/thumbnail?size=medium

# 添加水印
POST /api/image/{id}/watermark
Content-Type: application/json
{
  "text": "图库API",
  "position": "bottom-right",
  "opacity": 0.5
}

# 调整尺寸
POST /api/image/{id}/resize
Content-Type: application/json
{
  "width": 800,
  "height": 600,
  "maintain_ratio": true
}
```

#### 用户交互
```http
# 评分图片
POST /api/image/{id}/rate
Content-Type: application/json
{
  "rating": 5
}

# 收藏图片
POST /api/image/{id}/favorite

# 下载图片
GET /api/image/{id}/download
```

### 完整API文档
访问 http://localhost:5000/docs 查看完整的API文档和使用示例。

## 🎯 使用场景

### 个人用途
- **图片收藏**：整理和管理个人图片收藏
- **壁纸库**：创建个人壁纸库，随机获取壁纸
- **摄影作品**：展示和分享摄影作品

### 开发用途
- **占位图片**：为开发项目提供测试图片
- **图片API**：为其他应用提供图片服务
- **内容管理**：作为CMS的图片管理模块

### 商业用途
- **素材库**：构建图片素材库系统
- **内容分发**：图片内容分发网络
- **社区平台**：图片社区和分享平台

## 🛠️ 技术栈

### 后端技术
- **Flask**：轻量级Web框架
- **SQLAlchemy**：ORM数据库操作
- **Pillow**：图片处理库
- **OpenCV**：计算机视觉库
- **scikit-learn**：机器学习库

### 前端技术
- **Bootstrap 5**：响应式UI框架
- **Font Awesome**：图标库
- **AOS**：动画库
- **原生JavaScript**：交互逻辑

### 数据库
- **SQLite**：轻量级数据库
- **支持扩展**：MySQL、PostgreSQL等

## 📈 性能优化

### 图片优化
- **异步处理**：上传后异步生成缩略图和提取信息
- **多尺寸缩略图**：预生成多种尺寸缩略图
- **格式优化**：自动选择最优图片格式

### 缓存策略
- **静态文件缓存**：图片文件浏览器缓存
- **数据库查询缓存**：热门数据内存缓存
- **API响应缓存**：常用接口响应缓存

### 并发处理
- **线程池**：异步处理图片任务
- **连接池**：数据库连接复用
- **负载均衡**：支持多实例部署

## 🔒 安全特性

### 文件安全
- **格式验证**：严格的文件格式检查
- **大小限制**：防止大文件攻击
- **路径安全**：防止路径遍历攻击

### 访问控制
- **IP限制**：基于IP的访问频率限制
- **CORS配置**：跨域访问控制
- **输入验证**：严格的参数验证

## 🚀 部署指南

### 开发环境
```bash
# 安装依赖
pip install -r requirements.txt

# 运行开发服务器
python app.py
```

### 生产环境
```bash
# 使用Gunicorn部署
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app:app

# 使用Docker部署
docker build -t image-api .
docker run -p 5000:5000 -v ./images:/app/images image-api

# 使用Nginx反向代理
# 配置Nginx转发到Gunicorn
```

### 环境变量
```bash
# 数据库配置
DATABASE_URL=sqlite:///image_api.db

# 文件存储
UPLOAD_FOLDER=images
THUMBNAIL_FOLDER=thumbnails

# 安全配置
SECRET_KEY=your-secret-key-here
```

## 🤝 贡献指南

欢迎提交Issue和Pull Request！

### 开发流程
1. Fork项目
2. 创建功能分支
3. 提交更改
4. 发起Pull Request

### 代码规范
- 遵循PEP 8代码风格
- 添加必要的注释和文档
- 编写单元测试

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情。

## 🙏 致谢

感谢以下开源项目：
- [Flask](https://flask.palletsprojects.com/) - Web框架
- [Pillow](https://pillow.readthedocs.io/) - 图片处理
- [Bootstrap](https://getbootstrap.com/) - UI框架
- [Font Awesome](https://fontawesome.com/) - 图标库

## 📞 联系方式

如有问题或建议，请通过以下方式联系：
- 提交Issue：[GitHub Issues](https://github.com/your-repo/issues)
- 邮箱：your-email@example.com

---

⭐ 如果这个项目对你有帮助，请给个Star支持一下！
