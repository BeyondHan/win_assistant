"""Win Assistant - 本地AI智能体系统配置"""

import os
from pathlib import Path

# ============================================================
# 模型配置
# ============================================================
# Ollama 模型配置（本地运行）
OLLAMA_BASE_URL = "http://localhost:11434"
OLLAMA_CHAT_MODEL = "qwen3:4b"          # 用于对话和工具调用
OLLAMA_EMBED_MODEL = "qwen3-embedding:4b"  # 用于文档向量化

# OpenAI API 配置（可选，作为备选方案）
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
OPENAI_CHAT_MODEL = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")

# 使用本地模型还是API: "ollama" 或 "openai"
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama")

# ============================================================
# 知识库配置
# ============================================================
DATA_DIR = Path(__file__).parent / "data"
CHROMA_DB_DIR = DATA_DIR / "chromadb"
KNOWLEDGE_COLLECTION = "knowledge_base"

# 文档分块参数
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

# 支持的文档格式
SUPPORTED_DOC_EXTENSIONS = {
    ".txt", ".md", ".py", ".js", ".ts", ".java", ".c", ".cpp", ".h",
    ".json", ".yaml", ".yml", ".xml", ".csv", ".log",
    ".pdf", ".docx",
    ".html", ".htm",
}

# ============================================================
# 文件管理配置
# ============================================================
# 文件类型分类映射（用于自动整理）
FILE_CATEGORIES = {
    "文档": {".doc", ".docx", ".pdf", ".txt", ".md", ".rtf", ".odt", ".xlsx", ".xls", ".pptx", ".ppt", ".csv"},
    "图片": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".svg", ".webp", ".ico", ".tiff"},
    "视频": {".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm"},
    "音频": {".mp3", ".wav", ".flac", ".aac", ".ogg", ".wma"},
    "压缩包": {".zip", ".rar", ".7z", ".tar", ".gz", ".bz2"},
    "代码": {".py", ".js", ".ts", ".java", ".c", ".cpp", ".h", ".cs", ".go", ".rs", ".rb", ".php", ".html", ".css"},
    "可执行文件": {".exe", ".msi", ".bat", ".cmd", ".ps1", ".sh"},
    "数据": {".json", ".xml", ".yaml", ".yml", ".sql", ".db", ".sqlite"},
}

# 排除的目录（文件搜索时跳过）
EXCLUDED_DIRS = {
    ".git", ".svn", "__pycache__", "node_modules", ".venv", "venv",
    ".idea", ".vscode", "$RECYCLE.BIN", "System Volume Information",
    "AppData", "ProgramData",
}

# ============================================================
# 系统控制配置
# ============================================================
# 常用应用映射
APP_SHORTCUTS = {
    "记事本": "notepad.exe",
    "notepad": "notepad.exe",
    "计算器": "calc.exe",
    "calculator": "calc.exe",
    "画图": "mspaint.exe",
    "paint": "mspaint.exe",
    "文件管理器": "explorer.exe",
    "explorer": "explorer.exe",
    "命令提示符": "cmd.exe",
    "cmd": "cmd.exe",
    "powershell": "powershell.exe",
    "浏览器": "start msedge",
    "browser": "start msedge",
    "edge": "start msedge",
    "chrome": "start chrome",
    "vscode": "code",
    "任务管理器": "taskmgr.exe",
    "taskmgr": "taskmgr.exe",
    "控制面板": "control.exe",
    "设置": "start ms-settings:",
    "settings": "start ms-settings:",
}

# 安全限制：禁止执行的命令关键词
BLOCKED_COMMANDS = {
    "format", "del /s", "rd /s", "rmdir /s",
    "reg delete", "reg add",
    "net user", "net localgroup",
    "shutdown", "restart",
}

# ============================================================
# UI配置
# ============================================================
WEB_HOST = "127.0.0.1"
WEB_PORT = 7860
APP_TITLE = "Win Assistant - 本地AI智能体"
