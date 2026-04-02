"""核心Agent - 使用LangChain ReAct模式的工具调用Agent"""

import sys
from pathlib import Path

_project_root = str(Path(__file__).parent.parent)
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from agent.model_backend import get_chat_model
from agent.prompts import SYSTEM_PROMPT
from tools.file_tools import FILE_TOOLS
from tools.knowledge_tools import KNOWLEDGE_TOOLS
from tools.system_tools import SYSTEM_TOOLS


ALL_TOOLS = FILE_TOOLS + KNOWLEDGE_TOOLS + SYSTEM_TOOLS


class WinAssistant:
    """Win Assistant 核心智能体"""

    def __init__(
        self,
        provider: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        api_key: str | None = None,
    ):
        self.provider = provider
        self.model = model
        self.base_url = base_url
        self.api_key = api_key
        self.chat_history: list = []
        self._agent = None
        self._build_agent()

    def _build_agent(self):
        """构建Agent执行器"""
        llm = get_chat_model(
            provider=self.provider,
            model=self.model,
            base_url=self.base_url,
            api_key=self.api_key,
            temperature=0.1,
        )

        # 将工具绑定到模型
        self.llm_with_tools = llm.bind_tools(ALL_TOOLS)
        self.tools_map = {t.name: t for t in ALL_TOOLS}

    def switch_model(
        self,
        provider: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        api_key: str | None = None,
    ):
        """动态切换模型后端"""
        self.provider = provider or self.provider
        self.model = model or self.model
        self.base_url = base_url or self.base_url
        self.api_key = api_key or self.api_key
        self._build_agent()
        return f"✅ 已切换到 {self.provider} / {self.model or '默认模型'}"

    def _run_tool_loop(self, messages: list, max_iterations: int = 10) -> str:
        """执行工具调用循环（ReAct模式）"""
        for _ in range(max_iterations):
            response = self.llm_with_tools.invoke(messages)
            messages.append(response)

            # 没有工具调用，返回最终文本
            if not response.tool_calls:
                return response.content or ""

            # 执行每个工具调用
            for tool_call in response.tool_calls:
                tool_name = tool_call["name"]
                tool_args = tool_call["args"]

                tool_fn = self.tools_map.get(tool_name)
                if tool_fn is None:
                    tool_result = f"错误：工具 {tool_name} 不存在"
                else:
                    try:
                        tool_result = tool_fn.invoke(tool_args)
                    except Exception as e:
                        tool_result = f"工具执行错误: {e}"

                from langchain_core.messages import ToolMessage
                messages.append(
                    ToolMessage(content=str(tool_result), tool_call_id=tool_call["id"])
                )

        return "已达到最大工具调用次数限制，请简化你的请求。"

    def chat(self, user_message: str) -> str:
        """处理用户消息并返回回复。

        Args:
            user_message: 用户输入的消息
        Returns:
            AI的回复文本
        """
        messages = [SystemMessage(content=SYSTEM_PROMPT)]

        # 添加历史对话（保留最近20轮，避免上下文过长）
        history_window = self.chat_history[-40:]  # 每轮2条消息
        messages.extend(history_window)

        messages.append(HumanMessage(content=user_message))

        try:
            result = self._run_tool_loop(messages)
        except Exception as e:
            result = f"处理请求时出错: {e}"

        # 记录历史
        self.chat_history.append(HumanMessage(content=user_message))
        self.chat_history.append(AIMessage(content=result))

        return result

    def clear_history(self):
        """清空对话历史"""
        self.chat_history.clear()
        return "✅ 对话历史已清空"

    def get_tool_list(self) -> str:
        """获取所有可用工具的列表"""
        lines = ["可用工具列表：\n"]
        categories = {
            "📁 文件管理": FILE_TOOLS,
            "📚 知识库": KNOWLEDGE_TOOLS,
            "⚙️ 系统操控": SYSTEM_TOOLS,
        }
        for cat, tools in categories.items():
            lines.append(f"{cat}:")
            for t in tools:
                lines.append(f"  - {t.name}: {t.description[:60]}")
            lines.append("")
        return "\n".join(lines)
