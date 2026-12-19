#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import re
import logging
import ipaddress  # 2026-12-18 15:05 修改：用于校验DNS解析出的IP是否为内网/保留地址
import socket  # 2026-12-18 15:05 修改：用于域名DNS解析校验
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from PIL import Image
from io import BytesIO
from ui.icons import resource_path

logger = logging.getLogger(__name__)

class FaviconService:
    """网站图标获取服务"""
    
    def __init__(self, cache_dir, config=None):
        """
        初始化图标获取服务
        
        Args:
            cache_dir: 图标缓存目录
            config: 可选配置对象；传入后按 favicon.allow_network / favicon.icon_source 控制联网行为
        """
        self.cache_dir = cache_dir
        self.config = config  # 2026-12-18 12:59 修改：注入配置对象，用于联网开关与图标来源控制
        self.max_icon_bytes = 2 * 1024 * 1024  # 2026-12-18 12:59 修改：限制图标下载大小，防止异常大文件写入
        self.max_page_bytes = 2 * 1024 * 1024  # 2026-12-18 15:05 修改：限制网页/标题探测读取大小，防止整页无上限载入内存
        self.verify_dns = True  # 2026-12-18 15:05 修改：是否启用域名DNS解析校验（离线/测试环境可关闭）
        os.makedirs(cache_dir, exist_ok=True)
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        # 添加默认超时设置
        self.timeout = 10  # 默认超时10秒
        
        # 保存应用根目录，用于生成相对路径
        self.app_root = os.path.abspath(".")
        
        logger.info(f"图标缓存目录: {cache_dir}")
    
    def is_network_fetch_enabled(self):
        """是否允许联网获取图标/标题；未注入配置时保持原有行为"""
        # 2026-12-18 12:59 修改：应用运行时由配置控制（默认关闭），独立调用未注入配置时保持兼容
        if self.config is None:
            return True
        try:
            return bool(self.config.get("favicon", "allow_network", False))
        except Exception:
            return False
    
    def use_google_icon_source(self):
        """是否允许使用 Google favicon 服务作为后备来源"""
        # 2026-12-18 12:59 修改：按配置 favicon.icon_source 决定是否回退 Google 服务
        if self.config is None:
            return True
        try:
            return str(self.config.get("favicon", "icon_source", "site")).lower() == "google"
        except Exception:
            return False
    
    def _is_safe_remote_url(self, url):
        """仅允许 http/https 且非本机/内网地址（含DNS解析结果）的远程地址"""
        # 2026-12-18 12:59 修改：校验远程图标/页面地址协议与内网地址，防止 file: 或内网探测
        # 2026-12-18 15:05 修改：补充 .localhost 后缀拒绝与域名DNS解析校验，防止域名指向内网绕过IP字面量检查
        try:
            parsed = urlparse(url)
            if parsed.scheme not in ("http", "https"):
                return False
            host = (parsed.hostname or "").strip().lower()
            if not host or host == "localhost" or host.endswith(".localhost"):
                return False
            try:
                ip = ipaddress.ip_address(host)
                if (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
                        or ip.is_unspecified or ip.is_multicast):
                    return False
                return True
            except ValueError:
                pass
            return self._host_resolves_to_public(host)
        except Exception:
            return False

    def _host_resolves_to_public(self, host):
        """解析域名并确认所有解析结果均为公网地址"""
        # 2026-12-18 15:05 修改：新增DNS解析校验，解析失败或存在内网/本机/保留地址均拒绝
        if not getattr(self, "verify_dns", True):
            return True
        try:
            infos = socket.getaddrinfo(host, None)
        except Exception:
            return False
        if not infos:
            return False
        for info in infos:
            try:
                addr = str(info[4][0]).split("%")[0]
                ip = ipaddress.ip_address(addr)
            except Exception:
                return False
            if (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
                    or ip.is_unspecified or ip.is_multicast):
                return False
        return True

    def _safe_request(self, method, url, stream=False, max_redirects=3):
        """发起请求并逐跳校验重定向目标，阻止跳转到本机/内网地址"""
        # 2026-12-18 15:05 修改：关闭requests自动重定向，改为手动逐跳校验，防止302跳转到内网/本机
        current_url = url
        for _ in range(max_redirects + 1):
            if not self._is_safe_remote_url(current_url):
                logger.warning(f"拒绝不安全的请求地址: {current_url}")
                return None
            response = self.session.request(
                method, current_url, stream=stream, timeout=self.timeout, allow_redirects=False
            )
            location = response.headers.get("Location")
            if response.status_code in (301, 302, 303, 307, 308) and location:
                current_url = urljoin(current_url, location)
                try:
                    response.close()
                except Exception:
                    pass
                continue
            return response
        logger.warning(f"重定向次数过多，终止请求: {url}")
        return None

    def _read_limited(self, response, max_bytes):
        """流式读取响应体，超过上限时抛出ValueError"""
        # 2026-12-18 15:05 修改：流式读取并限制最大字节数，避免网页/图片无上限载入内存
        chunks = []
        total = 0
        for chunk in response.iter_content(chunk_size=8192):
            if not chunk:
                continue
            total += len(chunk)
            if total > max_bytes:
                raise ValueError("响应内容超过大小限制")
            chunks.append(chunk)
        return b"".join(chunks)

    def _fetch_html_text(self, url):
        """安全获取网页HTML文本（逐跳校验重定向+读取上限）"""
        # 2026-12-18 15:05 修改：统一网页请求的安全校验与大小限制，供标题获取与图标解析复用
        response = self._safe_request("GET", url, stream=True)
        if response is None:
            return None
        try:
            if response.status_code != 200:
                logger.warning(f"获取网页失败: {response.status_code}")
                return None
            raw = self._read_limited(response, self.max_page_bytes)
            encoding = response.encoding
            if not encoding or str(encoding).lower() in ("iso-8859-1", "latin-1"):
                encoding = "utf-8"
            return raw.decode(encoding, errors="replace")
        finally:
            try:
                response.close()
            except Exception:
                pass
    
    def check_local_icon_exists(self, url):
        """
        检查本地缓存中是否已存在该URL对应的图标
        
        Args:
            url: 网站URL
            
        Returns:
            如果存在返回图标路径，否则返回None
        """
        # 规范化URL
        if not url.startswith(('http://', 'https://')):
            url = f'https://{url}'
            
        # 从URL中提取域名
        domain = urlparse(url).netloc
        
        # 检查缓存
        cache_key = self._get_cache_key(domain)
        cached_path = os.path.join(self.cache_dir, cache_key)
        
        if os.path.exists(cached_path):
            logger.info(f"找到本地缓存图标: {cached_path}")
            return self._convert_to_relative_path(cached_path)
        
        return None
    
    def get_favicon(self, url, min_size=16, prefer_size=32, force_refresh=False):
        """
        获取网站图标
        
        Args:
            url: 网站URL
            min_size: 最小图标尺寸
            prefer_size: 首选图标尺寸
            force_refresh: 是否强制刷新，忽略缓存
            
        Returns:
            图标的路径 (相对路径或默认图标路径)
        """
        # 规范化URL
        if not url.startswith(('http://', 'https://')):
            url = f'https://{url}'
            
        # 从URL中提取域名
        domain = urlparse(url).netloc
        
        # 检查缓存
        cache_key = self._get_cache_key(domain)
        cached_path = os.path.join(self.cache_dir, cache_key)
        
        # 如果不强制刷新且缓存存在，使用缓存
        if not force_refresh and os.path.exists(cached_path):
            logger.info(f"使用缓存的图标: {cached_path}")
            return self._convert_to_relative_path(cached_path)
        
        # 如果强制刷新，记录日志
        if force_refresh and os.path.exists(cached_path):
            logger.info(f"强制刷新图标: {domain}")
        
        # 2026-12-18 12:59 修改：联网获取受设置开关控制，默认关闭时直接返回默认图标
        default_icon = "resources/icons/globe.png"
        if not self.is_network_fetch_enabled():
            logger.debug(f"未启用联网获取图标，使用默认图标: {domain}")
            return default_icon
        
        # 尝试获取图标
        icon_url = self._fetch_favicon(url, min_size, prefer_size)
        
        if not icon_url:
            # 2026-12-18 12:59 修改：仅当图标来源配置为 google 时才使用 Google 服务
            if self.use_google_icon_source():
                icon_url = f"https://www.google.com/s2/favicons?domain={domain}&sz=64"
                logger.info(f"使用Google favicon服务: {icon_url}")
            else:
                logger.info(f"目标网站未找到可用图标，且未启用Google图标源: {domain}")
                return default_icon
        
        # 下载图标
        tmp_path = cached_path + ".tmp"  # 2026-12-18 12:59 修改：先写临时文件再原子替换
        try:
            if not self._is_safe_remote_url(icon_url):
                logger.warning(f"拒绝不安全的图标地址: {icon_url}")
                return default_icon
            # 2026-12-18 15:05 修改：改用逐跳校验重定向的安全请求下载图标
            response = self._safe_request("GET", icon_url, stream=True)
            if response is None:
                return default_icon
            try:
                if response.status_code == 200:
                    # 保存到缓存（限制大小 + 原子替换）
                    # 2026-12-18 12:59 修改：增加下载大小上限并原子落盘，避免半截文件与超大文件
                    total = 0
                    with open(tmp_path, 'wb') as f:
                        for chunk in response.iter_content(1024):
                            total += len(chunk)
                            if total > self.max_icon_bytes:
                                raise ValueError("图标文件超过大小限制")
                            f.write(chunk)
                    os.replace(tmp_path, cached_path)
                    
                    logger.info(f"图标已保存到: {cached_path}")
                    return self._convert_to_relative_path(cached_path)
            finally:
                try:
                    response.close()
                except Exception:
                    pass
        except Exception as e:
            logger.error(f"下载图标失败: {e}")
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except OSError:
                pass
        
        # 如果下载失败，返回默认图标(使用相对路径)
        logger.info(f"使用默认图标: {default_icon}")
        return default_icon
    
    def get_website_title(self, url):
        """
        获取网站标题
        
        Args:
            url: 网站URL
            
        Returns:
            网站标题，如果获取失败则返回None
        """
        try:
            # 2026-12-18 12:59 修改：联网获取标题受设置开关控制，默认关闭
            if not self.is_network_fetch_enabled():
                logger.debug("未启用联网获取标题")
                return None
            # 规范化URL
            if not url.startswith(('http://', 'https://')):
                url = f'https://{url}'
            # 2026-12-18 15:05 修改：改用统一安全请求（逐跳校验重定向+读取限流）获取页面，替代无上限整页读取
            html_text = self._fetch_html_text(url)
            if html_text:
                soup = BeautifulSoup(html_text, 'html.parser')
                title_tag = soup.find('title')
                if title_tag:
                    return title_tag.text.strip()
        except Exception as e:
            logger.error(f"获取网站标题失败: {e}")
        
        return None
    
    def _fetch_favicon(self, url, min_size=16, prefer_size=32):
        """
        从网站获取favicon
        
        Args:
            url: 网站URL
            min_size: 最小图标尺寸
            prefer_size: 首选图标尺寸
            
        Returns:
            图标URL，如果获取失败则返回None
        """
        try:
            # 2026-12-18 15:05 修改：改用统一安全请求（逐跳校验重定向+读取限流）获取网站HTML
            html_text = self._fetch_html_text(url)
            if html_text is None:
                logger.warning(f"获取网站HTML失败: {url}")
                return self._try_default_favicon(url)
            
            # 解析HTML
            soup = BeautifulSoup(html_text, 'html.parser')
            
            # 收集所有可能的图标
            icons = []
            
            # 查找link标签中的图标
            for link in soup.find_all('link', rel=True, href=True):
                rel = link['rel']
                if not isinstance(rel, list):
                    rel = [rel]
                
                rel_str = ' '.join(rel).lower()
                
                if 'icon' in rel_str or 'shortcut icon' in rel_str:
                    href = link['href']
                    icon_url = urljoin(url, href)
                    
                    # 获取尺寸信息
                    size = 0
                    if link.get('sizes'):
                        size_match = re.search(r'(\d+)x\d+', link['sizes'])
                        if size_match:
                            size = int(size_match.group(1))
                    
                    # 设置优先级
                    priority = 3
                    if 'shortcut icon' in rel_str or rel_str == 'icon':
                        priority = 3
                    elif rel_str == 'apple-touch-icon':
                        priority = 2
                    elif 'apple-touch-icon' in rel_str:
                        priority = 1
                    
                    icons.append({
                        'url': icon_url,
                        'size': size,
                        'priority': priority
                    })
            
            # 添加默认的favicon.ico位置
            base_url = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
            icons.append({
                'url': f"{base_url}/favicon.ico",
                'size': 0,
                'priority': 4
            })
            
            # 按优先级和尺寸排序图标
            icons.sort(key=lambda x: (-x['priority'], -x['size']))
            
            # 尝试获取每个图标
            for icon in icons:
                try:
                    # 2026-12-18 12:59 修改：跳过非 http/https 或内网/本机图标地址
                    if not self._is_safe_remote_url(icon['url']):
                        logger.warning(f"跳过不安全的图标地址: {icon['url']}")
                        continue
                    # 检查图标是否存在
                    # 2026-12-18 15:05 修改：HEAD与尺寸探测改用逐跳校验的安全请求，尺寸探测限制读取大小
                    head_response = self._safe_request("HEAD", icon['url'])
                    if head_response is not None and head_response.status_code == 200:
                        # 如果图标没有尺寸信息，尝试获取
                        if icon['size'] == 0:
                            try:
                                img_response = self._safe_request("GET", icon['url'], stream=True)
                                if img_response is not None and img_response.status_code == 200:
                                    try:
                                        img_bytes = self._read_limited(img_response, self.max_icon_bytes)
                                        img = Image.open(BytesIO(img_bytes))
                                        icon['size'] = min(img.width, img.height)
                                    finally:
                                        try:
                                            img_response.close()
                                        except Exception:
                                            pass
                            except (requests.RequestException, IOError, ValueError) as e:
                                logger.warning(f"获取图标尺寸失败: {e}")
                        
                        # 检查图标尺寸是否符合要求
                        if icon['size'] >= min_size:
                            logger.info(f"找到图标: {icon['url']} (尺寸: {icon['size']})")
                            return icon['url']
                except Exception as e:
                    logger.warning(f"检查图标失败: {icon['url']} - {e}")
            
            # 如果没有找到符合尺寸要求的图标，返回第一个可用的图标
            for icon in icons:
                try:
                    # 2026-12-18 12:59 修改：同上，跳过不安全图标地址
                    if not self._is_safe_remote_url(icon['url']):
                        continue
                    # 2026-12-18 15:05 修改：备选图标可用性检查改用逐跳校验的安全请求
                    head_response = self._safe_request("HEAD", icon['url'])
                    if head_response is not None and head_response.status_code == 200:
                        logger.info(f"使用备选图标: {icon['url']}")
                        return icon['url']
                except (requests.RequestException, IOError) as e:
                    logger.warning(f"检查图标可用性失败: {e}")
            
            # 如果所有尝试都失败，返回None
            return None
            
        except Exception as e:
            logger.error(f"获取图标失败: {e}")
            return self._try_default_favicon(url)
    
    def _try_default_favicon(self, url):
        """尝试获取默认的favicon.ico"""
        try:
            base_url = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
            favicon_url = f"{base_url}/favicon.ico"
            
            # 2026-12-18 15:05 修改：默认favicon.ico探测改用逐跳校验的安全请求
            head_response = self._safe_request("HEAD", favicon_url)
            if head_response is not None and head_response.status_code == 200:
                logger.info(f"使用默认favicon.ico: {favicon_url}")
                return favicon_url
        except Exception as e:
            logger.warning(f"获取默认favicon.ico失败: {e}")
        
        return None
    
    def _get_cache_key(self, domain):
        """生成缓存键"""
        # 移除非法文件名字符
        safe_domain = re.sub(r'[\\/*?:"<>|]', '_', domain)
        return f"{safe_domain}.png"
    
    def _convert_to_relative_path(self, absolute_path):
        """
        将绝对路径转换为相对于应用根目录的相对路径
        
        Args:
            absolute_path: 绝对路径
            
        Returns:
            相对路径，如果无法转换则返回原路径
        """
        try:
            # 如果是应用自带的默认图标，直接返回其相对路径
            if "resources/icons/globe.png" in absolute_path:
                return "resources/icons/globe.png"
                
            # 尝试将绝对路径转换为相对路径
            rel_path = os.path.relpath(absolute_path, self.app_root)
            logger.debug(f"转换图标路径: {absolute_path} -> {rel_path}")
            return rel_path
        except Exception as e:
            logger.warning(f"无法转换为相对路径: {absolute_path}, 错误: {e}")
            return absolute_path