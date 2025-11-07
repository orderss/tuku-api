#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
抖音图片抓取模块
功能：抓取抖音精选页面图片，支持Token持久化登录
"""

import os
import json
import time
import hashlib
import requests
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from urllib.parse import urlparse, parse_qs
import re

class DouyinScraper:
    """抖音图片抓取器"""
    
    def __init__(self, token_storage_path='data/douyin_tokens.json'):
        """
        初始化抖音抓取器
        
        Args:
            token_storage_path: Token存储路径
        """
        self.base_url = 'https://www.douyin.com'
        self.api_base = 'https://www.douyin.com/aweme/v1'
        self.token_storage_path = token_storage_path
        self.session = requests.Session()
        
        # 设置请求头
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Origin': 'https://www.douyin.com',
            'Referer': 'https://www.douyin.com/jingxuan',
            'Connection': 'keep-alive',
            'Sec-Fetch-Dest': 'empty',
            'Sec-Fetch-Mode': 'cors',
            'Sec-Fetch-Site': 'same-origin',
        }
        
        # 确保Token存储目录存在
        os.makedirs(os.path.dirname(token_storage_path) if os.path.dirname(token_storage_path) else 'data', exist_ok=True)
        
        # 加载已保存的Token
        self.load_token()
    
    def load_token(self) -> bool:
        """
        从本地加载Token
        
        Returns:
            bool: 是否成功加载Token
        """
        try:
            if os.path.exists(self.token_storage_path):
                with open(self.token_storage_path, 'r', encoding='utf-8') as f:
                    token_data = json.load(f)
                    
                    # 检查Token是否过期（这里假设Token有效期为30天）
                    if 'timestamp' in token_data:
                        token_age = time.time() - token_data['timestamp']
                        if token_age > 30 * 24 * 3600:  # 30天
                            print("Token已过期，需要重新登录")
                            return False
                    
                    # 恢复cookies
                    if 'cookies' in token_data:
                        for cookie in token_data['cookies']:
                            self.session.cookies.set(**cookie)
                    
                    # 恢复headers中的token
                    if 'headers' in token_data:
                        self.headers.update(token_data['headers'])
                    
                    print("成功加载已保存的Token")
                    return True
        except Exception as e:
            print(f"加载Token失败: {e}")
        
        return False
    
    def save_token(self, cookies_dict: dict = None, headers_dict: dict = None):
        """
        保存Token到本地
        
        Args:
            cookies_dict: 要保存的cookies字典
            headers_dict: 要保存的headers字典
        """
        try:
            token_data = {
                'timestamp': time.time(),
                'cookies': [],
                'headers': {}
            }
            
            # 保存cookies
            if cookies_dict:
                for name, value in cookies_dict.items():
                    token_data['cookies'].append({
                        'name': name,
                        'value': value,
                        'domain': '.douyin.com'
                    })
            else:
                # 从session中提取cookies
                for cookie in self.session.cookies:
                    token_data['cookies'].append({
                        'name': cookie.name,
                        'value': cookie.value,
                        'domain': cookie.domain,
                        'path': cookie.path
                    })
            
            # 保存重要的headers
            if headers_dict:
                token_data['headers'] = headers_dict
            
            # 写入文件
            with open(self.token_storage_path, 'w', encoding='utf-8') as f:
                json.dump(token_data, f, indent=2, ensure_ascii=False)
            
            print(f"Token已保存到: {self.token_storage_path}")
            
        except Exception as e:
            print(f"保存Token失败: {e}")
    
    def set_cookies_from_browser(self, cookies_string: str):
        """
        从浏览器复制的cookie字符串设置cookies
        
        Args:
            cookies_string: 从浏览器开发者工具复制的cookie字符串
        """
        try:
            cookies_dict = {}
            for item in cookies_string.split(';'):
                item = item.strip()
                if '=' in item:
                    key, value = item.split('=', 1)
                    cookies_dict[key.strip()] = value.strip()
                    self.session.cookies.set(key.strip(), value.strip(), domain='.douyin.com')
            
            # 保存Token
            self.save_token(cookies_dict=cookies_dict)
            
            print("Cookies设置成功")
            return True
            
        except Exception as e:
            print(f"设置Cookies失败: {e}")
            return False
    
    def is_logged_in(self) -> bool:
        """
        检查是否已登录
        
        Returns:
            bool: 是否已登录
        """
        try:
            # 尝试访问需要登录的接口
            response = self.session.get(
                'https://www.douyin.com/jingxuan',
                headers=self.headers,
                timeout=10
            )
            
            # 检查是否返回登录页面或需要登录的标识
            if response.status_code == 200:
                # 这里可以根据实际响应判断是否已登录
                # 例如检查是否包含用户信息等
                return 'uid' in self.session.cookies.get_dict()
            
            return False
            
        except Exception as e:
            print(f"检查登录状态失败: {e}")
            return False
    
    def fetch_jingxuan_content(self, page: int = 1, count: int = 20) -> List[Dict]:
        """
        抓取精选页面内容
        
        Args:
            page: 页码
            count: 每页数量
            
        Returns:
            List[Dict]: 内容列表
        """
        try:
            # 构建请求URL
            url = f'{self.base_url}/jingxuan'
            
            params = {
                'page': page,
                'count': count
            }
            
            response = self.session.get(
                url,
                headers=self.headers,
                params=params,
                timeout=15
            )
            
            if response.status_code == 200:
                # 这里需要根据实际返回的HTML结构解析
                # 由于抖音页面是动态加载的，可能需要使用Selenium
                print("成功获取精选页面内容")
                return self._parse_html_content(response.text)
            else:
                print(f"获取失败，状态码: {response.status_code}")
                return []
                
        except Exception as e:
            print(f"抓取精选内容失败: {e}")
            return []
    
    def _parse_html_content(self, html: str) -> List[Dict]:
        """
        解析HTML内容，提取图片信息
        
        Args:
            html: HTML内容
            
        Returns:
            List[Dict]: 解析出的内容列表
        """
        contents = []
        
        try:
            # 使用正则表达式提取图片URL
            # 这里是示例，实际需要根据抖音的HTML结构调整
            img_pattern = r'<img[^>]+src=["\']([^"\']+)["\']'
            images = re.findall(img_pattern, html)
            
            for img_url in images:
                if img_url and (img_url.startswith('http') or img_url.startswith('//')):
                    # 处理相对URL
                    if img_url.startswith('//'):
                        img_url = 'https:' + img_url
                    
                    contents.append({
                        'type': 'image',
                        'url': img_url,
                        'source': 'douyin_jingxuan',
                        'timestamp': datetime.now().isoformat()
                    })
            
            # 提取视频封面
            video_cover_pattern = r'"cover":\s*"([^"]+)"'
            video_covers = re.findall(video_cover_pattern, html)
            
            for cover_url in video_covers:
                if cover_url and cover_url.startswith('http'):
                    contents.append({
                        'type': 'video_cover',
                        'url': cover_url,
                        'source': 'douyin_jingxuan',
                        'timestamp': datetime.now().isoformat()
                    })
            
        except Exception as e:
            print(f"解析HTML内容失败: {e}")
        
        return contents
    
    def download_image(self, image_url: str, save_path: str) -> Tuple[bool, str]:
        """
        下载图片
        
        Args:
            image_url: 图片URL
            save_path: 保存路径
            
        Returns:
            Tuple[bool, str]: (是否成功, 错误信息)
        """
        try:
            # 确保保存目录存在
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            
            # 下载图片
            response = self.session.get(
                image_url,
                headers=self.headers,
                timeout=30,
                stream=True
            )
            
            if response.status_code == 200:
                with open(save_path, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                
                print(f"图片下载成功: {save_path}")
                return True, ""
            else:
                error_msg = f"下载失败，状态码: {response.status_code}"
                print(error_msg)
                return False, error_msg
                
        except Exception as e:
            error_msg = f"下载图片失败: {e}"
            print(error_msg)
            return False, error_msg
    
    def batch_download_images(self, image_urls: List[str], save_dir: str, 
                             category: str = 'douyin') -> List[Dict]:
        """
        批量下载图片
        
        Args:
            image_urls: 图片URL列表
            save_dir: 保存目录
            category: 分类
            
        Returns:
            List[Dict]: 下载结果列表
        """
        results = []
        save_category_dir = os.path.join(save_dir, category)
        
        for idx, url in enumerate(image_urls):
            try:
                # 生成文件名
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                url_hash = hashlib.md5(url.encode()).hexdigest()[:8]
                filename = f"douyin_{timestamp}_{url_hash}_{idx}.jpg"
                save_path = os.path.join(save_category_dir, filename)
                
                # 下载图片
                success, error = self.download_image(url, save_path)
                
                results.append({
                    'url': url,
                    'filename': filename,
                    'save_path': save_path,
                    'success': success,
                    'error': error if not success else None,
                    'category': category
                })
                
                # 添加延迟，避免请求过快
                time.sleep(0.5)
                
            except Exception as e:
                results.append({
                    'url': url,
                    'success': False,
                    'error': str(e)
                })
        
        return results
    
    def get_login_qr_code(self) -> Optional[str]:
        """
        获取登录二维码
        
        Returns:
            Optional[str]: 二维码URL或None
        """
        try:
            # 这里需要实现获取抖音登录二维码的逻辑
            # 由于抖音的登录机制复杂，建议使用Selenium自动化
            print("获取登录二维码功能需要进一步实现")
            return None
            
        except Exception as e:
            print(f"获取登录二维码失败: {e}")
            return None
    
    def clear_token(self):
        """清除保存的Token"""
        try:
            if os.path.exists(self.token_storage_path):
                os.remove(self.token_storage_path)
                print("Token已清除")
            
            self.session.cookies.clear()
            
        except Exception as e:
            print(f"清除Token失败: {e}")


# 使用Selenium的增强版抓取器（需要浏览器支持）
try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.chrome.options import Options
    
    class DouyinSeleniumScraper(DouyinScraper):
        """使用Selenium的抖音抓取器（支持动态页面）"""
        
        def __init__(self, token_storage_path='data/douyin_tokens.json', headless=True):
            """
            初始化Selenium抓取器
            
            Args:
                token_storage_path: Token存储路径
                headless: 是否使用无头模式
            """
            super().__init__(token_storage_path)
            
            self.headless = headless
            self.driver = None
            
        def init_driver(self):
            """初始化浏览器驱动"""
            if self.driver:
                return
            
            try:
                chrome_options = Options()
                
                if self.headless:
                    chrome_options.add_argument('--headless=new')  # 使用新的headless模式
                
                chrome_options.add_argument('--no-sandbox')
                chrome_options.add_argument('--disable-dev-shm-usage')
                chrome_options.add_argument('--disable-gpu')
                chrome_options.add_argument('--disable-blink-features=AutomationControlled')
                chrome_options.add_argument(f'user-agent={self.headers["User-Agent"]}')
                chrome_options.add_argument('--window-size=1920,1080')
                chrome_options.add_argument('--ignore-certificate-errors')
                chrome_options.add_argument('--ignore-ssl-errors')
                
                # 性能优化：加快启动速度
                chrome_options.add_argument('--disable-extensions')  # 禁用扩展
                chrome_options.add_argument('--disable-plugins')  # 禁用插件
                chrome_options.add_argument('--disable-infobars')  # 禁用信息栏
                chrome_options.add_argument('--disable-notifications')  # 禁用通知
                chrome_options.add_argument('--disable-popup-blocking')  # 禁用弹窗拦截
                
                # 添加实验性选项
                chrome_options.add_experimental_option('excludeSwitches', ['enable-automation', 'enable-logging'])
                chrome_options.add_experimental_option('useAutomationExtension', False)
                
                print("[INFO] 正在初始化Chrome浏览器...")
                self.driver = webdriver.Chrome(options=chrome_options)
                print("[INFO] Chrome浏览器初始化成功")
                
                # 设置页面加载超时
                self.driver.set_page_load_timeout(30)
                
                # 加载已保存的cookies
                if os.path.exists(self.token_storage_path):
                    print("[INFO] 加载保存的cookies...")
                    self.driver.get('https://www.douyin.com')
                    time.sleep(2)
                    
                    with open(self.token_storage_path, 'r', encoding='utf-8') as f:
                        token_data = json.load(f)
                        if 'cookies' in token_data:
                            cookie_count = 0
                            failed_count = 0
                            for cookie in token_data['cookies']:
                                try:
                                    # Selenium需要特定的cookie格式
                                    # 必需字段：name, value, domain
                                    cookie_to_add = {
                                        'name': cookie.get('name'),
                                        'value': cookie.get('value'),
                                        'domain': cookie.get('domain', '.douyin.com')
                                    }
                                    # 可选字段
                                    if 'path' in cookie:
                                        cookie_to_add['path'] = cookie['path']
                                    if 'secure' in cookie:
                                        cookie_to_add['secure'] = cookie['secure']
                                    if 'httpOnly' in cookie:
                                        cookie_to_add['httpOnly'] = cookie['httpOnly']
                                    if 'expiry' in cookie:
                                        cookie_to_add['expiry'] = cookie['expiry']
                                    
                                    self.driver.add_cookie(cookie_to_add)
                                    cookie_count += 1
                                    print(f"[DEBUG] 成功添加cookie: {cookie['name'][:30]}...")
                                except Exception as e:
                                    failed_count += 1
                                    print(f"[WARNING] 添加cookie失败 [{cookie.get('name', 'unknown')[:30]}]: {e}")
                            
                            print(f"[INFO] Cookie加载结果: 成功 {cookie_count} 个, 失败 {failed_count} 个")
                    
                    # 刷新页面使cookies生效
                    print("[INFO] 刷新页面使cookies生效...")
                    self.driver.refresh()
                    time.sleep(2)
                
                print("浏览器驱动初始化成功")
                
            except Exception as e:
                print(f"初始化浏览器驱动失败: {e}")
        
        def wait_for_login(self, timeout=300):
            """
            等待用户登录
            
            Args:
                timeout: 超时时间（秒）
                
            Returns:
                bool: 是否成功登录
            """
            try:
                self.init_driver()
                
                # 访问登录页面
                self.driver.get('https://www.douyin.com/jingxuan')
                
                print("请在浏览器中完成登录...")
                print(f"等待登录（最多等待{timeout}秒）...")
                
                start_time = time.time()
                
                while time.time() - start_time < timeout:
                    # 检查是否已登录（检查是否存在关键cookies）
                    cookies = self.driver.get_cookies()
                    cookie_names = [c['name'] for c in cookies]
                    
                    # 检查关键登录cookies
                    critical_cookies = ['sessionid', 'sid_guard', 'uid_tt', 'sessionid_ss']
                    has_login_cookie = any(name in cookie_names for name in critical_cookies)
                    
                    # 同时检查是否没有登录弹窗
                    try:
                        login_modals = self.driver.find_elements(By.CSS_SELECTOR, '[class*="login"], [class*="Login"]')
                        has_login_modal = len(login_modals) > 0
                    except:
                        has_login_modal = False
                    
                    if has_login_cookie and not has_login_modal:
                        print(f"检测到登录成功！找到cookies: {[c for c in critical_cookies if c in cookie_names]}")
                        
                        # 保存cookies
                        self.save_token_from_selenium()
                        print(f"Cookies已保存到: {self.token_storage_path}")
                        
                        return True
                    
                    time.sleep(2)
                
                print("登录超时")
                return False
                
            except Exception as e:
                print(f"等待登录失败: {e}")
                return False
        
        def _convert_to_hd_url(self, url):
            """
            转换图片URL为高清版本
            
            抖音图片URL格式示例：
            - 原始: https://p3.douyinpic.com/xxx~tplv-dy-resize-origshort-autoq-75:330.jpeg
            - 高清: https://p3.douyinpic.com/xxx~tplv-dy-resize-origshort-autoq-100:0.jpeg
            
            或：
            - 原始: https://p3.douyinpic.com/xxx~tplv-resize:640:0.jpeg
            - 高清: https://p3.douyinpic.com/xxx~tplv-resize:0:0.jpeg
            """
            try:
                # 移除尺寸限制，获取原图
                # 将 resize:xxx:xxx 改为 resize:0:0 或更大的尺寸
                import re
                
                # 方法1: 替换 autoq-75 为 autoq-100（提高质量）
                if 'autoq-' in url:
                    url = re.sub(r'autoq-\d+', 'autoq-100', url)
                
                # 方法2: 替换尺寸限制为原图
                # ~tplv-dy-resize-origshort-autoq-XX:YYY -> ~tplv-dy-resize-origshort-autoq-XX:0
                if ':' in url and url.split('.')[-1] in ['jpeg', 'jpg', 'png', 'webp']:
                    # 获取最后一个冒号后的数字，替换为0（表示原图）
                    url = re.sub(r':(\d+)\.(jpeg|jpg|png|webp)', r':0.\2', url)
                
                # 方法3: 如果URL包含 resize，确保尺寸为原图
                if 'resize' in url:
                    # 将所有尺寸参数替换为2400（抖音支持的较大尺寸）
                    url = re.sub(r'resize:\d+:\d+', 'resize:2400:2400', url)
                
                return url
            except Exception as e:
                print(f"[WARNING] 转换高清URL失败: {e}，使用原URL")
                return url
        
        def save_token_from_selenium(self):
            """从Selenium保存Token"""
            try:
                cookies = self.driver.get_cookies()
                
                token_data = {
                    'timestamp': time.time(),
                    'cookies': cookies,
                    'headers': {}
                }
                
                with open(self.token_storage_path, 'w', encoding='utf-8') as f:
                    json.dump(token_data, f, indent=2, ensure_ascii=False)
                
                print("Token已保存")
                
            except Exception as e:
                print(f"保存Token失败: {e}")
        
        def fetch_jingxuan_images(self, scroll_times=3, max_count=None) -> List[Dict]:
            """
            抓取精选页面图片
            
            Args:
                scroll_times: 滚动次数（加载更多内容）
                max_count: 最大抓取数量，None表示不限制
                
            Returns:
                List[Dict]: 图片信息列表
            """
            try:
                self.init_driver()
                
                # 访问精选页面
                self.driver.get('https://www.douyin.com/jingxuan')
                
                # 等待页面加载
                time.sleep(3)
                
                # 检查登录状态（init_driver已经加载过cookies了）
                try:
                    cookies = self.driver.get_cookies()
                    cookie_names = [c['name'] for c in cookies]
                    critical_cookies = ['sessionid', 'sid_guard', 'uid_tt']
                    has_login_cookies = any(name in cookie_names for name in critical_cookies)
                    
                    if has_login_cookies:
                        print(f"[SUCCESS] ✅ 已检测到登录状态 (cookies: {[c for c in critical_cookies if c in cookie_names]})")
                    else:
                        print(f"[WARNING] ⚠️ 未检测到登录cookies，请确保已登录")
                        login_modal = self.driver.find_elements(By.CSS_SELECTOR, '[class*="login"], [class*="Login"]')
                        if login_modal:
                            print(f"[WARNING] 检测到登录弹窗，等待30秒让您手动登录...")
                            time.sleep(30)
                except Exception as e:
                    print(f"[WARNING] 登录状态检查失败: {e}")
                    pass
                
                images = []
                seen_urls = set()
                
                # 滚动页面加载更多内容
                print(f"[INFO] 开始查找图文内容...")
                
                # 无限滚动直到收集到目标数量
                scroll_count = 0
                no_new_content_count = 0
                max_no_new_content = 5
                prev_image_count = 0
                
                while not max_count or len(images) < max_count:
                    scroll_count += 1
                    
                    print(f"[INFO] 第 {scroll_count} 次滚动... (已收集 {len(images)}/{max_count if max_count else '无限'})")
                    
                    # 滚动到页面底部（检测懒加载）
                    current_height = self.driver.execute_script("return document.body.scrollHeight")
                    self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                    time.sleep(2)
                    
                    # 检查是否加载了新内容
                    new_height = self.driver.execute_script("return document.body.scrollHeight")
                    if new_height > current_height:
                        print(f"[INFO] 页面高度增加: {current_height} -> {new_height}")
                        time.sleep(3)
                    else:
                        print(f"[WARNING] 页面高度未变化，可能已到底部")
                        time.sleep(1)
                    
                    # 查找所有图片元素（提高尺寸要求）
                    img_elements = self.driver.find_elements(By.TAG_NAME, 'img')
                    print(f"[DEBUG] 页面共有 {len(img_elements)} 个图片元素")
                    
                    for img in img_elements:
                        # 如果已达到目标数量，停止收集
                        if max_count and len(images) >= max_count:
                            break
                        
                        try:
                            src = img.get_attribute('src')
                            if not src or 'http' not in src:
                                continue
                            
                            # 只抓取抖音/字节跳动的图片
                            if not ('douyin' in src or 'bytedance' in src):
                                continue
                            
                            print(f"[DEBUG] 检查图片URL: {src[:100]}...")
                            
                            # 过滤小图标和头像
                            if 'avatar' in src.lower():
                                print(f"[SKIP] 跳过头像")
                                continue
                            
                            # 跳过小尺寸图片
                            if any(size in src for size in ['50x50', '100x100', '150x150', '200x200', '300x300']):
                                print(f"[SKIP] 跳过小尺寸URL标识")
                                continue
                            
                            # 跳过视频封面和广告相关图片
                            skip_keywords = [
                                'webcast',  # 直播相关
                                'image-cut',  # 裁剪图片（通常是视频截图）
                                'tplv-qz53',  # 特定的视频截图格式
                                'dy-360p',  # 低质量视频截图
                                'dy-cropcenter',  # 裁剪图片
                                'aweme-avatar',  # 头像
                            ]
                            
                            if any(keyword in src for keyword in skip_keywords):
                                print(f"[SKIP] 跳过视频/广告相关图片")
                                continue
                            
                            # 获取图片的实际尺寸（提高要求）
                            try:
                                natural_width = self.driver.execute_script("return arguments[0].naturalWidth;", img)
                                natural_height = self.driver.execute_script("return arguments[0].naturalHeight;", img)
                                
                                print(f"[DEBUG] 图片尺寸: {natural_width}x{natural_height}")
                                
                                if natural_width and natural_height:
                                    # 提高尺寸要求：至少500x500，排除低质量图片
                                    if int(natural_width) < 500 or int(natural_height) < 500:
                                        print(f"[SKIP] 尺寸太小: {natural_width}x{natural_height}")
                                        continue
                                    
                                    # 过滤宽高比异常的图片（视频截图通常是16:9或类似比例）
                                    aspect_ratio = int(natural_width) / int(natural_height)
                                    # 排除16:9 (1.77)左右的比例，这通常是视频截图
                                    if 1.6 <= aspect_ratio <= 1.9:
                                        print(f"[SKIP] 疑似视频截图比例: {aspect_ratio:.2f}")
                                        continue
                                    # 排除极端比例
                                    if aspect_ratio > 3 or aspect_ratio < 0.5:
                                        print(f"[SKIP] 宽高比异常: {aspect_ratio:.2f}")
                                        continue
                            except Exception as e:
                                print(f"[WARNING] 无法获取尺寸: {e}")
                                pass
                            
                            # 转换为高清图片URL
                            hd_url = self._convert_to_hd_url(src)
                            
                            # 去重
                            if hd_url not in seen_urls:
                                seen_urls.add(hd_url)
                                images.append({
                                    'url': hd_url,
                                    'source': 'douyin_jingxuan',
                                    'timestamp': datetime.now().isoformat()
                                })
                                print(f"[SUCCESS] ✅ 已收集 {len(images)}/{max_count if max_count else '无限'} 张图片")
                        except Exception as e:
                            print(f"[ERROR] 处理图片失败: {e}")
                            pass
                    
                    # 检查是否有新内容
                    current_image_count = len(images)
                    
                    if current_image_count == prev_image_count:
                        no_new_content_count += 1
                        print(f"[WARNING] 第 {no_new_content_count} 次未发现新内容")
                        
                        if no_new_content_count >= max_no_new_content:
                            print(f"[INFO] 连续 {max_no_new_content} 次未发现新内容，可能已到底部")
                            print(f"[INFO] 停止滚动，共收集 {len(images)} 张图片")
                            break
                    else:
                        no_new_content_count = 0  # 有新内容，重置计数器
                        prev_image_count = current_image_count
                    
                    # 如果已达到目标数量，退出循环
                    if max_count and len(images) >= max_count:
                        print(f"[SUCCESS] ✅ 已收集到目标数量 {max_count} 张图片")
                        break
                
                print(f"成功抓取 {len(images)} 张图片")
                
                return images[:max_count] if max_count else images
                
            except Exception as e:
                print(f"抓取图片失败: {e}")
                return []
        
        def _handle_captcha(self, wait_time=30, max_attempts=3):
            """
            处理验证码弹窗
            
            Args:
                wait_time: 如果无法自动关闭，等待用户手动处理的时间（秒）
                max_attempts: 最大尝试次数
            
            Returns:
                bool: 验证码是否已处理（消失或关闭）
            """
            for attempt in range(max_attempts):
                try:
                    # 检查是否有验证码弹窗
                    captcha_selectors = [
                        '.vc-captcha-verify-visibility[style*="visible"]',
                        '.captcha-bar',
                        '.verify-image-whirl',
                        '.vc-captcha-verify-visibility',
                        '[class*="captcha"][class*="verify"]'
                    ]
                    
                    captcha_visible = []
                    for selector in captcha_selectors:
                        try:
                            elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                            for elem in elements:
                                try:
                                    # 检查元素是否真的可见
                                    if elem.is_displayed():
                                        style = elem.get_attribute('style') or ''
                                        # 检查style中是否有visible或display属性
                                        if 'visible' in style.lower() or 'display: none' not in style.lower():
                                            captcha_visible.append(elem)
                                except:
                                    continue
                        except:
                            continue
                    
                    if not captcha_visible:
                        if attempt == 0:
                            print(f"[INFO] 未检测到验证码")
                        else:
                            print(f"[SUCCESS] ✅ 验证码已处理")
                        return True
                    
                    print(f"[WARNING] ⚠️ 检测到验证码！(尝试 {attempt + 1}/{max_attempts})")
                    
                    # 方法1: 尝试点击关闭按钮
                    close_clicked = False
                    close_selectors = [
                        '.vc-captcha-close-btn',
                        '.captcha_verify_bar--close',
                        '[class*="close"][class*="captcha"]',
                        'button[class*="close"]',
                        '[role="button"][class*="close"]'
                    ]
                    
                    for selector in close_selectors:
                        try:
                            close_buttons = self.driver.find_elements(By.CSS_SELECTOR, selector)
                            for btn in close_buttons:
                                try:
                                    if btn.is_displayed():
                                        print(f"[INFO] 尝试点击验证码关闭按钮...")
                                        # 使用JavaScript点击，确保能点击到
                                        self.driver.execute_script("arguments[0].click();", btn)
                                        time.sleep(2)
                                        
                                        # 检查验证码是否消失
                                        captcha_after = self.driver.find_elements(By.CSS_SELECTOR, '.vc-captcha-verify-visibility[style*="visible"]')
                                        if not captcha_after:
                                            print(f"[SUCCESS] ✅ 验证码已关闭")
                                            close_clicked = True
                                            return True
                                except Exception as e:
                                    continue
                        except:
                            continue
                    
                    # 方法2: 如果无法关闭，尝试刷新验证码（可能有助于绕过某些验证）
                    if not close_clicked:
                        try:
                            refresh_buttons = self.driver.find_elements(By.CSS_SELECTOR, '.vc-captcha-refresh, [class*="refresh"][class*="captcha"]')
                            for btn in refresh_buttons:
                                try:
                                    if btn.is_displayed():
                                        print(f"[INFO] 尝试刷新验证码...")
                                        self.driver.execute_script("arguments[0].click();", btn)
                                        time.sleep(2)
                                except:
                                    continue
                        except:
                            pass
                    
                    # 方法3: 如果前两种方法都失败，等待用户手动处理
                    if not close_clicked:
                        print(f"[INFO] 无法自动关闭验证码，等待 {wait_time} 秒，请手动完成验证码...")
                        print(f"[TIP] 提示：如果验证码遮挡了页面元素，可以尝试拖动滑块完成拼图，或关闭验证码窗口")
                        time.sleep(wait_time)
                        
                        # 再次检查验证码是否消失
                        captcha_after = []
                        for selector in captcha_selectors:
                            try:
                                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                                for elem in elements:
                                    try:
                                        if elem.is_displayed():
                                            captcha_after.append(elem)
                                    except:
                                        continue
                            except:
                                continue
                        
                        if not captcha_after:
                            print(f"[SUCCESS] ✅ 验证码已处理")
                            return True
                        else:
                            print(f"[WARNING] 验证码仍然存在...")
                            if attempt < max_attempts - 1:
                                print(f"[INFO] 继续等待 {wait_time // 2} 秒...")
                                time.sleep(wait_time // 2)
                
                except Exception as e:
                    print(f"[WARNING] 验证码处理异常: {e}")
                    if attempt < max_attempts - 1:
                        time.sleep(5)
            
            print(f"[WARNING] ⚠️ 验证码处理超时，但继续执行后续操作...")
            return False
        
        def search_and_fetch_images(self, keyword: str, max_count=10) -> List[Dict]:
            """
            搜索并抓取图片（智能滚动模式）
            
            Args:
                keyword: 搜索关键词
                max_count: 最大抓取数量
                
            Returns:
                List[Dict]: 图片信息列表
            """
            try:
                self.init_driver()
                
                # 访问抖音首页
                self.driver.get('https://www.douyin.com')
                time.sleep(3)
                
                # 检查登录状态（init_driver已经加载过cookies了）
                try:
                    # 检查关键cookies是否存在
                    cookies = self.driver.get_cookies()
                    cookie_names = [c['name'] for c in cookies]
                    critical_cookies = ['sessionid', 'sid_guard', 'uid_tt']
                    has_login_cookies = any(name in cookie_names for name in critical_cookies)
                    
                    if has_login_cookies:
                        print(f"[SUCCESS] ✅ 已检测到登录状态 (cookies: {[c for c in critical_cookies if c in cookie_names]})")
                    else:
                        print(f"[WARNING] ⚠️ 未检测到登录cookies，请确保已登录")
                        # 检查是否有登录弹窗
                        login_modal = self.driver.find_elements(By.CSS_SELECTOR, '[class*="login"], [class*="Login"]')
                        if login_modal:
                            print(f"[WARNING] 检测到登录弹窗，等待30秒让您手动登录...")
                            time.sleep(30)
                except Exception as e:
                    print(f"[WARNING] 登录状态检查失败: {e}")
                    pass
                
                # 查找搜索框并输入关键词
                try:
                    print(f"[INFO] 搜索关键词: {keyword}")
                    search_input = self.driver.find_element(By.CSS_SELECTOR, 'input[data-e2e="searchbar-input"]')
                    search_input.clear()
                    search_input.send_keys(keyword)
                    time.sleep(1)
                    
                    # 使用JavaScript点击搜索按钮（避免被遮挡）
                    try:
                        search_button = self.driver.find_element(By.CSS_SELECTOR, 'button[data-e2e="searchbar-button"]')
                        self.driver.execute_script("arguments[0].click();", search_button)
                        time.sleep(3)
                        print(f"[INFO] 搜索页面已加载")
                    except:
                        # 如果按钮点击失败，直接按Enter键
                        search_input.send_keys(Keys.RETURN)
                        time.sleep(3)
                        print(f"[INFO] 通过回车搜索成功")
                    
                    # 关键！先检测并处理验证码
                    print(f"[INFO] 检测并处理验证码...")
                    time.sleep(1)
                    self._handle_captcha(wait_time=30, max_attempts=3)
                    
                    # 关键！点击"筛选" -> "内容形式" -> "图文"
                    try:
                        print(f"[INFO] 尝试筛选'图文'内容...")
                        time.sleep(2)
                        
                        # 再次检查验证码（可能在筛选时弹出）
                        captcha_handled = self._handle_captcha(wait_time=20, max_attempts=2)
                        if not captcha_handled:
                            print(f"[WARNING] 验证码仍然存在，继续执行...")
                        
                        # 步骤1: 点击"筛选"按钮 - 根据实际HTML结构
                        filter_button = None
                        try:
                            # 方式1：直接查找包含"筛选"文本的按钮
                            all_buttons = self.driver.find_elements(By.XPATH, "//*[contains(text(), '筛选')]")
                            for btn in all_buttons:
                                try:
                                    # 检查是否可点击
                                    if btn.is_displayed() and btn.text.strip() == '筛选':
                                        filter_button = btn
                                        print(f"[DEBUG] 找到筛选按钮: {btn.tag_name}, class={btn.get_attribute('class')}")
                                        break
                                except:
                                    continue
                            
                            # 方式2：通过class查找
                            if not filter_button:
                                possible_selectors = [
                                    'button:contains("筛选")',
                                    'div:contains("筛选")',
                                    'span:contains("筛选")',
                                    '[class*="filter"]'
                                ]
                                for selector in possible_selectors:
                                    try:
                                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                                        for elem in elements:
                                            if '筛选' in elem.text:
                                                filter_button = elem
                                                break
                                    except:
                                        continue
                            
                            if filter_button:
                                # 滚动到元素可见
                                self.driver.execute_script("arguments[0].scrollIntoView(true);", filter_button)
                                time.sleep(0.5)
                                # 点击
                                self.driver.execute_script("arguments[0].click();", filter_button)
                                time.sleep(1.5)
                                print(f"[SUCCESS] ✅ 已点击'筛选'按钮")
                            else:
                                print(f"[WARNING] 未找到筛选按钮")
                        except Exception as e:
                            print(f"[WARNING] 点击筛选按钮失败: {e}")
                            import traceback
                            traceback.print_exc()
                        
                        # 步骤2: 找到"内容形式"区域的"图文"选项
                        try:
                            # 等待筛选面板展开
                            time.sleep(1)
                            
                            # 再次检查验证码（可能在点击筛选后弹出，遮挡图文选项）
                            captcha_handled = self._handle_captcha(wait_time=15, max_attempts=2)
                            
                            # 方式1：直接查找"图文"文本
                            tuwen_option = None
                            all_elements = self.driver.find_elements(By.XPATH, "//*[text()='图文']")
                            
                            for elem in all_elements:
                                try:
                                    if elem.is_displayed() and elem.text == '图文':
                                        tuwen_option = elem
                                        print(f"[DEBUG] 找到图文选项: {elem.tag_name}, class={elem.get_attribute('class')}")
                                        break
                                except:
                                    continue
                            
                            # 方式2：通过可能的class查找
                            if not tuwen_option:
                                possible_classes = ['span', 'div', 'button', 'a']
                                for tag in possible_classes:
                                    elements = self.driver.find_elements(By.TAG_NAME, tag)
                                    for elem in elements:
                                        try:
                                            if elem.text.strip() == '图文' and elem.is_displayed():
                                                tuwen_option = elem
                                                break
                                        except:
                                            continue
                                    if tuwen_option:
                                        break
                            
                            if tuwen_option:
                                # 滚动到元素可见（尝试滚动，即使被验证码遮挡）
                                try:
                                    self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", tuwen_option)
                                    time.sleep(0.5)
                                except:
                                    pass
                                
                                # 使用JavaScript点击，可以绕过某些遮挡问题
                                try:
                                    self.driver.execute_script("arguments[0].click();", tuwen_option)
                                    print(f"[SUCCESS] ✅ 已切换到'图文'筛选")
                                except Exception as click_err:
                                    # 如果JavaScript点击失败，尝试普通点击
                                    try:
                                        tuwen_option.click()
                                        print(f"[SUCCESS] ✅ 已切换到'图文'筛选")
                                    except:
                                        print(f"[WARNING] 点击图文选项失败，可能被验证码遮挡: {click_err}")
                                        # 尝试通过JavaScript直接查找并点击
                                        try:
                                            self.driver.execute_script("""
                                                var elements = document.querySelectorAll('*');
                                                for (var i = 0; i < elements.length; i++) {
                                                    if (elements[i].textContent && elements[i].textContent.trim() === '图文') {
                                                        elements[i].click();
                                                        return true;
                                                    }
                                                }
                                                return false;
                                            """)
                                            time.sleep(2)
                                            print(f"[INFO] 已尝试通过JavaScript点击'图文'选项")
                                        except:
                                            pass
                                time.sleep(2)
                            else:
                                print(f"[WARNING] 未找到'图文'选项")
                                print(f"[TIP] 提示：如果验证码遮挡了'图文'选项，请先手动关闭验证码")
                                # 尝试通过JavaScript直接查找
                                try:
                                    result = self.driver.execute_script("""
                                        var elements = document.querySelectorAll('*');
                                        for (var i = 0; i < elements.length; i++) {
                                            if (elements[i].textContent && elements[i].textContent.trim() === '图文') {
                                                elements[i].scrollIntoView({behavior: 'smooth', block: 'center'});
                                                setTimeout(function() {
                                                    elements[i].click();
                                                }, 500);
                                                return true;
                                            }
                                        }
                                        return false;
                                    """)
                                    if result:
                                        print(f"[SUCCESS] ✅ 通过JavaScript找到并点击了'图文'选项")
                                        time.sleep(2)
                                    else:
                                        print(f"[WARNING] 通过JavaScript也未找到'图文'选项")
                                except Exception as js_err:
                                    print(f"[WARNING] JavaScript查找失败: {js_err}")
                        except Exception as e:
                            print(f"[WARNING] 点击图文选项失败: {e}")
                            import traceback
                            traceback.print_exc()
                        
                        # 等待筛选生效
                        time.sleep(2)
                        
                    except Exception as filter_error:
                        print(f"[WARNING] 切换图文筛选失败: {filter_error}，继续抓取")
                        import traceback
                        traceback.print_exc()
                    
                    # 额外检查：查找页面上的分类选项（如"图文"、"图片"等）
                    try:
                        print(f"[INFO] 检查页面上是否有分类选项（图文/图片）...")
                        time.sleep(1)
                        
                        # 查找所有可能的分类选项
                        category_keywords = ['图文', '图片', '照片']
                        category_found = False
                        
                        for keyword in category_keywords:
                            try:
                                # 方法1: 通过XPath查找包含文本的元素
                                elements = self.driver.find_elements(By.XPATH, f"//*[contains(text(), '{keyword}')]")
                                
                                for elem in elements:
                                    try:
                                        # 检查元素是否可见且文本匹配
                                        if elem.is_displayed():
                                            elem_text = elem.text.strip()
                                            if keyword in elem_text:
                                                # 检查是否是分类选项（通常在特定的容器中）
                                                parent = elem.find_element(By.XPATH, "./..")
                                                parent_class = parent.get_attribute('class') or ''
                                                
                                                # 检查是否匹配用户提供的HTML结构
                                                if 'neT9xRMd' in parent_class or 'F7s2gDke' in elem.get_attribute('class') or '':
                                                    print(f"[INFO] 找到分类选项 '{keyword}'，尝试点击...")
                                                    
                                                    # 滚动到元素可见
                                                    try:
                                                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", elem)
                                                        time.sleep(0.5)
                                                    except:
                                                        pass
                                                    
                                                    # 尝试点击元素或其父元素
                                                    try:
                                                        # 优先点击父元素（可能是可点击的容器）
                                                        if 'neT9xRMd' in parent_class:
                                                            self.driver.execute_script("arguments[0].click();", parent)
                                                        else:
                                                            self.driver.execute_script("arguments[0].click();", elem)
                                                        print(f"[SUCCESS] ✅ 已点击分类选项 '{keyword}'")
                                                        category_found = True
                                                        time.sleep(2)
                                                        break
                                                    except Exception as click_err:
                                                        print(f"[WARNING] 点击分类选项失败: {click_err}")
                                                        # 尝试通过JavaScript直接查找并点击
                                                        try:
                                                            self.driver.execute_script(f"""
                                                                var elements = document.querySelectorAll('*');
                                                                for (var i = 0; i < elements.length; i++) {{
                                                                    var text = elements[i].textContent || '';
                                                                    if (text.trim() === '{keyword}' || text.trim().includes('{keyword}')) {{
                                                                        var parent = elements[i].parentElement;
                                                                        if (parent && parent.className && parent.className.includes('neT9xRMd')) {{
                                                                            parent.click();
                                                                        }} else {{
                                                                            elements[i].click();
                                                                        }}
                                                                        return true;
                                                                    }}
                                                                }}
                                                                return false;
                                                            """)
                                                            time.sleep(2)
                                                            print(f"[INFO] 已尝试通过JavaScript点击分类选项 '{keyword}'")
                                                            category_found = True
                                                            break
                                                        except:
                                                            pass
                                    except:
                                        continue
                                
                                if category_found:
                                    break
                                    
                            except Exception as e:
                                print(f"[WARNING] 查找分类选项 '{keyword}' 失败: {e}")
                                continue
                        
                        if not category_found:
                            print(f"[INFO] 未找到分类选项（图文/图片），继续执行...")
                        
                    except Exception as e:
                        print(f"[WARNING] 检查分类选项失败: {e}")
                    
                except Exception as e:
                    print(f"[ERROR] 搜索失败: {e}")
                    # 如果搜索失败，尝试直接访问搜索结果页
                    import urllib.parse
                    encoded_keyword = urllib.parse.quote(keyword)
                    search_url = f'https://www.douyin.com/search/{encoded_keyword}'
                    print(f"[INFO] 直接访问搜索URL: {search_url}")
                    self.driver.get(search_url)
                    time.sleep(3)
                
                # 抓取搜索结果中的图片
                images = []
                seen_urls = set()
                
                print(f"[INFO] 开始查找图文内容...")
                print(f"[INFO] 策略：点击图文帖子，提取内部所有图片")
                
                # 记录已处理的帖子（避免重复）
                processed_posts = set()
                
                # 无限滚动直到收集到目标数量
                scroll_count = 0
                no_new_content_count = 0  # 连续没有新内容的次数
                max_no_new_content = 5  # 连续5次没有新内容就停止
                prev_image_count = 0  # 上一次的图片数量
                
                while len(images) < max_count:
                    scroll_count += 1
                    
                    print(f"[INFO] 第 {scroll_count} 次滚动... (已收集 {len(images)}/{max_count})")
                    
                    # 强力滚动策略：找到可滚动容器并强制滚动
                    prev_height = self.driver.execute_script("return document.body.scrollHeight")
                    prev_img_count = len(self.driver.find_elements(By.TAG_NAME, 'img'))
                    
                    current_pos_before = self.driver.execute_script("return window.pageYOffset || window.scrollY || document.documentElement.scrollTop || document.body.scrollTop || 0")
                    print(f"[DEBUG] 滚动前 - 页面高度: {prev_height}, 当前位置: {current_pos_before}")
                    
                    # 方法1: 找到可滚动的容器元素（抖音可能使用内部容器滚动）
                    scrollable_container = None
                    try:
                        # 查找可能的滚动容器
                        container_selectors = [
                            'div[style*="overflow"]',
                            'div[class*="scroll"]',
                            'div[class*="content"]',
                            'main',
                            '[id*="content"]',
                            '[id*="container"]',
                            'div[role="main"]'
                        ]
                        
                        for selector in container_selectors:
                            try:
                                containers = self.driver.find_elements(By.CSS_SELECTOR, selector)
                                for container in containers:
                                    try:
                                        # 检查容器是否可滚动
                                        scrollable = self.driver.execute_script("""
                                            var el = arguments[0];
                                            return el.scrollHeight > el.clientHeight;
                                        """, container)
                                        if scrollable:
                                            scrollable_container = container
                                            print(f"[DEBUG] 找到可滚动容器: {selector}")
                                            break
                                    except:
                                        continue
                                if scrollable_container:
                                    break
                            except:
                                continue
                    except:
                        pass
                    
                    # 方法2: 优先使用容器滚动
                    scroll_success = False
                    viewport_height = self.driver.execute_script("return window.innerHeight")
                    
                    if scrollable_container:
                        try:
                            # 获取容器信息
                            container_scroll_height = self.driver.execute_script("return arguments[0].scrollHeight", scrollable_container)
                            container_client_height = self.driver.execute_script("return arguments[0].clientHeight", scrollable_container)
                            container_current_scroll = self.driver.execute_script("return arguments[0].scrollTop", scrollable_container)
                            
                            print(f"[DEBUG] 容器信息 - 总高度: {container_scroll_height}, 可见高度: {container_client_height}, 当前滚动: {container_current_scroll}")
                            
                            # 计算需要滚动的距离（每次滚动一个视口高度）
                            scroll_amount = min(viewport_height, container_scroll_height - container_current_scroll - 100)
                            
                            if scroll_amount > 100:  # 确保还有内容可滚动
                                # 逐步滚动容器
                                new_scroll_pos = container_current_scroll + scroll_amount
                                
                                print(f"[INFO] 使用容器滚动: {container_current_scroll} -> {new_scroll_pos} (滚动 {scroll_amount}px)")
                                
                                # 执行容器滚动
                                self.driver.execute_script("arguments[0].scrollTop = arguments[1];", scrollable_container, new_scroll_pos)
                                time.sleep(1.5)
                                
                                # 触发容器的scroll事件
                                self.driver.execute_script("""
                                    var container = arguments[0];
                                    var scrollEvt = new Event('scroll', { bubbles: true, cancelable: true });
                                    container.dispatchEvent(scrollEvt);
                                    
                                    var wheelEvt = new WheelEvent('wheel', { 
                                        deltaY: arguments[1],
                                        bubbles: true, 
                                        cancelable: true 
                                    });
                                    container.dispatchEvent(wheelEvt);
                                """, scrollable_container, scroll_amount)
                                time.sleep(1.5)
                                
                                # 验证容器滚动是否生效
                                container_new_scroll = self.driver.execute_script("return arguments[0].scrollTop", scrollable_container)
                                
                                if container_new_scroll > container_current_scroll:
                                    print(f"[SUCCESS] ✅ 容器滚动成功: {container_current_scroll} -> {container_new_scroll}")
                                    scroll_success = True
                                    
                                    # 检查容器是否已加载新内容
                                    container_new_height = self.driver.execute_script("return arguments[0].scrollHeight", scrollable_container)
                                    if container_new_height > container_scroll_height:
                                        print(f"[DEBUG] 容器高度增加: {container_scroll_height} -> {container_new_height}")
                                else:
                                    print(f"[WARNING] 容器滚动未生效: {container_current_scroll} -> {container_new_scroll}")
                            else:
                                print(f"[INFO] 容器已滚动到底部或接近底部")
                                
                                # 如果接近底部，尝试滚动到底部以触发懒加载
                                self.driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight;", scrollable_container)
                                time.sleep(2)
                                
                                # 触发事件
                                self.driver.execute_script("""
                                    var container = arguments[0];
                                    container.dispatchEvent(new Event('scroll', { bubbles: true }));
                                    container.dispatchEvent(new WheelEvent('wheel', { deltaY: 1000, bubbles: true }));
                                """, scrollable_container)
                                time.sleep(2)
                                
                                scroll_success = True
                        except Exception as e:
                            print(f"[WARNING] 容器滚动失败: {e}")
                            import traceback
                            traceback.print_exc()
                    
                    # 如果容器滚动失败或未找到容器，尝试window滚动
                    if not scroll_success:
                        print(f"[INFO] 容器滚动不可用，尝试window滚动...")
                        max_scroll_height = self.driver.execute_script("""
                            return Math.max(
                                document.body.scrollHeight,
                                document.documentElement.scrollHeight,
                                document.body.clientHeight,
                                document.documentElement.clientHeight
                            );
                        """)
                        print(f"[DEBUG] 视口高度: {viewport_height}, 最大滚动高度: {max_scroll_height}")
                        
                        # 尝试window滚动方法
                        current_window_pos = self.driver.execute_script("return window.pageYOffset || window.scrollY || 0")
                        window_scroll_methods = [
                            ("Window.scrollBy", lambda vh=viewport_height: self.driver.execute_script(f"window.scrollBy(0, {vh});")),
                            ("Window.scrollTo", lambda vh=viewport_height, cwp=current_window_pos: self.driver.execute_script(f"window.scrollTo(0, {cwp + vh});")),
                            ("PageDown键", lambda: self.driver.find_element(By.TAG_NAME, 'body').send_keys(Keys.PAGE_DOWN)),
                        ]
                        
                        for method_name, method_func in window_scroll_methods:
                            try:
                                window_pos_before = self.driver.execute_script("return window.pageYOffset || window.scrollY || document.documentElement.scrollTop || document.body.scrollTop || 0")
                                
                                method_func()
                                time.sleep(1.5)
                                
                                # 触发事件
                                self.driver.execute_script("""
                                    var evt = new Event('scroll', { bubbles: true, cancelable: true });
                                    window.dispatchEvent(evt);
                                    document.dispatchEvent(evt);
                                """)
                                time.sleep(1)
                                
                                window_pos_after = self.driver.execute_script("return window.pageYOffset || window.scrollY || document.documentElement.scrollTop || document.body.scrollTop || 0")
                                
                                if window_pos_after > window_pos_before:
                                    print(f"[SUCCESS] ✅ {method_name} 成功: {window_pos_before} -> {window_pos_after}")
                                    scroll_success = True
                                    break
                            except Exception as e:
                                print(f"[WARNING] {method_name} 失败: {e}")
                    
                    # 验证最终滚动位置
                    if scrollable_container:
                        final_container_scroll = self.driver.execute_script("return arguments[0].scrollTop", scrollable_container)
                        final_container_height = self.driver.execute_script("return arguments[0].scrollHeight", scrollable_container)
                        print(f"[DEBUG] 容器最终位置: {final_container_scroll}/{final_container_height}")
                    else:
                        final_pos = self.driver.execute_script("return window.pageYOffset || window.scrollY || document.documentElement.scrollTop || document.body.scrollTop || 0")
                        print(f"[DEBUG] Window最终位置: {final_pos}, 变化: {final_pos - current_pos_before}")
                    
                    # 检查是否加载了新内容（多个指标）
                    new_height = self.driver.execute_script("return document.body.scrollHeight")
                    new_img_count = len(self.driver.find_elements(By.TAG_NAME, 'img'))
                    
                    height_increased = new_height > prev_height
                    imgs_increased = new_img_count > prev_img_count
                    
                    if height_increased or imgs_increased:
                        print(f"[INFO] 检测到新内容 - 页面高度: {prev_height} -> {new_height}, 图片元素数量: {prev_img_count} -> {new_img_count}")
                        no_new_content_count = 0  # 重置计数器
                        time.sleep(3)  # 新内容加载后多等待一会
                    else:
                        print(f"[WARNING] 未检测到新内容 - 页面高度: {prev_height}, 图片元素数量: {prev_img_count}")
                        no_new_content_count += 1
                        time.sleep(1)
                        
                        # 如果连续多次没有新内容，尝试更激进的触发方式
                        if no_new_content_count >= 2:
                            print(f"[INFO] 尝试更激进的加载触发...")
                            # 方式1: 上下滚动
                            for _ in range(2):
                                self.driver.execute_script("window.scrollTo(0, window.pageYOffset - 1000);")
                                time.sleep(1)
                                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                                time.sleep(2)
                            
                            # 方式2: 触发鼠标滚轮事件
                            self.driver.execute_script("""
                                var event = new WheelEvent('wheel', {
                                    deltaY: 1000,
                                    bubbles: true
                                });
                                window.dispatchEvent(event);
                            """)
                            time.sleep(2)
                    
                    # 策略1：直接从搜索页抓取图片（优先方法，更快速）
                    try:
                        print(f"[INFO] 使用直接抓取方法：从搜索页查找所有图片...")
                        
                        # 查找页面上所有图片
                        all_imgs = self.driver.find_elements(By.TAG_NAME, 'img')
                        print(f"[DEBUG] 页面上共有 {len(all_imgs)} 个图片元素")
                        
                        new_images_count = 0
                        
                        # 直接遍历所有图片元素
                        for img in all_imgs:
                            if len(images) >= max_count:
                                break
                            
                            try:
                                src = img.get_attribute('src')
                                if not src or 'http' not in src:
                                    continue
                                
                                # 只处理抖音图片
                                if not ('douyin' in src or 'bytedance' in src):
                                    continue
                                
                                print(f"[DEBUG] 检查图片URL: {src[:100]}...")
                                
                                # 过滤头像和小图标
                                if 'avatar' in src.lower():
                                    continue
                                
                                # 过滤小尺寸
                                if any(size in src for size in ['50x50', '100x100', '150x150', '200x200', '300x300']):
                                    continue
                                
                                # 跳过视频封面和广告相关图片
                                skip_keywords = [
                                    'webcast',  # 直播相关
                                    'image-cut',  # 裁剪图片（通常是视频截图）
                                    'tplv-qz53',  # 特定的视频截图格式
                                    'dy-360p',  # 低质量视频截图
                                    'dy-cropcenter',  # 裁剪图片
                                    'aweme-avatar',  # 头像
                                ]
                                
                                if any(keyword in src for keyword in skip_keywords):
                                    continue
                                
                                # 检查实际尺寸（提高要求）
                                try:
                                    natural_width = self.driver.execute_script("return arguments[0].naturalWidth;", img)
                                    natural_height = self.driver.execute_script("return arguments[0].naturalHeight;", img)
                                    
                                    if natural_width and natural_height:
                                        # 提高尺寸要求到500x500
                                        if int(natural_width) < 500 or int(natural_height) < 500:
                                            continue
                                        
                                        # 过滤视频截图比例和极端比例
                                        aspect_ratio = int(natural_width) / int(natural_height)
                                        # 排除16:9比例
                                        if 1.6 <= aspect_ratio <= 1.9:
                                            continue
                                        # 排除极端比例
                                        if aspect_ratio > 3 or aspect_ratio < 0.5:
                                            continue
                                except:
                                    # 如果无法获取尺寸，仍然尝试收集（可能是懒加载）
                                    pass
                                
                                # 转换为高清URL
                                hd_url = self._convert_to_hd_url(src)
                                
                                if hd_url not in seen_urls:
                                    seen_urls.add(hd_url)
                                    images.append({
                                        'url': hd_url,
                                        'source': f'douyin_search_{keyword}',
                                        'timestamp': datetime.now().isoformat()
                                    })
                                    new_images_count += 1
                                    print(f"[SUCCESS] ✅ 已收集 {len(images)}/{max_count} 张图片")
                            except Exception as e:
                                continue
                        
                        if new_images_count > 0:
                            print(f"[INFO] 本次滚动收集到 {new_images_count} 张新图片")
                        else:
                            print(f"[WARNING] 本次滚动未收集到新图片")
                    except Exception as e:
                        print(f"[WARNING] 直接抓取图片失败: {e}")
                    
                    # 策略2：查找所有图文帖子的链接，点击进入详情页（备用方法，用于获取更高质量的图片）
                    if len(images) < max_count:
                        try:
                            # 尝试多种选择器查找图文帖子链接
                            post_links = []
                            
                            # 方法1: 查找 /note/ 链接（图文帖子）
                            links1 = self.driver.find_elements(By.CSS_SELECTOR, 'a[href*="/note/"]')
                            print(f"[DEBUG] 方法1 (/note/): 找到 {len(links1)} 个链接")
                            post_links.extend(links1)
                            
                            # 方法2: 查找所有包含 /video/ 或 /note/ 的链接
                            links2 = self.driver.find_elements(By.CSS_SELECTOR, 'a[href*="/video/"], a[href*="/note/"]')
                            print(f"[DEBUG] 方法2 (/video/ 或 /note/): 找到 {len(links2)} 个链接")
                            
                            # 方法3: 查找所有链接并过滤
                            all_links = self.driver.find_elements(By.TAG_NAME, 'a')
                            print(f"[DEBUG] 方法3 (所有链接): 找到 {len(all_links)} 个链接")
                            
                            # 过滤出可能的帖子链接
                            possible_post_links = []
                            for link in all_links:
                                try:
                                    href = link.get_attribute('href')
                                    if href and ('/note/' in href or '/video/' in href or '/aweme/' in href):
                                        # 排除重复
                                        if link not in post_links:
                                            possible_post_links.append(link)
                                except:
                                    continue
                            
                            if possible_post_links:
                                print(f"[DEBUG] 方法3 过滤后: 找到 {len(possible_post_links)} 个可能的帖子链接")
                                post_links.extend(possible_post_links)
                            
                            # 去重
                            unique_links = []
                            seen_hrefs = set()
                            for link in post_links:
                                try:
                                    href = link.get_attribute('href')
                                    if href and href not in seen_hrefs:
                                        seen_hrefs.add(href)
                                        unique_links.append(link)
                                except:
                                    continue
                            
                            post_links = unique_links
                            print(f"[DEBUG] 去重后: 找到 {len(post_links)} 个图文帖子链接")
                            
                            # 如果还是找不到，打印一些调试信息
                            if len(post_links) == 0:
                                print(f"[WARNING] 未找到任何帖子链接，跳过帖子详情页方法")
                                print(f"[INFO] 继续使用直接抓取方法...")
                            else:
                                # 遍历帖子链接
                                for link_idx, link in enumerate(post_links):
                                    if len(images) >= max_count:
                                        break
                                    
                                    try:
                                        # 获取帖子URL
                                        post_url = link.get_attribute('href')
                                        if not post_url or post_url in processed_posts:
                                            continue
                                        
                                        processed_posts.add(post_url)
                                        print(f"[INFO] 点击第 {link_idx+1} 个帖子: {post_url[:60]}...")
                                        
                                        # 保存当前窗口句柄
                                        main_window = self.driver.current_window_handle
                                        
                                        # 在新标签页打开帖子
                                        self.driver.execute_script(f"window.open('{post_url}', '_blank');")
                                        time.sleep(2)
                                        
                                        # 切换到新标签页
                                        windows = self.driver.window_handles
                                        self.driver.switch_to.window(windows[-1])
                                        time.sleep(2)
                                        
                                        # 在帖子详情页抓取所有图片
                                        post_images = self.driver.find_elements(By.TAG_NAME, 'img')
                                        print(f"[DEBUG] 帖子内有 {len(post_images)} 个图片元素")
                                        
                                        post_img_count = 0
                                        for img in post_images:
                                            if len(images) >= max_count:
                                                break
                                            
                                            try:
                                                src = img.get_attribute('src')
                                                if not src or 'http' not in src:
                                                    continue
                                                
                                                # 只处理抖音图片
                                                if not ('douyin' in src or 'bytedance' in src):
                                                    continue
                                                
                                                # 过滤头像和小图标
                                                if 'avatar' in src.lower():
                                                    continue
                                                
                                                # 跳过小尺寸URL标识
                                                if any(size in src for size in ['50x50', '100x100', '150x150', '200x200', '300x300']):
                                                    continue
                                                
                                                # 跳过视频封面和广告相关图片
                                                skip_keywords = [
                                                    'webcast',  # 直播相关
                                                    'image-cut',  # 裁剪图片（通常是视频截图）
                                                    'tplv-qz53',  # 特定的视频截图格式
                                                    'dy-360p',  # 低质量视频截图
                                                    'dy-cropcenter',  # 裁剪图片
                                                    'aweme-avatar',  # 头像
                                                ]
                                                
                                                if any(keyword in src for keyword in skip_keywords):
                                                    continue
                                                
                                                # 获取图片实际尺寸
                                                try:
                                                    natural_width = self.driver.execute_script("return arguments[0].naturalWidth;", img)
                                                    natural_height = self.driver.execute_script("return arguments[0].naturalHeight;", img)
                                                    
                                                    if natural_width and natural_height:
                                                        # 提高尺寸要求：至少500x500
                                                        if int(natural_width) < 500 or int(natural_height) < 500:
                                                            continue
                                                        
                                                        # 宽高比检测（过滤视频截图）
                                                        aspect_ratio = int(natural_width) / int(natural_height)
                                                        # 排除16:9比例
                                                        if 1.6 <= aspect_ratio <= 1.9:
                                                            continue
                                                        # 排除极端比例
                                                        if aspect_ratio > 3 or aspect_ratio < 0.5:
                                                            continue
                                                        
                                                        print(f"[DEBUG] 帖子内图片: {natural_width}x{natural_height}, 比例: {aspect_ratio:.2f}")
                                                except:
                                                    pass
                                                
                                                # 转换为高清URL
                                                hd_url = self._convert_to_hd_url(src)
                                                
                                                if hd_url not in seen_urls:
                                                    seen_urls.add(hd_url)
                                                    images.append({
                                                        'url': hd_url,
                                                        'source': f'douyin_search_{keyword}',
                                                        'timestamp': datetime.now().isoformat()
                                                    })
                                                    post_img_count += 1
                                                    print(f"[SUCCESS] ✅ 从帖子中收集到第 {post_img_count} 张图片，总计 {len(images)}/{max_count}")
                                            except:
                                                continue
                                        
                                        # 关闭标签页，返回搜索页
                                        self.driver.close()
                                        self.driver.switch_to.window(main_window)
                                        time.sleep(1)
                                    
                                    except Exception as e:
                                        print(f"[WARNING] 处理帖子失败: {e}")
                                        # 确保返回主窗口
                                        try:
                                            self.driver.switch_to.window(main_window)
                                        except:
                                            pass
                                        continue
                        except Exception as e:
                            print(f"[ERROR] 查找帖子失败: {e}")
                    
                    # 检查是否有新内容
                    current_image_count = len(images)
                    
                    if current_image_count == prev_image_count:
                        no_new_content_count += 1
                        print(f"[WARNING] 第 {no_new_content_count} 次未发现新内容")
                        
                        if no_new_content_count >= max_no_new_content:
                            print(f"[INFO] 连续 {max_no_new_content} 次未发现新内容，可能已到底部")
                            print(f"[INFO] 停止滚动，共收集 {len(images)} 张图片")
                            break
                    else:
                        no_new_content_count = 0  # 有新内容，重置计数器
                        prev_image_count = current_image_count
                    
                    # 如果已达到目标数量，退出循环
                    if len(images) >= max_count:
                        print(f"[SUCCESS] ✅ 已收集到目标数量 {max_count} 张图片")
                        break
                
                print(f"[SUCCESS] 搜索'{keyword}'，成功抓取 {len(images)} 张图片")
                
                return images[:max_count]
                
            except Exception as e:
                print(f"[ERROR] 搜索抓取失败: {e}")
                return []
        
        def close(self):
            """关闭浏览器"""
            if self.driver:
                try:
                    self.driver.quit()
                    self.driver = None
                    print("浏览器已关闭")
                except:
                    pass
        
        def __del__(self):
            """析构函数"""
            self.close()

except ImportError:
    print("Selenium未安装，高级功能将不可用")
    print("如需使用Selenium功能，请安装: pip install selenium")


if __name__ == '__main__':
    # 测试代码
    print("抖音图片抓取模块")
    print("=" * 50)
    
    # 基础抓取器
    scraper = DouyinScraper()
    
    if scraper.is_logged_in():
        print("已登录，可以开始抓取")
    else:
        print("未登录，需要先设置cookies")
        print("请从浏览器复制cookies并调用 set_cookies_from_browser() 方法")

