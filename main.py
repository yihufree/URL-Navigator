#!/usr/bin/env python
# -*- coding: utf-8 -*-

import sys
import os
import logging
import traceback
from PyQt5.QtWidgets import QApplication, QMessageBox, QDialog, QWidget, QCheckBox, QHBoxLayout, QLineEdit, QPushButton
from PyQt5.QtGui import QIcon, QFont
from app import UrlNavigatorApp
from ui.icons import resource_path, icon_provider
import re
from bs4 import Tag
from config import Config
from PyQt5.QtCore import Qt, QSettings, QThreadPool, QRunnable, pyqtSignal, QObject, QTimer, QTime
import json
from logging.handlers import RotatingFileHandler
from threading import Lock
from utils.password_manager import PasswordManager
from ui.password_dialogs import PasswordInputDialog

# 配置日志
def setup_logging():
    # 优先从环境变量读取日志路径
    log_file = os.environ.get("URLNAV_LOG_FILE")
    if not log_file:
        try:
            from PyQt5.QtCore import QSettings
            settings = QSettings("URL Navigator", "URL Navigator")
            log_file = settings.value("paths/log_file", None) or settings.value("custom/log_file", None)  # 2026-03-31 00:00 P0整改：统一优先读取配置系统日志路径，兼容旧键
        except Exception:
            log_file = None
    if not log_file:
        log_dir = os.path.join(os.path.expanduser("~"), ".url_navigator", "logs")
        os.makedirs(log_dir, exist_ok=True)
        log_file = os.path.join(log_dir, "url_navigator.log")
    else:
        log_dir = os.path.dirname(log_file) or os.path.join(os.path.expanduser("~"), ".url_navigator", "logs")
        os.makedirs(log_dir, exist_ok=True)  # 2026-03-31 00:00 P0整改：补强日志目录兜底，避免路径为空时初始化失败
    
    # 创建循环文件处理器，限制单个日志文件大小为5MB，最多保留3个备份
    file_handler = RotatingFileHandler(
        log_file, 
        maxBytes=5*1024*1024,  # 5MB
        backupCount=3
    )
    
    # 设置处理器
    # 2026-12-18 16:12 修改：仅当stderr有效时才添加StreamHandler，避免无控制台/冻结模式下日志写入报OSError: Bad file descriptor
    handlers = [file_handler]
    if sys.stderr is not None:
        try:
            os.fstat(sys.stderr.fileno())
        except (OSError, ValueError, AttributeError):
            pass
        else:
            handlers.append(logging.StreamHandler())
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=handlers
    )

logger = logging.getLogger(__name__)

def verify_password():
    """验证密码"""
    try:
        password_manager = PasswordManager()
        
        # 如果未启用密码保护，直接返回True
        if not password_manager.is_password_enabled():
            logger.info("密码保护未启用，跳过验证")
            return True
        
        logger.info("密码保护已启用，需要验证密码")
        
        # 创建临时应用程序实例用于显示对话框
        temp_app = None
        if not QApplication.instance():
            temp_app = QApplication(sys.argv)
        
        # 显示密码输入对话框
        from utils.language_manager import language_manager
        dialog = PasswordInputDialog(
            parent=None,
            language_manager=language_manager,
            password_manager=password_manager
        )
        
        # 执行对话框
        result = dialog.exec_()
        
        # 清理临时应用程序
        if temp_app:
            temp_app.quit()
        
        if result == QDialog.Accepted:
            logger.info("密码验证成功")
            return True
        else:
            logger.info("用户取消密码验证")
            return False
            
    except Exception as e:
        logger.error(f"密码验证过程中发生错误: {e}")
        import traceback
        traceback.print_exc()
        # 如果验证过程出错，为了安全起见，拒绝访问
        return False

def main():
    try:
        # 设置日志
        setup_logging()
        
        # 设置高DPI支持 - 移到QApplication创建前
        QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
        QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
        
        # 创建应用
        app = QApplication(sys.argv)
        app.setApplicationName("URL Navigator")
        app.setApplicationDisplayName("URL Navigator")
        app.setWindowIcon(icon_provider.get_icon("app_icon"))
        
        # 从应用设置中加载语言设置
        settings = QSettings("URL Navigator", "URL Navigator")
        language_code = settings.value("language", "zh")  # 默认使用中文
        
        # 加载语言文件
        if language_code:
            from utils.language_manager import language_manager
            language_manager.set_language(language_code)
            logger.info(f"已从设置加载语言: {language_code}")
        
        # 设置样式表
        style_path = resource_path("resources/styles/style.qss")
        with open(style_path, "r", encoding="utf-8") as f:
            app.setStyleSheet(f.read())
        
        # 密码验证
        if not verify_password():
            logger.info("密码验证失败，程序退出")
            sys.exit(0)
        
        # 创建并显示主窗口
        window = UrlNavigatorApp()
        window.show()
        
        # 设置全局异常处理钩子
        def exception_hook(exctype, value, traceback_obj):
            logger.error("未捕获的异常", exc_info=(exctype, value, traceback_obj))
            try:
                # 直接打印错误信息到控制台
                print(f"程序发生严重错误: {value}")
                traceback.print_exc()
            except Exception as e:
                # 如果连打印都失败，则忽略
                pass
        
        # 设置全局异常钩子
        sys._excepthook = sys.excepthook
        sys.excepthook = exception_hook
        
        # 运行应用
        sys.exit(app.exec_())
        
    except Exception as e:
        # 捕获所有未处理的异常
        logger.error(f"程序发生未处理的异常: {e}", exc_info=True)
        try:
            # 尝试显示错误对话框
            from PyQt5.QtWidgets import QMessageBox
            msg = QMessageBox()
            msg.setIcon(QMessageBox.Critical)
            msg.setWindowTitle("程序错误")
            msg.setText(f"程序发生错误: {str(e)}")
            msg.setDetailedText(f"详细错误信息:\n{traceback.format_exc()}")
            msg.exec_()
        except Exception as ex:
            # 如果连错误对话框都无法显示，则直接打印到控制台
            print(f"程序发生严重错误: {ex}")
            logger.critical(f"无法显示错误对话框: {ex}")
            traceback.print_exc()
        
        # 确保程序正常退出
        sys.exit(1)

    # 2026-03-31 00:00 P1整改：移除 main.py 中未接入运行链路的历史残留代码，保持入口文件只负责启动流程

if __name__ == "__main__":
    main()
