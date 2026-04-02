"""模型后端管理 - 统一管理本地Ollama和远程API模型"""

import sys
from pathlib import Path

# 确保项目根目录在sys.path中
_project_root = str(Path(__file__).parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from langchain_core.language_models import BaseChatModel
from langchain_core.embeddings import Embeddings

import config


def get_chat_model(
    provider: str | None = None,
    model: str | None = None,
    temperature: float = 0.1,
    base_url: str | None = None,
    api_key: str | None = None,
    **kwargs,
) -> BaseChatModel:
    """获取聊天模型实例。

    支持两种后端：
    1. ollama: 本地Ollama模型（完全离线，免费）
    2. openai: OpenAI兼容API（支持OpenAI/DeepSeek/硅基流动/Moonshot等任何兼容接口）

    Args:
        provider: 模型提供者，"ollama" 或 "openai"，默认从配置读取
        model: 模型名称，默认从配置读取
        temperature: 生成温度
        base_url: API地址，仅对openai有效
        api_key: API密钥，仅对openai有效
    """
    provider = provider or config.LLM_PROVIDER

    if provider == "ollama":
        from langchain_ollama import ChatOllama
        return ChatOllama(
            model=model or config.OLLAMA_CHAT_MODEL,
            base_url=base_url or config.OLLAMA_BASE_URL,
            temperature=temperature,
            **kwargs,
        )
    elif provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=model or config.OPENAI_CHAT_MODEL,
            base_url=base_url or config.OPENAI_BASE_URL,
            api_key=api_key or config.OPENAI_API_KEY,
            temperature=temperature,
            **kwargs,
        )
    else:
        raise ValueError(f"不支持的模型提供者: {provider}，请使用 'ollama' 或 'openai'")


def get_embeddings(
    provider: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
) -> Embeddings:
    """获取向量嵌入模型实例。

    Args:
        provider: 模型提供者，默认从配置读取
        model: 模型名称
        base_url: API地址
        api_key: API密钥
    """
    provider = provider or config.LLM_PROVIDER

    if provider == "ollama":
        from langchain_ollama import OllamaEmbeddings
        return OllamaEmbeddings(
            model=model or config.OLLAMA_EMBED_MODEL,
            base_url=base_url or config.OLLAMA_BASE_URL,
        )
    elif provider == "openai":
        from langchain_openai import OpenAIEmbeddings
        return OpenAIEmbeddings(
            model=model or "text-embedding-3-small",
            base_url=base_url or config.OPENAI_BASE_URL,
            api_key=api_key or config.OPENAI_API_KEY,
        )
    else:
        raise ValueError(f"不支持的模型提供者: {provider}")


def test_connection(provider: str | None = None) -> str:
    """测试模型连接是否正常。"""
    provider = provider or config.LLM_PROVIDER
    try:
        llm = get_chat_model(provider=provider)
        resp = llm.invoke("你好，请用一句话回复")
        return f"✅ {provider} 模型连接正常：{resp.content[:100]}"
    except Exception as e:
        return f"❌ {provider} 模型连接失败：{e}"
