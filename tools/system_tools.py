"""系统操控工具集 - 应用启动、系统信息、安全命令执行"""

import os
import subprocess
import platform
from typing import Optional

import psutil
from langchain_core.tools import tool

import sys
from pathlib import Path
_project_root = str(Path(__file__).parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

import config


@tool
def open_application(app_name: str) -> str:
    """打开一个应用程序。支持常见应用的中英文名称。

    Args:
        app_name: 应用名称，如"记事本"、"计算器"、"浏览器"、"vscode"等
    """
    name_lower = app_name.lower().strip()

    # 查找预定义的应用映射
    cmd = config.APP_SHORTCUTS.get(name_lower)
    if not cmd:
        # 尝试直接作为命令执行
        cmd = name_lower

    try:
        if cmd.startswith("start "):
            subprocess.Popen(cmd, shell=True)
        else:
            subprocess.Popen(cmd, shell=True)
        return f"✅ 已启动: {app_name}"
    except FileNotFoundError:
        return f"❌ 未找到应用: {app_name}。请确认应用名称或路径是否正确。"
    except Exception as e:
        return f"❌ 启动失败: {e}"


@tool
def get_system_info() -> str:
    """获取当前电脑的系统信息，包括CPU、内存、磁盘等。"""
    info = []

    # 基本系统信息
    info.append(f"操作系统: {platform.system()} {platform.version()}")
    info.append(f"计算机名: {platform.node()}")
    info.append(f"处理器: {platform.processor()}")

    # CPU
    cpu_count = psutil.cpu_count(logical=True)
    cpu_percent = psutil.cpu_percent(interval=1)
    info.append(f"CPU核心数: {cpu_count}")
    info.append(f"CPU使用率: {cpu_percent}%")

    # 内存
    mem = psutil.virtual_memory()
    info.append(f"内存总量: {mem.total / (1024**3):.1f} GB")
    info.append(f"内存使用: {mem.used / (1024**3):.1f} GB ({mem.percent}%)")
    info.append(f"内存可用: {mem.available / (1024**3):.1f} GB")

    # 磁盘
    info.append("\n磁盘分区:")
    for part in psutil.disk_partitions():
        try:
            usage = psutil.disk_usage(part.mountpoint)
            info.append(
                f"  {part.device} ({part.fstype}): "
                f"{usage.used / (1024**3):.1f}/{usage.total / (1024**3):.1f} GB "
                f"({usage.percent}%)"
            )
        except PermissionError:
            continue

    # 网络
    net = psutil.net_io_counters()
    info.append(f"\n网络流量: 上传 {net.bytes_sent / (1024**3):.2f} GB / 下载 {net.bytes_recv / (1024**3):.2f} GB")

    # 开机时间
    import datetime
    boot_time = datetime.datetime.fromtimestamp(psutil.boot_time())
    info.append(f"开机时间: {boot_time.strftime('%Y-%m-%d %H:%M:%S')}")

    return "\n".join(info)


@tool
def list_running_processes(top_n: int = 20, sort_by: str = "memory") -> str:
    """列出当前运行的进程，按内存或CPU使用排序。

    Args:
        top_n: 显示前N个进程，默认20
        sort_by: 排序方式，"memory"按内存 或 "cpu"按CPU使用率
    """
    processes = []
    for proc in psutil.process_iter(["pid", "name", "memory_percent", "cpu_percent"]):
        try:
            pinfo = proc.info
            processes.append(pinfo)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    if sort_by == "cpu":
        processes.sort(key=lambda x: x.get("cpu_percent", 0) or 0, reverse=True)
    else:
        processes.sort(key=lambda x: x.get("memory_percent", 0) or 0, reverse=True)

    lines = [f"{'PID':<8} {'进程名':<30} {'内存%':<8} {'CPU%':<8}"]
    lines.append("-" * 54)
    for p in processes[:top_n]:
        lines.append(
            f"{p['pid']:<8} {(p['name'] or 'N/A'):<30} "
            f"{(p.get('memory_percent') or 0):<8.1f} {(p.get('cpu_percent') or 0):<8.1f}"
        )
    return "\n".join(lines)


@tool
def run_safe_command(command: str) -> str:
    """执行安全的系统命令并返回输出结果。

    仅允许执行安全的查询类命令，危险命令会被拦截。

    Args:
        command: 要执行的命令，如 "ipconfig", "whoami", "dir C:/" 等
    """
    # 安全检查
    cmd_lower = command.lower().strip()
    for blocked in config.BLOCKED_COMMANDS:
        if blocked in cmd_lower:
            return f"❌ 安全限制：不允许执行包含 '{blocked}' 的命令。"

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30,
            encoding="gbk",
            errors="replace",
        )
        output = result.stdout
        if result.returncode != 0 and result.stderr:
            output += f"\n错误输出:\n{result.stderr}"
        return output[:3000] if output else "(命令执行成功，无输出)"
    except subprocess.TimeoutExpired:
        return "❌ 命令执行超时（30秒限制）"
    except Exception as e:
        return f"❌ 命令执行失败: {e}"


@tool
def open_path_in_explorer(path: str) -> str:
    """在Windows文件管理器中打开指定路径。

    Args:
        path: 要打开的文件或文件夹路径
    """
    target = Path(path)
    if not target.exists():
        return f"错误：路径 {path} 不存在"

    try:
        if target.is_file():
            # 打开文件所在目录并选中文件
            subprocess.Popen(f'explorer /select,"{target}"')
        else:
            subprocess.Popen(f'explorer "{target}"')
        return f"✅ 已在文件管理器中打开: {path}"
    except Exception as e:
        return f"❌ 打开失败: {e}"


@tool
def get_screen_info() -> str:
    """获取屏幕分辨率和显示器信息。"""
    try:
        import ctypes
        user32 = ctypes.windll.user32
        w = user32.GetSystemMetrics(0)
        h = user32.GetSystemMetrics(1)
        dpi = ctypes.windll.shcore.GetScaleFactorForDevice(0)
        return f"屏幕分辨率: {w}x{h}\n缩放比例: {dpi}%"
    except Exception as e:
        return f"获取屏幕信息失败: {e}"


@tool
def get_wifi_info() -> str:
    """获取当前WiFi连接信息。"""
    try:
        result = subprocess.run(
            "netsh wlan show interfaces",
            shell=True, capture_output=True, text=True, timeout=10,
            encoding="gbk", errors="replace",
        )
        return result.stdout if result.stdout else "未检测到WiFi接口"
    except Exception as e:
        return f"获取WiFi信息失败: {e}"


@tool
def get_battery_info() -> str:
    """获取电池状态信息（笔记本电脑）。"""
    battery = psutil.sensors_battery()
    if battery is None:
        return "未检测到电池（可能是台式电脑）"

    status = "充电中" if battery.power_plugged else "放电中"
    time_left = ""
    if battery.secsleft > 0 and not battery.power_plugged:
        hours = battery.secsleft // 3600
        minutes = (battery.secsleft % 3600) // 60
        time_left = f"\n剩余时间: {hours}小时{minutes}分钟"

    return f"电池电量: {battery.percent}%\n状态: {status}{time_left}"


# 导出所有工具
SYSTEM_TOOLS = [
    open_application,
    get_system_info,
    list_running_processes,
    run_safe_command,
    open_path_in_explorer,
    get_screen_info,
    get_wifi_info,
    get_battery_info,
]
