"""文件管理工具集 - 搜索、整理、查看文件"""

import os
import shutil
import hashlib
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional

from langchain_core.tools import tool

import config


def _is_excluded(path: Path) -> bool:
    """检查路径是否在排除列表中"""
    parts = set(path.parts)
    return bool(parts & config.EXCLUDED_DIRS)


def _format_size(size_bytes: int) -> str:
    """格式化文件大小"""
    for unit in ["B", "KB", "MB", "GB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"


def _format_time(ts: float) -> str:
    """格式化时间戳"""
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")


@tool
def search_files(
    directory: str,
    keyword: Optional[str] = None,
    extension: Optional[str] = None,
    modified_within_days: Optional[int] = None,
    min_size_mb: Optional[float] = None,
    max_size_mb: Optional[float] = None,
    max_results: int = 50,
) -> str:
    """在指定目录中搜索文件。

    Args:
        directory: 要搜索的目录路径，如 "C:/Users" 或 "D:/"
        keyword: 文件名中包含的关键字（不区分大小写）
        extension: 文件扩展名过滤，如 ".py", ".pdf"（带点号）
        modified_within_days: 仅搜索最近N天内修改的文件
        min_size_mb: 最小文件大小（MB）
        max_size_mb: 最大文件大小（MB）
        max_results: 最大返回数量，默认50
    """
    dir_path = Path(directory)
    if not dir_path.exists():
        return f"错误：目录 {directory} 不存在"

    results = []
    cutoff_time = None
    if modified_within_days:
        cutoff_time = (datetime.now() - timedelta(days=modified_within_days)).timestamp()

    try:
        for root, dirs, files in os.walk(dir_path):
            root_path = Path(root)
            # 过滤排除目录
            dirs[:] = [d for d in dirs if d not in config.EXCLUDED_DIRS]

            for fname in files:
                if len(results) >= max_results:
                    break

                # 关键字过滤
                if keyword and keyword.lower() not in fname.lower():
                    continue

                # 扩展名过滤
                if extension and not fname.lower().endswith(extension.lower()):
                    continue

                fpath = root_path / fname
                try:
                    stat = fpath.stat()
                except OSError:
                    continue

                # 时间过滤
                if cutoff_time and stat.st_mtime < cutoff_time:
                    continue

                # 大小过滤
                size_mb = stat.st_size / (1024 * 1024)
                if min_size_mb and size_mb < min_size_mb:
                    continue
                if max_size_mb and size_mb > max_size_mb:
                    continue

                results.append({
                    "path": str(fpath),
                    "size": _format_size(stat.st_size),
                    "modified": _format_time(stat.st_mtime),
                })

            if len(results) >= max_results:
                break
    except PermissionError:
        pass

    if not results:
        return "未找到匹配的文件"

    lines = [f"找到 {len(results)} 个文件：\n"]
    for i, r in enumerate(results, 1):
        lines.append(f"{i}. {r['path']}")
        lines.append(f"   大小: {r['size']} | 修改时间: {r['modified']}")
    return "\n".join(lines)


@tool
def list_directory(directory: str, show_hidden: bool = False) -> str:
    """列出指定目录的内容（文件和文件夹）。

    Args:
        directory: 目录路径
        show_hidden: 是否显示隐藏文件
    """
    dir_path = Path(directory)
    if not dir_path.exists():
        return f"错误：目录 {directory} 不存在"
    if not dir_path.is_dir():
        return f"错误：{directory} 不是一个目录"

    items = {"folders": [], "files": []}
    try:
        for item in sorted(dir_path.iterdir()):
            name = item.name
            if not show_hidden and name.startswith("."):
                continue

            if item.is_dir():
                items["folders"].append(name)
            else:
                try:
                    size = _format_size(item.stat().st_size)
                    items["files"].append(f"{name} ({size})")
                except OSError:
                    items["files"].append(name)
    except PermissionError:
        return f"错误：没有权限访问 {directory}"

    lines = [f"目录: {directory}\n"]
    if items["folders"]:
        lines.append(f"📁 文件夹 ({len(items['folders'])} 个):")
        for f in items["folders"]:
            lines.append(f"  📁 {f}")
    if items["files"]:
        lines.append(f"\n📄 文件 ({len(items['files'])} 个):")
        for f in items["files"]:
            lines.append(f"  📄 {f}")
    if not items["folders"] and not items["files"]:
        lines.append("(空目录)")
    return "\n".join(lines)


@tool
def get_file_info(file_path: str) -> str:
    """获取文件的详细信息。

    Args:
        file_path: 文件的完整路径
    """
    fpath = Path(file_path)
    if not fpath.exists():
        return f"错误：文件 {file_path} 不存在"

    stat = fpath.stat()
    info = {
        "文件名": fpath.name,
        "完整路径": str(fpath.resolve()),
        "文件大小": _format_size(stat.st_size),
        "创建时间": _format_time(stat.st_ctime),
        "修改时间": _format_time(stat.st_mtime),
        "访问时间": _format_time(stat.st_atime),
        "扩展名": fpath.suffix or "(无)",
        "是否为目录": "是" if fpath.is_dir() else "否",
    }

    # 如果是文本文件，尝试读取行数
    if fpath.suffix in {".txt", ".py", ".md", ".js", ".json", ".csv", ".log", ".yaml", ".yml"}:
        try:
            with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                line_count = sum(1 for _ in f)
            info["行数"] = str(line_count)
        except Exception:
            pass

    return "\n".join(f"{k}: {v}" for k, v in info.items())


@tool
def organize_files(
    source_directory: str,
    target_directory: Optional[str] = None,
    mode: str = "by_type",
) -> str:
    """整理目录中的文件，按类型或日期分类到子文件夹。

    Args:
        source_directory: 要整理的源目录路径
        target_directory: 整理后的目标目录，默认在源目录下创建子文件夹
        mode: 整理模式，"by_type"按文件类型 或 "by_date"按修改日期
    """
    src = Path(source_directory)
    if not src.exists() or not src.is_dir():
        return f"错误：目录 {source_directory} 不存在或不是目录"

    dst = Path(target_directory) if target_directory else src
    moved_count = 0
    errors = []

    files = [f for f in src.iterdir() if f.is_file()]
    if not files:
        return "该目录下没有文件需要整理"

    for fpath in files:
        try:
            if mode == "by_type":
                # 按文件类型分类
                ext = fpath.suffix.lower()
                category = "其他"
                for cat, exts in config.FILE_CATEGORIES.items():
                    if ext in exts:
                        category = cat
                        break
                dest_dir = dst / category
            elif mode == "by_date":
                # 按修改日期分类
                mtime = datetime.fromtimestamp(fpath.stat().st_mtime)
                dest_dir = dst / mtime.strftime("%Y-%m")
            else:
                return f"错误：不支持的整理模式 {mode}，请使用 by_type 或 by_date"

            dest_dir.mkdir(parents=True, exist_ok=True)
            dest_file = dest_dir / fpath.name

            # 避免覆盖同名文件
            if dest_file.exists():
                stem = fpath.stem
                suffix = fpath.suffix
                counter = 1
                while dest_file.exists():
                    dest_file = dest_dir / f"{stem}_{counter}{suffix}"
                    counter += 1

            shutil.move(str(fpath), str(dest_file))
            moved_count += 1
        except Exception as e:
            errors.append(f"{fpath.name}: {e}")

    result = f"整理完成！移动了 {moved_count} 个文件到 {dst}"
    if errors:
        result += f"\n\n以下文件移动失败：\n" + "\n".join(errors)
    return result


@tool
def find_duplicate_files(directory: str, max_results: int = 20) -> str:
    """查找指定目录中的重复文件（基于文件内容MD5）。

    Args:
        directory: 要扫描的目录
        max_results: 最多返回的重复组数
    """
    dir_path = Path(directory)
    if not dir_path.exists():
        return f"错误：目录 {directory} 不存在"

    # 先按大小分组
    size_map: dict[int, list[Path]] = {}
    for root, dirs, files in os.walk(dir_path):
        dirs[:] = [d for d in dirs if d not in config.EXCLUDED_DIRS]
        for fname in files:
            fpath = Path(root) / fname
            try:
                size = fpath.stat().st_size
                if size > 0:  # 跳过空文件
                    size_map.setdefault(size, []).append(fpath)
            except OSError:
                continue

    # 对相同大小的文件计算MD5
    hash_map: dict[str, list[Path]] = {}
    for size, paths in size_map.items():
        if len(paths) < 2:
            continue
        for fpath in paths:
            try:
                h = hashlib.md5()
                with open(fpath, "rb") as f:
                    for chunk in iter(lambda: f.read(8192), b""):
                        h.update(chunk)
                digest = h.hexdigest()
                hash_map.setdefault(digest, []).append(fpath)
            except (OSError, PermissionError):
                continue

    # 过滤出重复组
    duplicates = {h: paths for h, paths in hash_map.items() if len(paths) > 1}
    if not duplicates:
        return "未发现重复文件"

    lines = [f"发现 {len(duplicates)} 组重复文件：\n"]
    for i, (h, paths) in enumerate(list(duplicates.items())[:max_results], 1):
        size = _format_size(paths[0].stat().st_size)
        lines.append(f"第 {i} 组（{size}，{len(paths)} 个文件）:")
        for p in paths:
            lines.append(f"  - {p}")
        lines.append("")
    return "\n".join(lines)


@tool
def read_file_content(file_path: str, max_lines: int = 100) -> str:
    """读取文本文件的内容。

    Args:
        file_path: 文件路径
        max_lines: 最多读取的行数，默认100行
    """
    fpath = Path(file_path)
    if not fpath.exists():
        return f"错误：文件 {file_path} 不存在"

    if fpath.suffix.lower() in {".pdf", ".docx"}:
        return "请使用知识库功能来读取 PDF 或 Word 文件"

    try:
        import chardet
        with open(fpath, "rb") as f:
            raw = f.read(10000)
        detected = chardet.detect(raw)
        encoding = detected.get("encoding", "utf-8") or "utf-8"

        with open(fpath, "r", encoding=encoding, errors="replace") as f:
            lines = []
            for i, line in enumerate(f):
                if i >= max_lines:
                    lines.append(f"\n... (仅显示前 {max_lines} 行)")
                    break
                lines.append(line.rstrip())
        return "\n".join(lines)
    except Exception as e:
        return f"读取失败：{e}"


# 导出所有工具
FILE_TOOLS = [
    search_files,
    list_directory,
    get_file_info,
    organize_files,
    find_duplicate_files,
    read_file_content,
]
