#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import sys
import shutil
import subprocess
import platform
import datetime

def build_exe():
    """构建EXE文件"""
    print("开始构建EXE文件...")

    # 2026-12-18 15:15 修改：以脚本所在目录为工作基准目录，避免依赖当前工作目录导致误删/找不到文件
    base_dir = os.path.dirname(os.path.abspath(__file__))

    # 清理旧的构建文件
    # 2026-12-18 15:15 修改：build/dist 使用绝对路径，避免相对工作目录路径误删其他目录
    build_dir = os.path.join(base_dir, "build")
    dist_dir = os.path.join(base_dir, "dist")
    if os.path.exists(build_dir):
        shutil.rmtree(build_dir)
    if os.path.exists(dist_dir):
        shutil.rmtree(dist_dir)

    # 确保资源文件夹存在
    # 2026-12-18 15:15 修改：资源目录改用绝对路径检查
    resources_dir = os.path.join(base_dir, "resources")
    if not os.path.exists(resources_dir):
        print("错误: 资源文件夹不存在!")
        return

    # 获取版本日期
    version_date = datetime.datetime.now().strftime("%Y%m%d")
    output_filename = f"URLNav_{version_date}"

    # 构建命令
    # 2026-12-18 15:15 修改：改用 sys.executable -m PyInstaller，确保使用当前解释器环境而非依赖 PATH 中的 pyinstaller
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        f"--name={output_filename}",
        "--windowed",  # 无控制台窗口
        "--onefile",   # 单个EXE文件
        "--clean",     # 清理临时文件
        f"--icon={os.path.join(base_dir, 'resources', 'icons', 'app_icon.ico')}",  # 应用图标
        f"--add-data={os.path.join(base_dir, 'resources')};resources",  # 添加整个资源目录
        f"--add-data={os.path.join(base_dir, 'languages')};languages",  # 添加语言文件目录
        "--noconfirm",  # 不显示确认对话框
        os.path.join(base_dir, "main.py")  # 主程序入口
    ]

    # 根据操作系统调整路径分隔符
    if platform.system() != "Windows":
        # 对于Unix系统使用冒号分隔符
        for i in range(len(cmd)):
            if "--add-data=" in cmd[i]:
                cmd[i] = cmd[i].replace(";", ":")

    print(f"运行命令: {' '.join(cmd)}")

    # 执行构建
    try:
        # 2026-12-18 15:15 修改：使用 subprocess.run 并检查返回码，构建失败时明确报错退出，不再误报“构建似乎完成”
        result = subprocess.run(cmd, shell=False, cwd=base_dir)  # 明确禁用shell以防止命令注入

        # 检查是否成功创建EXE文件
        exe_path = os.path.join(dist_dir, f"{output_filename}.exe")
        if result.returncode != 0:
            print(f"构建失败！PyInstaller 返回码: {result.returncode}")
            return
        if os.path.exists(exe_path):
            print(f"构建成功！EXE文件大小: {os.path.getsize(exe_path) / (1024*1024):.2f} MB")
            print(f"EXE文件位置: {os.path.abspath(exe_path)}")
        else:
            print("构建似乎完成，但找不到EXE文件")

    except Exception as e:
        print(f"构建过程中出错: {e}")
        return

# 2026-12-18 15:15 修改：删除重复且全仓无调用的 resource_path（主程序使用 ui/icons.py 中的 resource_path）

if __name__ == "__main__":
    build_exe()
