#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
小红书图片抓取模块
功能：抓取小红书搜索页面图片，支持Token持久化登录
"""

import os
import json
import time
from datetime import datetime
from typing import List, Dict

try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.chrome.options import Options
    
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False
    print("[WARNING] Selenium未安装，无法使用浏览器模式")

class XiaohongshuScraper:
    """小红书图片抓取器"""
    
    def __init__(self, token_storage_path='data/xiaohongshu_tokens.json', headless=False):
        """
        初始化小红书抓取器
        
        Args:
            token_storage_path: Token存储路径
            headless: 是否使用无头模式
        """
        if not SELENIUM_AVAILABLE:
            raise ImportError("Selenium未安装，请先安装: pip install selenium")
        
        self.base_url = 'https://www.xiaohongshu.com/explore'
        self.token_storage_path = token_storage_path
        self.headless = headless
        self.driver = None
        self.cookies_loaded = False  # 标记Cookie是否已加载
        
        # 确保Token存储目录存在
        os.makedirs(os.path.dirname(token_storage_path) if os.path.dirname(token_storage_path) else 'data', exist_ok=True)
        
    def init_driver(self):
        """初始化浏览器驱动"""
        if self.driver:
            return
        
        try:
            chrome_options = Options()
            
            if self.headless:
                chrome_options.add_argument('--headless=new')
            
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--disable-blink-features=AutomationControlled')
            chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
            chrome_options.add_argument('--window-size=1920,1080')
            chrome_options.add_argument('--ignore-certificate-errors')
            chrome_options.add_argument('--ignore-ssl-errors')
            
            # 性能优化
            chrome_options.add_argument('--disable-extensions')
            chrome_options.add_argument('--disable-plugins')
            chrome_options.add_argument('--disable-infobars')
            chrome_options.add_argument('--disable-notifications')
            chrome_options.add_argument('--disable-popup-blocking')
            
            # 添加实验性选项
            chrome_options.add_experimental_option('excludeSwitches', ['enable-automation', 'enable-logging'])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            
            print("[INFO] 正在初始化Chrome浏览器...")
            self.driver = webdriver.Chrome(options=chrome_options)
            print("[INFO] Chrome浏览器初始化成功")
            
            # 设置页面加载超时
            self.driver.set_page_load_timeout(30)
            
            # 加载已保存的cookies（只加载一次）
            if os.path.exists(self.token_storage_path) and not self.cookies_loaded:
                print("[INFO] 加载保存的cookies...")
                
                # 先访问主页，确保在正确的域名下才能添加cookie
                print("[INFO] 访问主页 https://www.xiaohongshu.com...")
                self.driver.get('https://www.xiaohongshu.com')
                time.sleep(3)
                
                # 检测是否进入验证页面
                current_url = self.driver.current_url
                if '/captcha' in current_url or '/web-login/captcha' in current_url:
                    print("[WARNING] ⚠️ 检测到验证页面，等待处理...")
                    print("[INFO] 当前URL: " + current_url)
                    
                    # 等待用户手动处理验证，最多等待60秒
                    max_wait = 60
                    wait_interval = 2
                    waited = 0
                    while waited < max_wait:
                        time.sleep(wait_interval)
                        waited += wait_interval
                        current_url = self.driver.current_url
                        
                        # 如果不再是验证页面，说明已通过验证
                        if '/captcha' not in current_url and '/web-login/captcha' not in current_url:
                            print("[SUCCESS] ✅ 验证已通过，导航到主页继续加载Cookie...")
                            # 无论验证后跳转到哪里，都重新导航到主页以确保Cookie正确加载
                            self.driver.get('https://www.xiaohongshu.com')
                            time.sleep(3)
                            break
                        
                        # 每10秒提示一次
                        if waited % 10 == 0:
                            print(f"[INFO] 仍在验证页面，已等待 {waited} 秒，请手动完成验证...")
                    
                    # 如果超时仍在验证页面
                    if '/captcha' in self.driver.current_url or '/web-login/captcha' in self.driver.current_url:
                        print("[WARNING] ⚠️ 验证超时，尝试刷新页面...")
                        self.driver.refresh()
                        time.sleep(3)
                        
                        # 如果仍然是验证页面，抛出异常
                        if '/captcha' in self.driver.current_url or '/web-login/captcha' in self.driver.current_url:
                            raise Exception("无法绕过验证页面，请手动访问 https://www.xiaohongshu.com 完成验证后再试")
                
                with open(self.token_storage_path, 'r', encoding='utf-8') as f:
                    token_data = json.load(f)
                    if 'cookies' in token_data:
                        cookie_count = 0
                        failed_count = 0
                        for cookie in token_data['cookies']:
                            try:
                                cookie_to_add = {
                                    'name': cookie.get('name'),
                                    'value': cookie.get('value'),
                                    'domain': cookie.get('domain', '.xiaohongshu.com')
                                }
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
                            except Exception as e:
                                failed_count += 1
                                print(f"[WARNING] 添加cookie失败 [{cookie.get('name', 'unknown')[:30]}]: {e}")
                        
                        print(f"[INFO] Cookie加载结果: 成功 {cookie_count} 个, 失败 {failed_count} 个")
                        self.cookies_loaded = True  # 标记Cookie已加载
                
                # 刷新页面使cookies生效
                self.driver.refresh()
                time.sleep(3)  # 增加等待时间，确保Cookie生效
            
            print("浏览器驱动初始化成功")
            
        except Exception as e:
            print(f"初始化浏览器驱动失败: {e}")
            raise
    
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
            
            # 访问探索页面
            self.driver.get('https://www.xiaohongshu.com/explore')
            
            print("请在浏览器中完成登录...")
            print(f"等待登录（最多等待{timeout}秒）...")
            
            start_time = time.time()
            
            while time.time() - start_time < timeout:
                # 检查是否已登录（检查是否存在关键cookies）
                cookies = self.driver.get_cookies()
                cookie_names = [c['name'] for c in cookies]
                
                # 检查关键登录cookies（小红书的cookie名称）
                critical_cookies = ['web_session', 'a1', 'webId', 'websectiga']
                has_login_cookie = any(name in cookie_names for name in critical_cookies)
                
                # 检查是否没有登录弹窗
                try:
                    login_modals = self.driver.find_elements(By.CSS_SELECTOR, '[class*="login"], [class*="Login"], .login-modal')
                    has_login_modal = len(login_modals) == 0
                except:
                    has_login_modal = True
                
                if has_login_cookie and has_login_modal:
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
                    '.captcha',
                    '[class*="captcha"]',
                    '[class*="verify"]',
                    '.verification'
                ]
                
                captcha_visible = []
                for selector in captcha_selectors:
                    try:
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        for elem in elements:
                            try:
                                if elem.is_displayed():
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
                
                # 尝试点击关闭按钮
                close_clicked = False
                close_selectors = [
                    '.close',
                    '[class*="close"]',
                    'button[aria-label*="关闭"]',
                    '.modal-close'
                ]
                
                for selector in close_selectors:
                    try:
                        close_buttons = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        for btn in close_buttons:
                            try:
                                if btn.is_displayed():
                                    print(f"[INFO] 尝试点击验证码关闭按钮...")
                                    self.driver.execute_script("arguments[0].click();", btn)
                                    time.sleep(2)
                                    
                                    captcha_after = self.driver.find_elements(By.CSS_SELECTOR, selector)
                                    if not captcha_after:
                                        print(f"[SUCCESS] ✅ 验证码已关闭")
                                        close_clicked = True
                                        return True
                            except:
                                continue
                    except:
                        continue
                
                # 如果无法关闭，等待用户手动处理
                if not close_clicked:
                    print(f"[INFO] 无法自动关闭验证码，等待 {wait_time} 秒，请手动完成验证码...")
                    time.sleep(wait_time)
                    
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
                            time.sleep(wait_time // 2)
            
            except Exception as e:
                print(f"[WARNING] 验证码处理异常: {e}")
                if attempt < max_attempts - 1:
                    time.sleep(5)
        
        print(f"[WARNING] ⚠️ 验证码处理超时，但继续执行后续操作...")
        return False
    
    def check_login_status(self) -> bool:
        """
        检查当前是否已登录
        
        Returns:
            bool: 是否已登录
        """
        try:
            # 等待页面加载完成
            time.sleep(2)
            
            # 方法1: 检查是否有登录弹窗/模态框（说明未登录）
            login_modal_selectors = [
                '[class*="login-modal"]',
                '[class*="login-dialog"]',
                '[class*="signin-modal"]',
                'input[placeholder*="手机号"]',
                'input[placeholder*="验证码"]',
                'input[type="tel"]',
                '[class*="phone-login"]',
                '[class*="verify-code"]'
            ]
            
            login_modal_found = False
            for selector in login_modal_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for elem in elements:
                        try:
                            if elem.is_displayed():
                                login_modal_found = True
                                print(f"[DEBUG] 检测到登录弹窗: {selector}")
                                break
                        except:
                            continue
                    if login_modal_found:
                        break
                except:
                    continue
            
            if login_modal_found:
                print(f"[ERROR] ❌ 检测到登录弹窗，确认未登录状态")
                return False
            
            # 方法2: 检查当前URL，如果被重定向到登录页，说明未登录
            current_url = self.driver.current_url
            if '/login' in current_url.lower() or '/signin' in current_url.lower():
                print(f"[ERROR] ❌ 页面被重定向到登录页，确认未登录")
                return False
            
            # 方法3: 检查关键cookies
            cookies = self.driver.get_cookies()
            cookie_names = [c['name'] for c in cookies]
            critical_cookies = ['web_session', 'a1', 'webId']
            has_login_cookies = any(name in cookie_names for name in critical_cookies)
            
            if not has_login_cookies:
                print(f"[ERROR] ❌ 未检测到登录cookies，需要先登录")
                return False
            
            # 方法4: 检查页面元素 - 查找登录按钮或用户头像
            # 使用XPath查找包含"登录"文本的链接或按钮
            try:
                # 查找包含"登录"文本的元素
                login_elements = self.driver.find_elements(
                    By.XPATH, 
                    "//a[contains(text(), '登录')] | //button[contains(text(), '登录')] | //a[contains(@href, '/login')]"
                )
                login_button_found = False
                for elem in login_elements:
                    try:
                        if elem.is_displayed():
                            login_button_found = True
                            print(f"[DEBUG] 找到登录按钮: {elem.text[:50]}")
                            break
                    except:
                        continue
            except:
                login_button_found = False
            
            # 检查是否有用户头像/菜单（说明已登录）
            user_info_found = False
            user_selectors = [
                # 用户头像/菜单的选择器 - 更精确的选择器
                'img[class*="avatar"]',
                'img[alt*="头像"]',
                'img[alt*="avatar"]',
                '[class*="user-info"]',
                '[class*="profile"]',
                '[class*="user-avatar"]'
            ]
            
            for selector in user_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for elem in elements:
                        try:
                            if elem.is_displayed():
                                # 进一步验证：头像通常有src属性
                                src = elem.get_attribute('src') or ''
                                if src and 'http' in src:  # 有效图片URL
                                    user_info_found = True
                                    print(f"[DEBUG] 找到用户头像: {selector}")
                                    break
                        except:
                            continue
                    if user_info_found:
                        break
                except:
                    continue
            
            # 综合判断
            if login_button_found and not user_info_found:
                print(f"[ERROR] ❌ 检测到登录按钮，确认未登录状态")
                return False
            elif user_info_found:
                print(f"[SUCCESS] ✅ 已检测到用户信息，确认已登录")
                return True
            else:
                # 如果都检测不到，但cookies存在，假设已登录
                print(f"[INFO] 无法通过页面元素确认登录状态，但检测到登录cookies，假设已登录")
                return True
                
        except Exception as e:
            print(f"[ERROR] 检查登录状态时出错: {e}")
            # 如果有cookies但检查失败，保守处理：假设未登录
            return False
    
    def search_and_fetch_images(self, keyword: str, max_count=10) -> List[Dict]:
        """
        搜索并抓取图片
        
        Args:
            keyword: 搜索关键词
            max_count: 最大抓取数量
            
        Returns:
            List[Dict]: 图片信息列表
        """
        try:
            self.init_driver()
            
            # 如果Cookie已经加载过，直接使用当前页面；否则访问探索页面
            if not self.cookies_loaded:
                print("[INFO] 访问探索页面...")
                self.driver.get('https://www.xiaohongshu.com/explore')
                time.sleep(3)
            else:
                # Cookie已加载，刷新当前页面确保状态最新
                print("[INFO] Cookie已加载，刷新页面确保状态最新...")
                self.driver.refresh()
                time.sleep(3)
            
            # 严格检查登录状态 - 如果没有登录，不允许继续
            print("[INFO] 正在验证登录状态...")
            is_logged_in = self.check_login_status()
            if not is_logged_in:
                error_msg = "未登录或登录已过期，请先登录后再进行抓取"
                print(f"[ERROR] {error_msg}")
                raise Exception(error_msg)
            
            print("[SUCCESS] ✅ 登录状态验证通过，开始搜索...")
            
            # 查找搜索框并输入关键词
            try:
                print(f"[INFO] 搜索关键词: {keyword}")
                
                # 查找搜索框 - 优先使用用户提供的选择器
                search_input = None
                search_selectors = [
                    '#search-input',  # 用户提供的ID
                    'input.search-input',  # 用户提供的class
                    '.input-box input[type="text"]',  # 用户提供的结构
                    'input[placeholder*="搜索"]',
                    'input[placeholder*="小红书"]'
                ]
                
                for selector in search_selectors:
                    try:
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        for elem in elements:
                            try:
                                if elem.is_displayed():
                                    search_input = elem
                                    print(f"[DEBUG] 找到搜索框: {selector}")
                                    break
                            except:
                                continue
                        if search_input:
                            break
                    except:
                        continue
                
                if not search_input:
                    print(f"[ERROR] 未找到搜索框")
                    return []
                
                # 输入搜索关键词
                search_input.clear()
                search_input.send_keys(keyword)
                time.sleep(1)
                
                # 按回车键搜索
                search_input.send_keys(Keys.RETURN)
                time.sleep(3)
                print(f"[INFO] 搜索完成")
                
            except Exception as e:
                print(f"[ERROR] 搜索失败: {e}")
                import traceback
                traceback.print_exc()
                return []
            
            # 检测并处理验证码
            print(f"[INFO] 检测并处理验证码...")
            self._handle_captcha(wait_time=30, max_attempts=3)
            
            # 筛选"图文"选项
            try:
                print(f"[INFO] 尝试筛选'图文'内容...")
                time.sleep(2)
                
                # 查找"图文"选项 - 使用用户提供的选择器
                image_option = None
                image_selectors = [
                    '#image.channel',  # 用户提供的ID和class组合
                    '#image',  # 直接通过ID查找
                    '.channel[id="image"]',  # 用户提供的结构
                    'div.channel[id="image"]'  # 完整的结构
                ]
                
                for selector in image_selectors:
                    try:
                        elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                        for elem in elements:
                            try:
                                if elem.is_displayed():
                                    elem_id = elem.get_attribute('id')
                                    text = elem.text.strip()
                                    if elem_id == 'image' or '图文' in text:
                                        image_option = elem
                                        print(f"[DEBUG] 找到图文选项: id={elem_id}, text={text}")
                                        break
                            except:
                                continue
                        if image_option:
                            break
                    except:
                        continue
                
                # 通过JavaScript查找（备用方法）
                if not image_option:
                    try:
                        result = self.driver.execute_script("""
                            // 优先通过ID查找
                            var elem = document.getElementById('image');
                            if (elem && elem.classList.contains('channel')) {
                                return elem;
                            }
                            
                            // 遍历所有.channel元素
                            var elements = document.querySelectorAll('.channel');
                            for (var i = 0; i < elements.length; i++) {
                                if (elements[i].id === 'image') {
                                    return elements[i];
                                }
                                var text = elements[i].textContent || '';
                                if (text.trim() === '图文') {
                                    return elements[i];
                                }
                            }
                            return null;
                        """)
                        if result:
                            image_option = result
                            print(f"[DEBUG] 通过JavaScript找到图文选项")
                    except Exception as js_err:
                        print(f"[WARNING] JavaScript查找失败: {js_err}")
                
                if image_option:
                    # 滚动到元素可见
                    try:
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", image_option)
                        time.sleep(0.5)
                    except:
                        pass
                    
                    # 点击图文选项
                    try:
                        self.driver.execute_script("arguments[0].click();", image_option)
                        print(f"[SUCCESS] ✅ 已切换到'图文'筛选")
                        time.sleep(2)
                    except Exception as e:
                        print(f"[WARNING] 点击图文选项失败: {e}")
                else:
                    print(f"[WARNING] 未找到'图文'选项，继续执行...")
                    
            except Exception as e:
                print(f"[WARNING] 筛选图文失败: {e}")
            
            # 开始抓取图片
            images = []
            seen_urls = set()
            
            print(f"[INFO] 开始查找图文内容...")
            
            scroll_count = 0
            no_new_content_count = 0
            max_no_new_content = 5
            prev_image_count = 0
            
            while len(images) < max_count:
                scroll_count += 1
                
                print(f"[INFO] 第 {scroll_count} 次滚动... (已收集 {len(images)}/{max_count})")
                
                # 找到可滚动的容器 - 使用用户提供的选择器
                scrollable_container = None
                try:
                    container_selectors = [
                        '#channel-container',  # 用户提供的ID
                        '.channel-scroll-container',  # 用户提供的class
                        '.scroll-container.channel-scroll-container',  # 用户提供的完整选择器
                        '.scroll-container',
                        '[class*="scroll-container"]'
                    ]
                    
                    for selector in container_selectors:
                        try:
                            containers = self.driver.find_elements(By.CSS_SELECTOR, selector)
                            for container in containers:
                                try:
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
                
                # 使用容器滚动
                if scrollable_container:
                    try:
                        container_scroll_height = self.driver.execute_script("return arguments[0].scrollHeight", scrollable_container)
                        container_client_height = self.driver.execute_script("return arguments[0].clientHeight", scrollable_container)
                        container_current_scroll = self.driver.execute_script("return arguments[0].scrollTop", scrollable_container)
                        
                        print(f"[DEBUG] 容器信息 - 总高度: {container_scroll_height}, 可见高度: {container_client_height}, 当前滚动: {container_current_scroll}")
                        
                        viewport_height = self.driver.execute_script("return window.innerHeight")
                        scroll_amount = min(viewport_height, container_scroll_height - container_current_scroll - 100)
                        
                        if scroll_amount > 100:
                            new_scroll_pos = container_current_scroll + scroll_amount
                            
                            print(f"[INFO] 使用容器滚动: {container_current_scroll} -> {new_scroll_pos} (滚动 {scroll_amount}px)")
                            
                            self.driver.execute_script("arguments[0].scrollTop = arguments[1];", scrollable_container, new_scroll_pos)
                            time.sleep(2)
                            
                            # 触发scroll事件
                            self.driver.execute_script("""
                                var container = arguments[0];
                                var scrollEvt = new Event('scroll', { bubbles: true });
                                container.dispatchEvent(scrollEvt);
                            """, scrollable_container)
                            time.sleep(2)
                            
                            # 验证滚动
                            container_new_scroll = self.driver.execute_script("return arguments[0].scrollTop", scrollable_container)
                            if container_new_scroll > container_current_scroll:
                                print(f"[SUCCESS] ✅ 容器滚动成功: {container_current_scroll} -> {container_new_scroll}")
                            else:
                                print(f"[WARNING] 容器滚动未生效")
                        else:
                            # 滚动到底部
                            self.driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight;", scrollable_container)
                            time.sleep(2)
                            
                            self.driver.execute_script("""
                                var container = arguments[0];
                                container.dispatchEvent(new Event('scroll', { bubbles: true }));
                            """, scrollable_container)
                            time.sleep(2)
                    except Exception as e:
                        print(f"[WARNING] 容器滚动失败: {e}")
                else:
                    # 如果没有找到容器，使用window滚动
                    self.driver.execute_script("window.scrollBy(0, window.innerHeight);")
                    time.sleep(2)
                
                # 查找图片
                try:
                    all_imgs = self.driver.find_elements(By.TAG_NAME, 'img')
                    print(f"[DEBUG] 页面上共有 {len(all_imgs)} 个图片元素")
                    
                    new_images_count = 0
                    
                    for img in all_imgs:
                        if len(images) >= max_count:
                            break
                        
                        try:
                            src = img.get_attribute('src')
                            if not src or 'http' not in src:
                                continue
                            
                            # 只处理小红书图片
                            if not ('xiaohongshu' in src or 'xhscdn' in src or 'sns' in src):
                                continue
                            
                            # 过滤头像和小图标
                            if 'avatar' in src.lower() or 'icon' in src.lower():
                                continue
                            
                            # 过滤小尺寸（从URL中）
                            if any(size in src for size in ['50x50', '100x100', '150x150', '200x200']):
                                continue
                            
                            # 获取图片的实际尺寸进行严格过滤（与抖音保持一致）
                            try:
                                natural_width = self.driver.execute_script("return arguments[0].naturalWidth;", img)
                                natural_height = self.driver.execute_script("return arguments[0].naturalHeight;", img)
                                
                                if natural_width and natural_height:
                                    print(f"[DEBUG] 图片尺寸: {natural_width}x{natural_height}")
                                    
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
                                    
                                    print(f"[INFO] ✅ 图片通过尺寸检查: {natural_width}x{natural_height}, 宽高比: {aspect_ratio:.2f}")
                                else:
                                    print(f"[WARNING] 无法获取图片尺寸，跳过")
                                    continue
                            except Exception as e:
                                print(f"[WARNING] 获取图片尺寸失败: {e}，跳过此图片")
                                continue
                            
                            # 转换为高清URL
                            hd_url = self._convert_to_hd_url(src)
                            
                            if hd_url not in seen_urls:
                                seen_urls.add(hd_url)
                                images.append({
                                    'url': hd_url,
                                    'source': f'xiaohongshu_search_{keyword}',
                                    'timestamp': datetime.now().isoformat()
                                })
                                new_images_count += 1
                                print(f"[SUCCESS] ✅ 已收集 {len(images)}/{max_count} 张图片")
                        except Exception as e:
                            print(f"[WARNING] 处理图片时出错: {e}")
                            continue
                    
                    if new_images_count > 0:
                        print(f"[INFO] 本次滚动收集到 {new_images_count} 张新图片")
                    else:
                        print(f"[WARNING] 本次滚动未收集到新图片")
                        no_new_content_count += 1
                except Exception as e:
                    print(f"[WARNING] 查找图片失败: {e}")
                
                # 检查是否还有新内容
                current_image_count = len(images)
                if current_image_count == prev_image_count:
                    no_new_content_count += 1
                    if no_new_content_count >= max_no_new_content:
                        print(f"[INFO] 连续 {max_no_new_content} 次未发现新内容，停止滚动")
                        break
                else:
                    no_new_content_count = 0
                    prev_image_count = current_image_count
                
                # 如果已达到目标数量，退出循环
                if len(images) >= max_count:
                    print(f"[SUCCESS] ✅ 已收集到目标数量 {max_count} 张图片")
                    break
                
                time.sleep(1)
            
            print(f"成功抓取 {len(images)} 张图片")
            return images[:max_count] if max_count else images
            
        except Exception as e:
            print(f"抓取图片失败: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    def _convert_to_hd_url(self, url):
        """
        转换图片URL为高清版本
        """
        try:
            # 移除尺寸限制
            import re
            # 将类似 format/quality 的参数移除，获取原图
            if 'format' in url:
                url = re.sub(r'[?&]format=[^&]*', '', url)
            if 'quality' in url:
                url = re.sub(r'[?&]quality=[^&]*', '', url)
            # 移除尺寸参数
            url = re.sub(r'[?&](w|h|width|height)=\d+', '', url)
            return url
        except:
            return url
    
    def close(self):
        """关闭浏览器"""
        if self.driver:
            self.driver.quit()
            self.driver = None

