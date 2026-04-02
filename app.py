"""Gradio Web UI - Win Assistant 交互界面"""

import sys
from pathlib import Path

_project_root = str(Path(__file__).parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

import gradio as gr
import config
from agent.core import WinAssistant
from agent.model_backend import test_connection

# 全局Assistant实例
assistant: WinAssistant | None = None


def _get_assistant() -> WinAssistant:
    global assistant
    if assistant is None:
        assistant = WinAssistant()
    return assistant


def chat_handler(message: str, history: list) -> str:
    """处理聊天消息"""
    if not message.strip():
        return ""
    bot = _get_assistant()
    return bot.chat(message)


def clear_handler():
    """清空对话"""
    bot = _get_assistant()
    bot.clear_history()
    return []


def switch_model_handler(provider, model_name, base_url, api_key):
    """切换模型"""
    global assistant
    try:
        if assistant is None:
            assistant = WinAssistant(
                provider=provider or None,
                model=model_name or None,
                base_url=base_url or None,
                api_key=api_key or None,
            )
        else:
            result = assistant.switch_model(
                provider=provider or None,
                model=model_name or None,
                base_url=base_url or None,
                api_key=api_key or None,
            )
        return f"✅ 已切换到 {provider} / {model_name or '默认'}"
    except Exception as e:
        return f"❌ 切换失败: {e}"


def test_model_handler(provider, model_name, base_url, api_key):
    """测试模型连接"""
    # 临时设置config
    old_provider = config.LLM_PROVIDER
    old_model = config.OLLAMA_CHAT_MODEL
    old_openai_model = config.OPENAI_CHAT_MODEL
    old_base_url = config.OPENAI_BASE_URL
    old_api_key = config.OPENAI_API_KEY

    try:
        config.LLM_PROVIDER = provider
        if provider == "ollama" and model_name:
            config.OLLAMA_CHAT_MODEL = model_name
        elif provider == "openai":
            if model_name:
                config.OPENAI_CHAT_MODEL = model_name
            if base_url:
                config.OPENAI_BASE_URL = base_url
            if api_key:
                config.OPENAI_API_KEY = api_key

        return test_connection(provider)
    finally:
        config.LLM_PROVIDER = old_provider
        config.OLLAMA_CHAT_MODEL = old_model
        config.OPENAI_CHAT_MODEL = old_openai_model
        config.OPENAI_BASE_URL = old_base_url
        config.OPENAI_API_KEY = old_api_key


def get_tools_handler():
    """获取工具列表"""
    return _get_assistant().get_tool_list()


def build_ui() -> gr.Blocks:
    """构建Gradio界面"""

    custom_css = """
    .main-title { text-align: center; margin-bottom: 5px; }
    .sub-title { text-align: center; color: #666; font-size: 14px; margin-bottom: 15px; }
    """

    with gr.Blocks(
        title=config.APP_TITLE,
    ) as app:
        gr.Markdown(f"# 🖥️ {config.APP_TITLE}", elem_classes="main-title")
        gr.Markdown(
            "文件管理 · 知识库问答 · 系统操控 · AI写作 — 全部本地运行",
            elem_classes="sub-title",
        )

        with gr.Tabs():
            # ===== 对话标签页 =====
            with gr.Tab("💬 AI 对话", id="chat"):
                chatbot = gr.Chatbot(
                    height=500,
                    placeholder="向 Win Assistant 提问任何问题...",
                )
                with gr.Row():
                    msg_input = gr.Textbox(
                        placeholder="输入消息，如：帮我搜索桌面上所有的PDF文件",
                        show_label=False,
                        scale=9,
                        lines=1,
                    )
                    send_btn = gr.Button("发送", variant="primary", scale=1)

                with gr.Row():
                    clear_btn = gr.Button("🗑️ 清空对话")
                    tools_btn = gr.Button("🔧 查看可用工具")

                tools_output = gr.Textbox(label="工具列表", visible=False, lines=15)

                # 聊天事件
                def _chat_respond(message, history):
                    if not message.strip():
                        return "", history
                    bot = _get_assistant()
                    response = bot.chat(message)
                    history.append({"role": "user", "content": message})
                    history.append({"role": "assistant", "content": response})
                    return "", history

                msg_input.submit(_chat_respond, [msg_input, chatbot], [msg_input, chatbot])
                send_btn.click(_chat_respond, [msg_input, chatbot], [msg_input, chatbot])
                clear_btn.click(clear_handler, outputs=[chatbot])

                def _show_tools():
                    return gr.update(visible=True, value=get_tools_handler())
                tools_btn.click(_show_tools, outputs=[tools_output])

            # ===== 模型设置标签页 =====
            with gr.Tab("⚙️ 模型设置", id="settings"):
                gr.Markdown("### 模型后端配置")
                gr.Markdown(
                    "支持两种模式：\n"
                    "- **ollama**: 本地离线模型（免费，隐私安全）\n"
                    "- **openai**: OpenAI兼容API（支持OpenAI/DeepSeek/硅基流动/Moonshot/智谱等各类API）"
                )

                with gr.Row():
                    provider_input = gr.Radio(
                        choices=["ollama", "openai"],
                        value=config.LLM_PROVIDER,
                        label="模型提供者",
                    )
                    model_input = gr.Textbox(
                        value=config.OLLAMA_CHAT_MODEL,
                        label="模型名称",
                        placeholder="如 qwen3:4b 或 gpt-4o-mini",
                    )

                with gr.Row():
                    base_url_input = gr.Textbox(
                        value="",
                        label="API地址（openai模式需要）",
                        placeholder="如 https://api.deepseek.com/v1",
                    )
                    api_key_input = gr.Textbox(
                        value="",
                        label="API密钥（openai模式需要）",
                        type="password",
                        placeholder="sk-...",
                    )

                with gr.Row():
                    test_btn = gr.Button("🧪 测试连接", variant="secondary")
                    switch_btn = gr.Button("✅ 应用切换", variant="primary")

                status_output = gr.Textbox(label="状态", interactive=False)

                test_btn.click(
                    test_model_handler,
                    [provider_input, model_input, base_url_input, api_key_input],
                    [status_output],
                )
                switch_btn.click(
                    switch_model_handler,
                    [provider_input, model_input, base_url_input, api_key_input],
                    [status_output],
                )

                # 常用API预设
                gr.Markdown("### 🔖 常用API地址参考")
                gr.Dataframe(
                    headers=["服务商", "API地址", "模型示例"],
                    value=[
                        ["OpenAI", "https://api.openai.com/v1", "gpt-4o / gpt-4o-mini"],
                        ["DeepSeek", "https://api.deepseek.com/v1", "deepseek-chat / deepseek-reasoner"],
                        ["硅基流动", "https://api.siliconflow.cn/v1", "deepseek-ai/DeepSeek-V3"],
                        ["Moonshot", "https://api.moonshot.cn/v1", "moonshot-v1-8k"],
                        ["智谱AI", "https://open.bigmodel.cn/api/paas/v4", "glm-4-flash"],
                        ["本地Ollama", "http://localhost:11434", "qwen3:4b"],
                    ],
                    interactive=False,
                )

            # ===== 知识库管理标签页 =====
            with gr.Tab("📚 知识库", id="knowledge"):
                gr.Markdown("### 知识库管理")
                gr.Markdown("上传文档到知识库，支持 PDF、Word、TXT、Markdown 等格式。\n上传后可在对话中直接提问相关内容。")

                with gr.Row():
                    kb_file_input = gr.File(
                        label="上传文档", file_count="multiple",
                        file_types=[".pdf", ".docx", ".txt", ".md", ".py", ".json", ".csv"],
                    )
                    kb_folder_input = gr.Textbox(
                        label="或输入文件夹路径批量导入",
                        placeholder="如 D:/我的文档",
                    )

                with gr.Row():
                    kb_upload_btn = gr.Button("📤 导入文档", variant="primary")
                    kb_folder_btn = gr.Button("📂 导入文件夹", variant="secondary")
                    kb_list_btn = gr.Button("📋 查看已索引")
                    kb_clear_btn = gr.Button("🗑️ 清空知识库", variant="stop")

                kb_status = gr.Textbox(label="操作结果", lines=10, interactive=False)

                with gr.Row():
                    kb_search_input = gr.Textbox(label="知识库搜索", placeholder="输入搜索内容...")
                    kb_search_btn = gr.Button("🔍 搜索", variant="primary")

                kb_search_result = gr.Textbox(label="搜索结果", lines=10, interactive=False)

                # 知识库事件
                def _upload_files(files):
                    if not files:
                        return "请先选择文件"
                    from tools.knowledge_tools import add_to_knowledge_base
                    results = []
                    for f in files:
                        r = add_to_knowledge_base.invoke({"file_path": f.name})
                        results.append(r)
                    return "\n".join(results)

                def _import_folder(folder):
                    if not folder.strip():
                        return "请输入文件夹路径"
                    from tools.knowledge_tools import add_folder_to_knowledge_base
                    return add_folder_to_knowledge_base.invoke({"folder_path": folder.strip()})

                def _list_kb():
                    from tools.knowledge_tools import list_knowledge_base
                    return list_knowledge_base.invoke({})

                def _clear_kb():
                    from tools.knowledge_tools import clear_knowledge_base
                    return clear_knowledge_base.invoke({})

                def _search_kb(query):
                    if not query.strip():
                        return "请输入搜索内容"
                    from tools.knowledge_tools import search_knowledge_base
                    return search_knowledge_base.invoke({"query": query.strip()})

                kb_upload_btn.click(_upload_files, [kb_file_input], [kb_status])
                kb_folder_btn.click(_import_folder, [kb_folder_input], [kb_status])
                kb_list_btn.click(_list_kb, outputs=[kb_status])
                kb_clear_btn.click(_clear_kb, outputs=[kb_status])
                kb_search_btn.click(_search_kb, [kb_search_input], [kb_search_result])

            # ===== 帮助标签页 =====
            with gr.Tab("❓ 使用帮助", id="help"):
                gr.Markdown("""
### Win Assistant 使用指南

**💬 AI 对话** — 用自然语言与AI交互，它会自动调用合适的工具：

| 你可以说... | 效果 |
|---|---|
| "搜索桌面上所有PDF文件" | 在桌面目录搜索.pdf文件 |
| "帮我整理下载文件夹" | 按文件类型自动分类到子文件夹 |
| "查找最近3天修改过的Python文件" | 按时间+类型过滤搜索 |
| "找出D盘的重复文件" | 基于MD5查找重复文件 |
| "打开记事本" | 启动记事本应用 |
| "查看系统信息" | 显示CPU/内存/磁盘等信息 |
| "把这个PDF加入知识库" | 将文档索引到向量数据库 |
| "关于XXX的内容是什么" | 从知识库中语义搜索 |

**⚙️ 模型设置** — 切换AI大脑：
- **本地模式(ollama)**: 完全离线，隐私安全，需要Ollama + 模型
- **API模式(openai)**: 连接云端强力模型，支持各种兼容API

**📚 知识库** — 管理你的个人文档知识库：
- 上传PDF/Word/TXT等文件，AI自动切分和索引
- 在对话中可以直接询问文档内容
- 支持语义搜索（理解意思，不只是关键词匹配）
""")

    return app


def main():
    app = build_ui()
    app.launch(
        server_name=config.WEB_HOST,
        server_port=config.WEB_PORT,
        share=False,
        inbrowser=True,
    )



if __name__ == "__main__":
    main()
