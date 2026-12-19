#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import logging
import traceback
import re
import json
import html as html_lib  # 2026-12-18 13:35 修改：导入html解析增加HTML实体还原支持
import tempfile  # 2026-12-18 13:35 修改：导出改为临时文件+原子替换，需tempfile
from bs4 import BeautifulSoup
from urllib.parse import urlparse
from PyQt5.QtCore import QObject, pyqtSignal

logger = logging.getLogger(__name__)

class ImportExportService(QObject):
    """书签导入导出服务"""
    
    # 定义信号
    import_progress = pyqtSignal(int, str)
    export_progress = pyqtSignal(int, str)
    
    # 2026-12-18 13:35 修改：导入解析安全上限常量（最大嵌套深度、最大节点数、JSON文件大小上限）
    MAX_IMPORT_DEPTH = 50
    MAX_IMPORT_NODES = 50000
    MAX_JSON_FILE_MB = 50
    
    def __init__(self, data_manager):
        super().__init__()
        self.data_manager = data_manager
    
    # 2026-12-18 13:35 修改：新增导入数据递归清洗方法（字段白名单、协议过滤、深度/节点数限制）
    def _sanitize_imported_items(self, raw_items, depth=0, counter=None):
        """递归清洗导入的书签dict，返回只含合法folder/url节点的字典"""
        if counter is None:
            counter = [0]
        if depth > self.MAX_IMPORT_DEPTH or not isinstance(raw_items, dict):
            if depth > self.MAX_IMPORT_DEPTH:
                logger.warning(f"导入数据嵌套深度超过上限 {self.MAX_IMPORT_DEPTH}，已截断")
            return {}
        cleaned = {}
        for name, item in raw_items.items():
            if counter[0] >= self.MAX_IMPORT_NODES:
                logger.warning(f"导入节点数超过上限 {self.MAX_IMPORT_NODES}，已截断")
                break
            if not isinstance(name, str) or not name.strip() or not isinstance(item, dict):
                continue
            item_type = item.get("type")
            clean_name = name.strip()
            if item_type == "folder":
                children = self._sanitize_imported_items(item.get("children", {}), depth + 1, counter)
                counter[0] += 1
                cleaned[clean_name] = {"type": "folder", "children": children}
            elif item_type == "url":
                url = item.get("url")
                if not isinstance(url, str) or not url.strip() or self._is_unsafe_bookmark_url(url):
                    continue
                url = url.strip()
                item_name = item.get("name")
                if not isinstance(item_name, str) or not item_name.strip():
                    item_name = url
                icon = item.get("icon", "")
                if not isinstance(icon, str):
                    icon = ""
                counter[0] += 1
                cleaned[clean_name] = {
                    "type": "url",
                    "url": url,
                    "name": item_name.strip(),
                    "icon": icon
                }
        return cleaned
    
    # 2026-12-18 13:35 修改：新增正则链接提取辅助方法，兼容单双引号/无引号及HTML实体还原
    def _extract_links_with_regex(self, html_content):
        """从HTML字符串中提取 (url, text) 列表，自动还原HTML实体"""
        links = []
        pattern = re.compile(
            r'<A\b[^>]*?\bHREF\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s>]+))[^>]*>(.*?)</A\s*>',
            re.IGNORECASE | re.DOTALL
        )
        for m in pattern.finditer(html_content or ""):
            url = m.group(1) if m.group(1) is not None else (m.group(2) if m.group(2) is not None else m.group(3))
            raw_text = m.group(4) or ""
            text = re.sub(r'<[^>]+>', '', raw_text)
            links.append((html_lib.unescape(url or "").strip(), html_lib.unescape(text).strip()))
        return links
    
    # 2026-12-18 13:35 修改：新增统一安全HTML清洗方法，供HTML主解析与兜底解析复用
    def _build_clean_soup(self, html_content):
        """统一使用BeautifulSoup解析+手动安全清洗。
        2026-12-18 13:50 修改：实测lxml Cleaner会截断畸形/未闭合DT的Netscape书签DL（10000条仅剩252条），
        因此改用BeautifulSoup的html.parser完整解析后再执行_manual_clean_html，保证不丢条目。"""
        soup = BeautifulSoup(html_content, 'html.parser')
        return self._manual_clean_html(soup)
    
    # 2026-12-18 13:35 修改：新增导出原子写文件方法，避免写入中断产生损坏文件
    def _atomic_write_file(self, file_path, write_callback):
        """同目录临时文件写入后os.replace原子替换目标文件"""
        dir_name = os.path.dirname(os.path.abspath(file_path)) or "."
        fd, tmp_path = tempfile.mkstemp(prefix=".tmp_urlnav_export_", dir=dir_name)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                write_callback(f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, file_path)
        except Exception:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except OSError:
                pass
            raise
    
    def import_json(self, file_path):
        """
        从JSON文件导入书签
        
        Args:
            file_path: JSON文件路径
            
        Returns:
            导入的书签数量
        """
        try:
            # 检查文件是否存在
            if not os.path.exists(file_path):
                logger.error(f"文件不存在: {file_path}")
                self.import_progress.emit(100, "导入失败: 文件不存在")
                return 0
                
            self.import_progress.emit(0, "正在读取JSON文件...")
            
            # 2026-12-18 13:35 修改：JSON导入增加文件大小上限，避免超大文件占用内存
            file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
            if file_size_mb > self.MAX_JSON_FILE_MB:
                logger.error(f"JSON文件太大: {file_size_mb:.2f} MB，超过 {self.MAX_JSON_FILE_MB} MB 限制")
                self.import_progress.emit(100, f"导入失败: 文件太大 ({file_size_mb:.2f} MB)")
                return 0
            
            # 读取JSON文件
            with open(file_path, 'r', encoding='utf-8') as f:
                try:
                    imported_data = json.load(f)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    logger.error("文件不是有效的JSON格式")
                    self.import_progress.emit(100, "导入失败: 文件不是有效的JSON格式")
                    return 0
            
            # 验证数据结构
            self.import_progress.emit(20, "正在验证数据结构...")
            if not isinstance(imported_data, dict):
                logger.error("JSON数据结构不正确，预期是对象/字典")
                self.import_progress.emit(100, "导入失败: JSON数据结构不正确")
                return 0
            
            # 2026-12-18 13:35 修改：递归预校验/清洗JSON导入数据（字段白名单、协议过滤、深度与节点数限制）
            cleaned_data = self._sanitize_imported_items(imported_data)
            if not cleaned_data:
                logger.error("JSON数据结构不符合书签格式或没有有效书签")
                self.import_progress.emit(100, "导入失败: JSON数据结构不符合书签格式")
                return 0
            
            # 先计算导入项目数量，再写入数据并刷新
            count = self._count_items(cleaned_data)
            
            # 导入到数据结构
            self.import_progress.emit(50, "正在导入数据...")
            
            # 在已导入文件夹下导入
            base_name = "已导入(JSON)"
            folder_name = base_name
            counter = 2
            while folder_name in self.data_manager.data:
                folder_name = f"{base_name}({counter})"
                counter += 1
            
            # 添加到数据管理器
            self.data_manager.data[folder_name] = {
                "type": "folder",
                "children": cleaned_data
            }
            
            # 保存并刷新
            self.data_manager.data_changed.emit()
            
            self.import_progress.emit(100, f"导入完成，共导入 {count} 个项目")
            logger.info(f"从 {file_path} 导入了 {count} 个书签")
            return count
            
        except Exception as e:
            logger.error(f"导入JSON书签失败: {e}")
            logger.error(traceback.format_exc())
            self.import_progress.emit(100, f"导入失败: {str(e)}")
            return 0
    
    def import_html(self, file_path):
        """
        从HTML文件导入书签（平铺+重建层级兜底方案，含调试输出，修复同名文件夹KeyError）
        """
        try:
            # 检查文件是否存在
            if not os.path.exists(file_path):
                logger.error(f"文件不存在: {file_path}")
                self.import_progress.emit(100, "导入失败: 文件不存在")
                return 0
                
            self.import_progress.emit(0, "正在读取文件...")
            
            # 检查文件大小
            file_size = os.path.getsize(file_path)
            file_size_mb = file_size / (1024*1024)
            logger.info(f"导入文件大小: {file_size_mb:.2f} MB")
            logger.info(f"导入文件路径: {file_path}")
            
            # 文件大小限制检查
            MAX_FILE_SIZE_MB = 5  # 5MB
            if file_size_mb > MAX_FILE_SIZE_MB:
                logger.error(f"文件太大: {file_size_mb:.2f} MB，超过 {MAX_FILE_SIZE_MB} MB 限制")
                self.import_progress.emit(100, f"导入失败: 文件太大 ({file_size_mb:.2f} MB)，超过 {MAX_FILE_SIZE_MB} MB 限制")
                return 0
                
            if file_size == 0:
                logger.error("文件为空")
                self.import_progress.emit(100, "导入失败: 文件为空")
                return 0
                
            # 只读取一次文件内容
            encodings = ['utf-8', 'gbk', 'gb2312', 'latin-1']
            html_content = None
            used_encoding = None
            for encoding in encodings:
                try:
                    with open(file_path, 'r', encoding=encoding, errors='replace') as f:
                        html_content = f.read()
                    used_encoding = encoding
                    logger.info(f"成功使用 {encoding} 编码读取文件")
                    break
                except Exception as e:
                    logger.warning(f"使用 {encoding} 编码读取文件失败: {e}")
            if not html_content:
                logger.error("无法读取文件内容")
                self.import_progress.emit(100, "导入失败: 无法读取文件内容")
                return 0
            logger.debug(f"文件内容长度: {len(html_content)} 字符")  # 2026-12-18 13:35 修改：导入日志脱敏，不再输出HTML片段
            
            # HTML安全验证
            self.import_progress.emit(5, "正在验证HTML结构...")
            
            # 基本结构验证
            if not self._is_valid_html_structure(html_content):
                logger.error("HTML结构无效或可能存在安全风险")
                self.import_progress.emit(100, "导入失败: HTML结构无效或可能存在安全风险")
                return 0
            
            # 检查DL标签
            if '<DL>' not in html_content.upper() and '<DL ' not in html_content.upper():
                logger.warning("文件中未找到DL标签，尝试用通用解析方式")
                return self._import_html_chunked(file_path)
                
            self.import_progress.emit(10, "正在解析HTML...")
            
            # 2026-12-18 13:35 修改：抽离统一安全清洗方法_build_clean_soup，HTML主解析/兜底解析复用
            soup = self._build_clean_soup(html_content)
            
            dl = soup.find('dl')
            logger.info(f"soup.find('dl') 结果是否找到: {dl is not None}")  # 2026-12-18 13:35 修改：日志脱敏，不输出整棵DL树
            if not dl:
                logger.error("未找到<DL>结构，尝试正则兜底...")
                # 2026-12-18 13:35 修改：兜底解析改用支持单双引号与HTML实体还原的正则提取
                links = self._extract_links_with_regex(html_content)
                logger.info(f"正则兜底提取到 {len(links)} 个链接")
                if links:
                    imported_data = {"未分类导入链接": {"type": "folder", "children": {}}}
                    container = imported_data["未分类导入链接"]["children"]
                    accepted = 0
                    for url, name in links:
                        if self._is_unsafe_bookmark_url(url) or accepted >= self.MAX_IMPORT_NODES:
                            continue
                        accepted += 1
                        url_item = {
                            "type": "url",
                            "url": url,
                            "name": name.strip() or url,
                            "icon": ""
                        }
                        final_name = name.strip() or url
                        counter = 1
                        while final_name in container:
                            final_name = f"{name.strip() or url} ({counter})"
                            counter += 1
                        container[final_name] = url_item
                    # === 修正：所有导入内容放入"已导入"文件夹 ===
                    base_name = "已导入(HTML)"
                    folder_name = base_name
                    counter = 2
                    while folder_name in self.data_manager.data:
                        folder_name = f"{base_name}({counter})"
                        counter += 1
                    self.data_manager.data[folder_name] = {
                        "type": "folder",
                        "children": imported_data
                    }
                    self.data_manager.data_changed.emit()
                    self.import_progress.emit(100, f"导入完成，共导入 {accepted} 个链接")
                    return accepted
                self.import_progress.emit(100, "导入失败: 未找到书签结构")
                return 0
            
            # 步骤1：基于文档遍历顺序和DL层级重建树形结构
            # 放弃使用 dt.parent，因为 html.parser 对无闭合的 <DT> 标签会产生错误嵌套
            final_data = {}
            # stack 维护每个深度的当前父容器 children 字典
            # 深度 0 对应根容器 final_data
            stack = {0: final_data}
            
            # 使用 find_all 按文档出现顺序遍历所有文件夹(H3)和链接(A)
            # 2026-12-18 13:35 修改：增加最大嵌套深度与节点数上限，防止畸形HTML（未闭合DL/异常嵌套）导致无限加深目录
            node_count = 0
            for tag in dl.find_all(['h3', 'a']):
                if node_count >= self.MAX_IMPORT_NODES:
                    logger.warning(f"导入节点数超过上限 {self.MAX_IMPORT_NODES}，已截断剩余内容")
                    break
                # 计算当前元素的 DL 祖先数量作为深度
                depth = len(tag.find_parents('dl'))
                if depth == 0:
                    depth = 1  # 至少在第一层
                if depth > self.MAX_IMPORT_DEPTH:
                    logger.warning(f"跳过嵌套层级过深({depth})的节点")
                    continue
                
                # 寻找最近的有效父层级
                parent_depth = depth - 1
                while parent_depth > 0 and parent_depth not in stack:
                    parent_depth -= 1
                
                container = stack.get(parent_depth, final_data)
                
                if tag.name == 'h3':
                    folder_name = tag.text.strip() or "未命名文件夹"
                    new_folder = {"type": "folder", "children": {}}
                    
                    # 处理同级重名
                    final_name = folder_name
                    counter = 1
                    while final_name in container:
                        final_name = f"{folder_name} ({counter})"
                        counter += 1
                        
                    container[final_name] = new_folder
                    node_count += 1
                    
                    # 将新文件夹注册为当前深度的父容器
                    stack[depth] = new_folder["children"]
                    
                    # 清理更深层级的栈记录（回到上层时，之前的深层节点不再是父节点）
                    keys_to_remove = [k for k in stack.keys() if k > depth]
                    for k in keys_to_remove:
                        del stack[k]
                        
                elif tag.name == 'a':
                    url = tag.get('href', '')
                    if not url or self._is_unsafe_bookmark_url(url):
                        continue
                        
                    name = tag.text.strip() or url
                    icon = tag.get('icon', '')
                    
                    url_item = {
                        "type": "url",
                        "url": url,
                        "name": name,
                        "icon": icon
                    }
                    
                    # 处理同级重名
                    final_name = name
                    counter = 1
                    while final_name in container:
                        final_name = f"{name} ({counter})"
                        counter += 1
                        
                    container[final_name] = url_item
                    node_count += 1
                    
            logger.debug(f"最终导入数据结构: 顶层条目数={len(final_data)}, 节点数={node_count}")  # 2026-12-18 13:35 修改：日志脱敏，仅输出计数
            
            # === 修正：所有导入内容放入"已导入"文件夹 ===
            base_name = "已导入(HTML)"
            folder_name = base_name
            counter = 2
            while folder_name in self.data_manager.data:
                folder_name = f"{base_name}({counter})"
                counter += 1
            # 2026-12-18 13:35 修改：先计算数量再写入并emit，避免data_changed刷新时进度/计数未就绪
            count = self._count_items(final_data)
            self.data_manager.data[folder_name] = {
                "type": "folder",
                "children": final_data
            }
            self.data_manager.data_changed.emit()
            self.import_progress.emit(100, f"导入完成，共导入 {count} 个项目")
            return count
        except Exception as e:
            logger.error(f"导入书签失败: {e}")
            logger.error(traceback.format_exc())
            self.import_progress.emit(100, f"导入失败: {str(e)}")
            return 0
    
    # 2026-12-18 13:35 修改：删除未被引用的死代码_process_raw_links
    
    def _import_html_chunked(self, file_path):
        """
        分块处理大型HTML文件
        
        Args:
            file_path: HTML文件路径
            
        Returns:
            导入的书签数量
        """
        try:
            # 检查文件大小
            file_size = os.path.getsize(file_path)
            file_size_mb = file_size / (1024*1024)
            logger.info(f"分块导入文件大小: {file_size_mb:.2f} MB")
            
            # 文件大小限制检查
            MAX_FILE_SIZE_MB = 5  # 5MB
            if file_size_mb > MAX_FILE_SIZE_MB:
                logger.error(f"文件太大: {file_size_mb:.2f} MB，超过 {MAX_FILE_SIZE_MB} MB 限制")
                self.import_progress.emit(100, f"导入失败: 文件太大 ({file_size_mb:.2f} MB)，超过 {MAX_FILE_SIZE_MB} MB 限制")
                return 0
                
            # 尝试多种编码方式读取文件头
            encodings = ['utf-8', 'gbk', 'gb2312', 'latin-1']
            header = None
            
            for encoding in encodings:
                try:
                    with open(file_path, 'r', encoding=encoding, errors='replace') as f:
                        # 读取前20KB来分析文件格式
                        header = f.read(20480)
                    logger.info(f"成功使用 {encoding} 编码读取文件头")
                    break
                except Exception as e:
                    logger.warning(f"使用 {encoding} 编码读取文件头失败: {e}")
            
            if header is None:
                logger.error("无法读取文件头")
                self.import_progress.emit(100, "导入失败：无法读取文件内容")
                return 0
                
            # 检查是否包含书签相关标记
            has_dl_tag = '<DL>' in header.upper() or '<DL ' in header.upper()
            has_dt_tag = '<DT>' in header.upper() or '<DT ' in header.upper()
            has_h3_tag = '<H3>' in header.upper()
            has_bookmark_doctype = 'NETSCAPE-Bookmark-file' in header
            has_a_tags = '<A HREF' in header.upper() or '<A\nHREF' in header.upper() or 'HREF=' in header.upper()
            is_chrome_bookmarks = has_bookmark_doctype or 'chrome://bookmarks' in header
            
            logger.info(f"文件分析: DL标签:{has_dl_tag}, DT标签:{has_dt_tag}, H3标签:{has_h3_tag}, " +
                        f"书签文件声明:{has_bookmark_doctype}, A标签:{has_a_tags}, Chrome书签:{is_chrome_bookmarks}")
            
            # 如果没有任何书签相关标记，可能不是有效的书签文件
            if not (has_dl_tag or has_dt_tag or has_a_tags):
                logger.error("文件格式不符合书签格式要求")
                self.import_progress.emit(100, "导入失败：文件不是书签格式")
                return 0
            
            self.import_progress.emit(10, "正在分段解析书签文件...")
            
            # 2026-12-18 13:35 修改：分块解析改为安全全文提取（原H3/A/</DL>重排序状态机在无闭合DL时会不断嵌套子目录，造成循环导入不断添加下一级目录）
            current_encoding = 'utf-8'
            for encoding in encodings:
                try:
                    with open(file_path, 'r', encoding=encoding, errors='replace') as f:
                        test_line = f.readline()
                    current_encoding = encoding
                    logger.info(f"使用 {encoding} 编码进行分段解析")
                    break
                except Exception:
                    continue
            
            with open(file_path, 'r', encoding=current_encoding, errors='replace') as f:
                html_content = f.read()
            
            # 结构复核：拦截主动内容，避免注入式HTML进入解析器
            if not self._is_valid_html_structure(html_content):
                logger.error("分段解析前HTML结构校验未通过")
                self.import_progress.emit(100, "导入失败：文件不是有效的书签HTML或包含主动内容")
                return 0
            
            links = self._extract_links_with_regex(html_content)
            logger.info(f"分段解析提取到 {len(links)} 个链接")
            
            root_folder = {"type": "folder", "children": {}}
            imported_data = {"导入的书签": root_folder}
            bookmark_count = 0
            container = root_folder["children"]
            for url, name in links:
                if bookmark_count >= self.MAX_IMPORT_NODES:
                    logger.warning(f"导入节点数超过上限 {self.MAX_IMPORT_NODES}，已截断剩余内容")
                    break
                if self._is_unsafe_bookmark_url(url):
                    continue
                if not name:
                    name = url
                url_item = {
                    "type": "url",
                    "url": url,
                    "name": name,
                    "icon": ""
                }
                final_name = name
                counter = 1
                while final_name in container:
                    final_name = f"{name} ({counter})"
                    counter += 1
                container[final_name] = url_item
                bookmark_count += 1
            
            self.import_progress.emit(80, "正在处理导入数据...")
            
            # 检查导入结果
            if bookmark_count == 0:
                logger.error("未找到有效书签")
                self.import_progress.emit(100, "导入失败：未找到有效书签")
                return 0
            
            base_name = "已导入(HTML)"  # 2026-04-01 00:00 导入一致性：分块/通用解析结果统一放入“已导入(HTML)”根目录
            folder_name = base_name
            counter = 2
            while folder_name in self.data_manager.data:
                folder_name = f"{base_name}({counter})"
                counter += 1
            self.data_manager.data[folder_name] = {
                "type": "folder",
                "children": imported_data
            }
            self.data_manager.data_changed.emit()
            
            self.import_progress.emit(100, f"导入完成，共导入 {bookmark_count} 个书签")
            logger.info(f"从 {file_path} 导入了 {bookmark_count} 个书签")
            return bookmark_count
            
        except Exception as e:
            logger.error(f"分块导入书签失败: {e}")
            logger.error(traceback.format_exc())
            self.import_progress.emit(100, f"导入失败: {str(e)}")
            return 0
    
    # 2026-12-18 13:35 修改：删除已废弃且存在嵌套缺陷的_process_buffer方法（分块解析已改全文正则提取）
    
    def export_html(self, file_path):
        """
        导出书签到HTML文件
        
        Args:
            file_path: 保存的HTML文件路径
            
        Returns:
            导出的书签数量
        """
        try:
            self.export_progress.emit(0, "正在准备导出...")
            
            # 生成HTML内容
            html_content = self._generate_bookmark_html(self.data_manager.data)
            
            self.export_progress.emit(50, "正在写入文件...")
            
            # 2026-12-18 13:35 修改：导出改为原子写，先写临时文件再替换，避免中断产生损坏文件
            self._atomic_write_file(file_path, lambda f: f.write(html_content))
            
            count = self._count_items(self.data_manager.data)
            
            self.export_progress.emit(100, f"导出完成，共导出 {count} 个项目")
            logger.info(f"已导出 {count} 个书签到 {file_path}")
            return count
            
        except Exception as e:
            logger.error(f"导出书签失败: {e}")
            self.export_progress.emit(100, f"导出失败: {str(e)}")
            return 0
    
    def export_specific_folder_html(self, file_path, folder_path):
        """
        导出特定文件夹的书签到HTML文件
        
        Args:
            file_path: 保存的HTML文件路径
            folder_path: 要导出的文件夹路径
            
        Returns:
            导出的书签数量
        """
        try:
            self.export_progress.emit(0, "正在准备导出特定文件夹...")
            
            # 获取指定路径的文件夹数据
            folder_data = self.data_manager.get_folder_data(folder_path)
            if not folder_data:
                logger.error(f"找不到路径 {folder_path} 的文件夹")
                self.export_progress.emit(100, f"导出失败: 找不到指定文件夹")
                return 0
            
            # 将文件夹数据转换为包含该文件夹作为根的数据结构
            export_data = {folder_path[-1]: folder_data}
            
            # 生成HTML内容
            html_content = self._generate_bookmark_html(export_data)
            
            self.export_progress.emit(50, "正在写入文件...")
            
            # 2026-12-18 13:35 修改：导出改为原子写，先写临时文件再替换，避免中断产生损坏文件
            self._atomic_write_file(file_path, lambda f: f.write(html_content))
            
            count = self._count_items(export_data)
            
            self.export_progress.emit(100, f"导出完成，共导出 {count} 个项目")
            logger.info(f"已导出 {count} 个书签到 {file_path}")
            return count
            
        except Exception as e:
            logger.error(f"导出特定文件夹书签失败: {e}")
            self.export_progress.emit(100, f"导出失败: {str(e)}")
            return 0
    
    def export_json(self, file_path):
        """
        导出书签到JSON文件
        
        Args:
            file_path: 保存的JSON文件路径
            
        Returns:
            导出的书签数量或0表示失败
        """
        try:
            self.export_progress.emit(0, "正在准备导出...")
            
            # 复制数据以避免修改原数据
            import copy
            export_data = copy.deepcopy(self.data_manager.data)
            
            self.export_progress.emit(50, "正在写入JSON文件...")
            
            # 2026-12-18 13:35 修改：JSON导出改为原子写，先写临时文件再替换，避免中断产生损坏文件
            self._atomic_write_file(file_path, lambda f: json.dump(export_data, f, ensure_ascii=False, indent=2))
            
            count = self._count_items(export_data)
            
            self.export_progress.emit(100, f"导出完成，共导出 {count} 个项目")
            logger.info(f"已导出 {count} 个书签到JSON文件: {file_path}")
            return count
            
        except Exception as e:
            logger.error(f"导出JSON书签失败: {e}")
            self.export_progress.emit(100, f"导出失败: {str(e)}")
            return 0
            
    def export_specific_folder_json(self, file_path, folder_path):
        """
        导出特定文件夹的书签到JSON文件
        
        Args:
            file_path: 保存的JSON文件路径
            folder_path: 要导出的文件夹路径
            
        Returns:
            导出的书签数量或0表示失败
        """
        try:
            self.export_progress.emit(0, "正在准备导出特定文件夹...")
            
            # 获取指定路径的文件夹数据
            folder_data = self.data_manager.get_folder_data(folder_path)
            if not folder_data:
                logger.error(f"找不到路径 {folder_path} 的文件夹")
                self.export_progress.emit(100, f"导出失败: 找不到指定文件夹")
                return 0
            
            # 复制数据以避免修改原数据
            import copy
            folder_name = folder_path[-1]
            export_data = {folder_name: copy.deepcopy(folder_data)}
            
            self.export_progress.emit(50, "正在写入JSON文件...")
            
            # 2026-12-18 13:35 修改：JSON导出改为原子写，先写临时文件再替换，避免中断产生损坏文件
            self._atomic_write_file(file_path, lambda f: json.dump(export_data, f, ensure_ascii=False, indent=2))
            
            count = self._count_items(export_data)
            
            self.export_progress.emit(100, f"导出完成，共导出 {count} 个项目")
            logger.info(f"已导出 {count} 个书签到JSON文件: {file_path}")
            return count
            
        except Exception as e:
            logger.error(f"导出特定文件夹JSON书签失败: {e}")
            self.export_progress.emit(100, f"导出失败: {str(e)}")
            return 0
    
    # 2026-12-18 13:35 修改：删除未被引用的死代码_process_bookmark_folder
    
    def _generate_bookmark_html(self, data):
        """生成书签HTML内容"""
        html = """<!DOCTYPE NETSCAPE-Bookmark-file-1>
<!-- This is an automatically generated file.
     It will be read and overwritten.
     DO NOT EDIT! -->
<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">
<TITLE>Bookmarks</TITLE>
<H1>Bookmarks</H1>
<DL><p>
"""
        
        # 添加所有书签
        html += self._generate_folder_html(data, 1)
        
        html += "</DL><p>\n"
        return html
    
    def _generate_folder_html(self, items, indent_level):
        """生成文件夹HTML内容"""
        # 2026-12-18 13:35 修改：增加嵌套深度保护与非法节点防护，防止异常数据导致递归过深
        if not isinstance(items, dict) or indent_level > self.MAX_IMPORT_DEPTH + 2:
            logger.warning(f"导出HTML跳过异常/过深节点: 层级={indent_level}")
            return ""
        html = ""
        indent = "    " * indent_level
        
        for name, item in items.items():
            if not isinstance(item, dict):
                continue
            if item.get("type") == "folder":
                children = item.get("children", {})
                if not isinstance(children, dict):
                    children = {}
                # 生成文件夹HTML
                html += f"{indent}<DT><H3>{self._escape_html(name)}</H3>\n"
                html += f"{indent}<DL><p>\n"
                html += self._generate_folder_html(children, indent_level + 1)
                html += f"{indent}</DL><p>\n"
            elif item.get("type") == "url":
                # 生成URL HTML
                icon_attr = f" ICON=\"{self._escape_html(item.get('icon', ''))}\"" if item.get('icon') else ""
                html += f"{indent}<DT><A HREF=\"{self._escape_html(item.get('url', ''))}\"{icon_attr}>{self._escape_html(item.get('name', ''))}</A>\n"
        
        return html
    
    def _escape_html(self, text):
        """转义HTML特殊字符"""
        if not text:
            return ""
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\"", "&quot;").replace("'", "&#039;")
    
    def _count_items(self, data):
        """计算项目数量"""
        # 2026-12-18 13:35 修改：递归计数增加环引用/深度/非法节点防护，避免异常数据无限递归或崩溃
        def _count(d, seen, depth):
            if not isinstance(d, dict) or depth > self.MAX_IMPORT_DEPTH + 2:
                return 0
            if id(d) in seen:
                return 0
            seen.add(id(d))
            total = 0
            for item in d.values():
                if not isinstance(item, dict):
                    continue
                item_type = item.get("type")
                if item_type == "folder":
                    # 2026-12-18 14:25 修改：folder节点自身也纳入已访问集合，彻底阻断节点自引用循环
                    if id(item) in seen:
                        continue
                    seen.add(id(item))
                    total += 1
                    total += _count(item.get("children", {}), seen, depth + 1)
                elif item_type == "url":
                    # 2026-12-18 14:25 修改：仅统计带有效url字符串的节点，忽略畸形url节点
                    if isinstance(item.get("url"), str) and item.get("url").strip():
                        total += 1
            return total
        return _count(data, set(), 0)
    
    def _is_valid_html_structure(self, html_content):
        """
        验证HTML结构是否合法且安全
        
        Args:
            html_content: HTML内容
            
        Returns:
            布尔值，表示结构是否有效
        """
        # 1. 检查是否为空
        if not html_content:
            return False
            
        lower = html_content.lower()
        
        # 2. 检查是否包含常见的HTML结构
        has_html_tag = '<html' in lower
        has_body_tag = '<body' in lower
        
        # 3. 检查常见的书签标记
        has_dl_tag = '<dl' in lower
        has_a_tag = re.search(r'<a\b', lower) is not None
        has_dt_tag = '<dt' in lower
        has_h3_tag = '<h3' in lower
        has_href_attr = 'href=' in lower
        has_bookmark_doctype = 'netscape-bookmark-file' in lower
        
        # 4. 检查危险内容
        has_script = '<script' in lower
        has_iframe = '<iframe' in lower
        has_embed = '<embed' in lower
        has_object = '<object' in lower
        
        # 检测恶意内容的pattern
        dangerous_patterns = [
            'javascript:',     # JavaScript协议
            'data:text/html',  # 数据URI嵌入HTML
            'vbscript:',       # VBScript协议
            'document.cookie',  # Cookie操作
            'eval(',           # 执行代码
            'document.write',  # 直接写入页面
        ]
        
        has_dangerous_pattern = any(pattern in lower for pattern in dangerous_patterns)
        
        # 记录分析结果
        logger.info(f"HTML分析: HTML标签:{has_html_tag}, BODY标签:{has_body_tag}, " +
                   f"DL标签:{has_dl_tag}, A标签:{has_a_tag}")
        
        # 2026-12-18 13:35 修改：主动内容标签改为真正拦截，不再仅告警后继续解析
        has_active_content = has_script or has_iframe or has_embed or has_object
        if has_active_content:
            logger.warning(f"HTML包含主动内容元素，已拒绝导入: Script:{has_script}, Iframe:{has_iframe}, " +
                          f"Embed:{has_embed}, Object:{has_object}")
            return False
        
        if has_dangerous_pattern:
            logger.warning("HTML包含可疑模式或恶意代码指示，链接级过滤将跳过危险URL")
            
        is_bookmark_like = has_bookmark_doctype or has_dl_tag or has_dt_tag or has_h3_tag
        is_valid = has_a_tag and has_href_attr and is_bookmark_like
        return is_valid

    def _is_unsafe_bookmark_url(self, url):
        if not url:
            return True
        u = str(url).strip().lower()
        if not u:
            return True
        # 2026-12-18 13:35 修改：补充拦截file:本地文件协议，防止导入链接读取本地资源
        return (u.startswith('javascript:') or u.startswith('data:') or u.startswith('vbscript:')
                or u.startswith('file:') or u.startswith('#'))
    
    def _manual_clean_html(self, soup):
        """
        手动清理HTML，移除潜在危险内容
        
        Args:
            soup: BeautifulSoup对象
            
        Returns:
            清理后的BeautifulSoup对象
        """
        # 移除所有script标签
        for tag in soup.find_all('script'):
            tag.decompose()
            
        # 移除所有iframe标签
        for tag in soup.find_all('iframe'):
            tag.decompose()
            
        # 移除所有object标签
        for tag in soup.find_all('object'):
            tag.decompose()
            
        # 移除所有embed标签
        for tag in soup.find_all('embed'):
            tag.decompose()
            
        # 移除所有style标签
        for tag in soup.find_all('style'):
            tag.decompose()
            
        # 移除所有form标签
        for tag in soup.find_all('form'):
            tag.decompose()
            
        # 2026-12-18 13:35 修改：移除所有on*事件属性（含表单action类危险属性），并统一拦截vbscript:/file:等不安全链接
        for tag in soup.find_all(True):  # 查找所有标签
            attrs_to_delete = []
            for attr in list(tag.attrs.keys()):
                attr_lower = attr.lower()
                if attr_lower.startswith('on'):
                    attrs_to_delete.append(attr)
            for attr in attrs_to_delete:
                del tag[attr]
            if tag.has_attr('formaction'):
                del tag['formaction']
                    
            # 清理使用不安全协议的链接
            if tag.name == 'a' and tag.has_attr('href'):
                if self._is_unsafe_bookmark_url(tag.get('href', '')):
                    tag['href'] = '#'
                    
        return soup
