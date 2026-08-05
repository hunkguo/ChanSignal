"""build.py — 打包缠讯 ChanSignal 为独立 exe"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(ROOT, "dist")
BUILD = os.path.join(ROOT, "build")
SPEC = os.path.join(ROOT, "ChanSignal.spec")
ICON = os.path.join(ROOT, "resources", "icons", "chansignal.ico")
RESOURCES = os.path.join(ROOT, "resources")
OFFLINE_DATA = os.path.join(ROOT, "offline_data")
ICON_REL = os.path.join("resources", "icons", "chansignal.ico")
RESOURCES_REL = "resources"

# 清理旧构建
for d in (DIST, BUILD):
    if os.path.isdir(d):
        shutil.rmtree(d)
for f in (SPEC,):
    if os.path.isfile(f):
        os.remove(f)

# PyInstaller 命令
cmd = [
    sys.executable, "-m", "PyInstaller",
    "--name", "ChanSignal",
    "--windowed",              # 无控制台窗口（GUI 应用）
    "--onedir",                # 单目录模式（比 --onefile 更稳定）
    "--clean",
    "--noconfirm",
    # 显式添加 hidden imports
    "--hidden-import", "qfluentwidgets",
    "--hidden-import", "qfluentwidgets.common",
    "--hidden-import", "qfluentwidgets.common.config",
    "--hidden-import", "qfluentwidgets.common.icon",
    "--hidden-import", "qfluentwidgets.components",
    "--hidden-import", "qfluentwidgets.components.widgets",
    "--hidden-import", "qfluentwidgets.window",
    "--hidden-import", "qfluentwidgets._rc",
    "--hidden-import", "pytdx",
    "--hidden-import", "pytdx.hq",
    "--hidden-import", "pytdx.params",
    "--hidden-import", "pyqtgraph",
    "--hidden-import", "numpy",
    "--hidden-import", "pandas",
    "--hidden-import", "pandas._libs",
    "--hidden-import", "PyQt5",
    "--hidden-import", "PyQt5.sip",
]

if os.path.isfile(ICON):
    cmd.extend(["--icon", ICON_REL])
if os.path.isdir(RESOURCES):
    cmd.extend(["--add-data", f"{RESOURCES_REL}{os.pathsep}resources"])

cmd.append("main.py")

print("Running:", " ".join(cmd))
subprocess.check_call(cmd, cwd=ROOT)

# 把离线数据目录放到 exe 同级，便于整体发送或单独发送离线数据包。
dist_app_dir = os.path.join(DIST, "ChanSignal")
dist_offline_data = os.path.join(dist_app_dir, "offline_data")
if os.path.isdir(OFFLINE_DATA):
    if os.path.isdir(dist_offline_data):
        shutil.rmtree(dist_offline_data)
    shutil.copytree(OFFLINE_DATA, dist_offline_data)

print(f"\nBuild finished. exe: {DIST}\\ChanSignal\\ChanSignal.exe")
print(f"Offline data directory: {dist_offline_data}")
