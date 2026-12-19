#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
# 2026-12-18 15:15 修改：移除未使用的 json 导入（原仅用于已删除的无调用配置导入/导出方法）
import logging
import copy  # 2026-12-18 14:05 修改：用于深拷贝默认配置，修复浅拷贝导致默认值被污染
from PyQt5.QtCore import QSettings

logger = logging.getLogger(__name__)

class Config:
    """配置管理类"""
    
    def __init__(self, app_name="URL Navigator"):
        """
        初始化配置管理器
        
        Args:
            app_name: 应用程序名称
        """
        self.app_name = app_name
        
        # 使用QSettings存储应用程序设置
        self.settings = QSettings(app_name, app_name)
        
        # 设置默认配置
        self.defaults = {
            "window": {
                "width": 1000,
                "height": 600,
                "maximized": False
            },
            "view": {
                "tree_width": 200,
                "grid_columns": 4,
                "show_url_in_grid": True
            },
            "favicon": {
                "min_size": 16,
                "prefer_size": 32,
                "cache_days": 30,
                "allow_network": False,  # 2026-12-18 12:59 修改：新增联网获取图标/标题开关，默认关闭以保护隐私
                "icon_source": "site"    # 2026-12-18 12:59 修改：图标来源可配置，site=仅目标网站，google=失败后使用Google服务
            },
            "advanced": {
                "connection_timeout": 10,
                "debug_mode": False
            },
            "paths": {
                "data_file": "",
                "icons_dir": "",
                "log_file": "",
                "history_file": "",
                "backup_dir": "",
                "export_dir": "",
                "import_dir": "",
                "temp_dir": ""
            },
            "language": {
                "current": "zh",
                "auto_detect": True
            }
        }
        
        # 加载配置
        self.load()
    
    def load(self):
        """加载配置"""
        # 从QSettings加载配置
        self.config = {}
        
        # 遍历默认配置，从QSettings加载值或使用默认值
        for section, options in self.defaults.items():
            self.config[section] = {}
            for key, default_value in options.items():
                value = self.settings.value(f"{section}/{key}", default_value)
                
                # 确保布尔值正确转换
                if isinstance(default_value, bool):
                    if isinstance(value, str):
                        value = value.lower() == "true"
                    else:
                        value = bool(value)
                
                # 确保数值正确转换
                elif isinstance(default_value, int):
                    try:
                        value = int(value)
                    except (ValueError, TypeError):
                        value = default_value
                
                # 确保浮点数正确转换
                elif isinstance(default_value, float):
                    try:
                        value = float(value)
                    except (ValueError, TypeError):
                        value = default_value
                
                self.config[section][key] = value
        
        # 2026-12-18 14:05 修改：旧版默认备份目录（盘符根目录）迁移判断
        # 仅当配置值仍为旧默认路径且旧目录不存在或为空时迁移到 ~/.url_navigator/backups；
        # 若旧目录已有备份文件则保留原路径，避免用户已有备份失联
        legacy_backup_dirs = {"c:\\urlnav", "d:\\urlnav"}
        backup_dir = self.config.get("paths", {}).get("backup_dir", "")
        if backup_dir and os.path.normcase(os.path.normpath(backup_dir)) in legacy_backup_dirs:
            legacy_has_files = os.path.isdir(backup_dir) and bool(os.listdir(backup_dir))
            if legacy_has_files:
                logger.info(f"旧版备份目录 {backup_dir} 中已有备份文件，保留原路径")
            else:
                new_backup_dir = self.get_default_paths().get("backup_dir", "")
                if new_backup_dir:
                    self.config["paths"]["backup_dir"] = new_backup_dir
                    self.settings.setValue("paths/backup_dir", new_backup_dir)
                    self.settings.sync()
                    logger.info(f"已将旧版默认备份目录迁移为: {new_backup_dir}")
        
        logger.info("配置已加载")
    
    def save(self):
        """保存配置"""
        # 将配置保存到QSettings
        for section, options in self.config.items():
            for key, value in options.items():
                self.settings.setValue(f"{section}/{key}", value)
        
        self.settings.sync()
        logger.info("配置已保存")
    
    def get(self, section, key, default=None):
        """
        获取配置值
        
        Args:
            section: 配置节
            key: 配置键
            default: 默认值
            
        Returns:
            配置值
        """
        try:
            return self.config[section][key]
        except KeyError:
            return default
    
    def set(self, section, key, value):
        """
        设置配置值
        
        Args:
            section: 配置节
            key: 配置键
            value: 配置值
        """
        if section not in self.config:
            self.config[section] = {}
        
        self.config[section][key] = value
        self.settings.setValue(f"{section}/{key}", value)
    
    # 2026-12-18 15:15 修改：删除全仓无调用的 export_to_json/import_from_json（配置导入实际走 utils/config_manager.py 的 ConfigManager）
    
    def reset_to_defaults(self):
        """重置为默认配置"""
        self.config = copy.deepcopy(self.defaults)  # 2026-12-18 14:05 修改：深拷贝默认配置，避免后续修改污染self.defaults
        self.save()
        logger.info("配置已重置为默认值")
    
    def get_default_paths(self):
        """获取默认路径配置"""
        # 用户主目录下的应用数据目录
        user_data_dir = os.path.join(os.path.expanduser("~"), ".url_navigator")
        
        # 2026-12-18 14:05 修改：默认备份目录改为用户目录下 ~/.url_navigator/backups，避免写入盘符根目录
        backup_dir = os.path.join(user_data_dir, "backups")
        
        return {
            "data_file": os.path.join(user_data_dir, "bookmarks.json"),
            "icons_dir": os.path.join(user_data_dir, "icons"),
            "log_file": os.path.join(user_data_dir, "logs", "url_navigator.log"),
            "history_file": os.path.join(user_data_dir, "blind_box_history.json"),
            "backup_dir": backup_dir,
            "export_dir": os.path.join(os.path.expanduser("~"), "Documents"),
            "import_dir": os.path.join(os.path.expanduser("~"), "Documents"),
            "temp_dir": os.path.join(user_data_dir, "temp")
        }
    
    def get_path(self, path_type):
        """获取指定类型的路径"""
        path = self.get("paths", path_type)
        if not path:  # 如果路径为空，返回默认路径
            default_paths = self.get_default_paths()
            return default_paths.get(path_type, "")
        return path
    
    def set_path(self, path_type, path):
        """设置指定类型的路径"""
        self.set("paths", path_type, path)
        logger.info(f"路径已设置: {path_type} = {path}")
    
    def get_all_paths(self):
        """获取所有路径配置"""
        default_paths = self.get_default_paths()
        current_paths = self.config.get("paths", {})
        
        # 合并默认路径和当前配置
        all_paths = {}
        for key in default_paths:
            all_paths[key] = current_paths.get(key) or default_paths[key]
        
        return all_paths
    
    def set_all_paths(self, paths_dict):
        """批量设置路径"""
        for path_type, path in paths_dict.items():
            if path_type in self.get_default_paths():
                self.set_path(path_type, path)
        self.save()
        logger.info("所有路径配置已更新")
    
    def create_directories(self):
        """创建所有必要的目录"""
        paths = self.get_all_paths()
        
        # 为文件路径创建父目录
        file_paths = ["data_file", "log_file", "history_file"]
        for path_type in file_paths:
            path = paths.get(path_type)
            if path:
                parent_dir = os.path.dirname(path)
                if parent_dir:
                    os.makedirs(parent_dir, exist_ok=True)
                    logger.debug(f"创建目录: {parent_dir}")
        
        # 为目录路径直接创建目录
        dir_paths = ["icons_dir", "backup_dir", "export_dir", "import_dir", "temp_dir"]
        for path_type in dir_paths:
            path = paths.get(path_type)
            if path:
                os.makedirs(path, exist_ok=True)
                logger.debug(f"创建目录: {path}")
        
        logger.info("所有必要目录已创建")
    
    def validate_paths(self):
        """验证路径配置的有效性"""
        paths = self.get_all_paths()
        issues = []
        
        for path_type, path in paths.items():
            if not path:
                continue
                
            # 检查父目录是否可写
            if path_type in ["data_file", "log_file", "history_file"]:
                parent_dir = os.path.dirname(path)
                if parent_dir and not os.access(parent_dir, os.W_OK):
                    if not os.path.exists(parent_dir):
                        try:
                            os.makedirs(parent_dir, exist_ok=True)
                        except Exception as e:
                            issues.append(f"{path_type}: 无法创建目录 {parent_dir} - {e}")
                    else:
                        issues.append(f"{path_type}: 目录 {parent_dir} 不可写")
            else:
                # 目录路径检查
                if not os.access(path, os.W_OK):
                    if not os.path.exists(path):
                        try:
                            os.makedirs(path, exist_ok=True)
                        except Exception as e:
                            issues.append(f"{path_type}: 无法创建目录 {path} - {e}")
                    else:
                        issues.append(f"{path_type}: 目录 {path} 不可写")
        
        if issues:
            logger.warning(f"路径配置验证发现问题: {'; '.join(issues)}")
        else:
            logger.info("路径配置验证通过")
        
        return issues