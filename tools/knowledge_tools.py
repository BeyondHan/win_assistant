"""知识库工具集 - 文档索引、语义搜索、知识问答"""

import sys
from pathlib import Path

_project_root = str(Path(__file__).parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from typing import Optional
from langchain_core.tools import tool
from langchain_text_splitters import RecursiveCharacterTextSplitter

import config
from agent.model_backend import get_embeddings

# 全局知识库实例（延迟初始化）
_vectorstore = None


def _get_vectorstore():
    """获取或创建 ChromaDB 向量数据库实例"""
    global _vectorstore
    if _vectorstore is not None:
        return _vectorstore

    import chromadb
    from langchain_community.vectorstores import Chroma

    config.CHROMA_DB_DIR.mkdir(parents=True, exist_ok=True)
    embeddings = get_embeddings()

    _vectorstore = Chroma(
        collection_name=config.KNOWLEDGE_COLLECTION,
        embedding_function=embeddings,
        persist_directory=str(config.CHROMA_DB_DIR),
    )
    return _vectorstore


def _load_document(file_path: Path) -> list[str]:
    """加载文档内容，支持多种格式"""
    suffix = file_path.suffix.lower()
    texts = []

    try:
        if suffix == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(str(file_path))
            for page in reader.pages:
                text = page.extract_text()
                if text and text.strip():
                    texts.append(text)

        elif suffix == ".docx":
            import docx
            doc = docx.Document(str(file_path))
            for para in doc.paragraphs:
                if para.text.strip():
                    texts.append(para.text)

        else:
            # 通用文本文件
            import chardet
            with open(file_path, "rb") as f:
                raw = f.read()
            detected = chardet.detect(raw[:10000])
            encoding = detected.get("encoding", "utf-8") or "utf-8"
            text = raw.decode(encoding, errors="replace")
            if text.strip():
                texts.append(text)

    except Exception as e:
        texts.append(f"[文件加载错误: {e}]")

    return texts


@tool
def add_to_knowledge_base(file_path: str) -> str:
    """将文件添加到知识库中进行索引，支持 PDF、Word、TXT、Markdown 等格式。

    Args:
        file_path: 要添加的文件路径
    """
    fpath = Path(file_path)
    if not fpath.exists():
        return f"错误：文件 {file_path} 不存在"
    if fpath.suffix.lower() not in config.SUPPORTED_DOC_EXTENSIONS:
        return f"错误：不支持的文件格式 {fpath.suffix}，支持: {', '.join(sorted(config.SUPPORTED_DOC_EXTENSIONS))}"

    # 加载文档
    raw_texts = _load_document(fpath)
    if not raw_texts:
        return f"错误：未能从 {file_path} 中提取到文本内容"

    full_text = "\n\n".join(raw_texts)

    # 分块
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE,
        chunk_overlap=config.CHUNK_OVERLAP,
        separators=["\n\n", "\n", "。", ".", " "],
    )
    chunks = splitter.split_text(full_text)

    if not chunks:
        return "错误：文档分块后为空"

    # 添加到向量数据库
    vs = _get_vectorstore()
    metadatas = [{"source": str(fpath), "chunk_index": i} for i in range(len(chunks))]
    vs.add_texts(texts=chunks, metadatas=metadatas)

    return f"✅ 已将 {fpath.name} 添加到知识库（共 {len(chunks)} 个文档块）"


@tool
def add_folder_to_knowledge_base(folder_path: str) -> str:
    """将文件夹中所有支持的文档批量添加到知识库。

    Args:
        folder_path: 文件夹路径
    """
    folder = Path(folder_path)
    if not folder.exists() or not folder.is_dir():
        return f"错误：目录 {folder_path} 不存在或不是目录"

    results = []
    count = 0
    for fpath in folder.rglob("*"):
        if fpath.is_file() and fpath.suffix.lower() in config.SUPPORTED_DOC_EXTENSIONS:
            # 排除特殊目录
            if any(part in config.EXCLUDED_DIRS for part in fpath.parts):
                continue
            result = add_to_knowledge_base.invoke({"file_path": str(fpath)})
            results.append(f"  {fpath.name}: {result}")
            count += 1

    if count == 0:
        return "该目录下没有找到支持的文档文件"

    return f"批量索引完成，处理了 {count} 个文件：\n" + "\n".join(results)


@tool
def search_knowledge_base(query: str, top_k: int = 5) -> str:
    """在知识库中搜索与查询相关的内容（语义搜索）。

    Args:
        query: 搜索查询内容
        top_k: 返回的最相关结果数量，默认5
    """
    vs = _get_vectorstore()

    try:
        docs = vs.similarity_search_with_relevance_scores(query, k=top_k)
    except Exception as e:
        return f"搜索失败：{e}。知识库可能为空，请先添加文档。"

    if not docs:
        return "未找到相关内容。知识库可能为空，请先使用 add_to_knowledge_base 添加文档。"

    lines = [f"找到 {len(docs)} 条相关结果：\n"]
    for i, (doc, score) in enumerate(docs, 1):
        source = doc.metadata.get("source", "未知来源")
        lines.append(f"--- 结果 {i} (相关度: {score:.2f}) ---")
        lines.append(f"来源: {source}")
        lines.append(f"内容: {doc.page_content[:500]}")
        lines.append("")

    return "\n".join(lines)


@tool
def list_knowledge_base() -> str:
    """列出知识库中已索引的所有文档来源。"""
    vs = _get_vectorstore()

    try:
        collection = vs._collection
        result = collection.get(include=["metadatas"])
        if not result or not result["metadatas"]:
            return "知识库为空，请使用 add_to_knowledge_base 添加文档。"

        sources = set()
        for meta in result["metadatas"]:
            if meta and "source" in meta:
                sources.add(meta["source"])

        lines = [f"知识库中共有 {len(result['metadatas'])} 个文档块，来自 {len(sources)} 个文件：\n"]
        for s in sorted(sources):
            count = sum(1 for m in result["metadatas"] if m and m.get("source") == s)
            lines.append(f"  📄 {s} ({count} 个块)")

        return "\n".join(lines)
    except Exception as e:
        return f"读取知识库失败：{e}"


@tool
def clear_knowledge_base() -> str:
    """清空知识库中所有已索引的文档。"""
    global _vectorstore
    try:
        import chromadb
        client = chromadb.PersistentClient(path=str(config.CHROMA_DB_DIR))
        try:
            client.delete_collection(config.KNOWLEDGE_COLLECTION)
        except Exception:
            pass
        _vectorstore = None
        return "✅ 知识库已清空"
    except Exception as e:
        return f"清空失败：{e}"


# 导出所有工具
KNOWLEDGE_TOOLS = [
    add_to_knowledge_base,
    add_folder_to_knowledge_base,
    search_knowledge_base,
    list_knowledge_base,
    clear_knowledge_base,
]
