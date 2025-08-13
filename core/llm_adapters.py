import json
from typing import List, Dict, Any

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import BaseMessage, AIMessage, HumanMessage, ToolMessage, SystemMessage
from langchain_openai import ChatOpenAI

from core.types import BaseLLM


class OpenAIAdapter(BaseLLM):
    """
    An adapter for OpenAI-compatible APIs that can route to different models like Claude.
    It includes special handling to maximize compatibility for tool calls with Claude.
    """

    def __init__(self, model: str, temperature: float = 0, **kwargs):
        self._client = ChatOpenAI(model=model, temperature=temperature, **kwargs)
        self._bound_client = self._client
        self._need_convert = False

    def bind_tools(self, tools: List[Dict[str, Any]]) -> 'OpenAIAdapter':
        """
        绑定工具到OpenAI模型

        Args:
            tools: 工具定义列表，格式为OpenAI函数调用格式

        Returns:
            返回自身实例以支持链式调用
        """
        self._bound_client = self._client.bind_tools(tools)
        return self

    async def ainvoke(self, messages: List[BaseMessage]) -> BaseMessage:
        """
        Asynchronously invokes the LLM, with a fallback to convert message formats
        for better compatibility with Claude models behind an OpenAI-compatible proxy.

        Args:
            messages: 原始消息列表

        Returns:
            模型的响应消息
        """
        try:
            if self._need_convert:
                converted_messages = self._convert_messages_for_proxy(messages)
                response = await self._bound_client.ainvoke(converted_messages)
            else:
                response = await self._bound_client.ainvoke(messages)
            return response
        except Exception as e:
            # 格式不兼容问题
            if "Error code: 400" in str(e) and "bad_response_status_code" in str(e):
                self._need_convert = True
                print(f"⚠️  Standard API call failed (likely compatibility issue). "
                      f"Retrying with converted message format for {self._client.model_name}...\n"
                      f"Original error: {e}")
                try:
                    converted_messages = self._convert_messages_for_proxy(messages)
                    response = await self._bound_client.ainvoke(converted_messages)
                    return response
                except Exception as fallback_error:
                    print(f"❌ Fallback with converted messages also failed: {fallback_error}")
                    raise e
            else:
                raise e

    @staticmethod
    def _convert_messages_for_proxy(messages: List[BaseMessage]) -> List[BaseMessage]:
        """
        Performs a deep conversion of messages to a plain text-like format
        to maximize compatibility with restrictive OpenAI-compatible proxies.

        Args:
            messages: 原始消息列表

        Returns:
            转换后的消息列表
        """
        converted = []
        system_content = ""

        # 1. 提取并移除 SystemMessage
        for msg in messages:
            if isinstance(msg, SystemMessage):
                system_content = msg.content
                break

        original_messages = [m for m in messages if not isinstance(m, SystemMessage)]

        # 2. 将 SystemMessage 合并到第一条 HumanMessage (逻辑不变)
        if original_messages and isinstance(original_messages[0], HumanMessage):
            original_messages[0].content = system_content + "\n\n" + original_messages[0].content
        else:
            # 如果第一条不是HumanMessage，则将其作为第一条消息插入
            original_messages.insert(0, HumanMessage(content=system_content))

        # 3. **核心修正：迭代处理并“文本化”所有消息**
        for msg in original_messages:
            # HumanMessage保持原样
            if isinstance(msg, HumanMessage):
                converted.append(msg)
                continue

            # **将带有tool_calls的AIMessage转换为自然语言描述**
            if isinstance(msg, AIMessage) and hasattr(msg, 'tool_calls') and msg.tool_calls:
                # 创建一个描述“我决定调用这些工具”的文本
                tool_call_descriptions = []
                for tool_call in msg.tool_calls:
                    args_str = json.dumps(tool_call["args"], ensure_ascii=False)
                    tool_call_descriptions.append(
                        f"I need to call the tool '{tool_call['name']}' with the following arguments: {args_str}"
                    )

                # 将这些描述合并，并作为一个新的AIMessage的内容
                # 注意：这个新的AIMessage将不再有.tool_calls属性
                content = "\n".join(tool_call_descriptions)
                converted.append(AIMessage(content=content))
                continue

            # **将ToolMessage也转换为自然语言描述**
            if isinstance(msg, ToolMessage):
                content = (
                    f"The result of calling the tool '{msg.name}' was: \n"
                    f"```\n{msg.content}\n```"
                )
                # 我们用HumanMessage来承载工具的观察结果
                converted.append(HumanMessage(content=content))
                continue

            # 对于不带tool_calls的普通AIMessage，保持原样
            if isinstance(msg, AIMessage):
                converted.append(msg)

        return converted

    async def summarize_messages(self, messages: List[BaseMessage]) -> str:
        """
        将消息列表摘要为简洁的文本
        """
        if not messages:
            return "No messages to summarize."

        # 构建摘要请求
        summary_request = [
            SystemMessage(
                content="Please summarize the following conversation in 1-2 sentences, "
                        "focusing on the main task and current progress."),
            HumanMessage(content=f"Conversation to summarize:\n{self._format_messages_for_summary(messages)}")
        ]

        # 使用未绑定工具的客户端进行摘要
        response = await self._client.ainvoke(summary_request)
        return response.content

    @staticmethod
    def _format_messages_for_summary(messages: List[BaseMessage]) -> str:
        """
        将消息格式化为摘要用的文本
        """
        formatted = []
        for msg in messages:
            if isinstance(msg, HumanMessage):
                formatted.append(f"Human: {msg.content}")
            elif isinstance(msg, AIMessage):
                if hasattr(msg, 'tool_calls') and msg.tool_calls:
                    tool_names = [tc.get('name', 'unknown') for tc in msg.tool_calls]
                    formatted.append(f"AI: Called tools: {', '.join(tool_names)}")
                else:
                    formatted.append(f"AI: {msg.content}")
            elif isinstance(msg, ToolMessage):
                formatted.append(f"Tool {msg.name}: {msg.content[:100]}...")
        return "\n".join(formatted)


class AnthropicAdapter(BaseLLM):
    """
    Anthropic Claude模型的适配器，支持工具调用和消息处理
    """

    def __init__(self, model: str, temperature: float = 0, **kwargs):
        """
        初始化Anthropic适配器

        Args:
            model: Claude模型名称，如 'claude-3-7-sonnet-20250219'
            temperature: 生成温度，范围0-1
            **kwargs: 传递给ChatAnthropic的其他参数
        """
        self._client = ChatAnthropic(
            model=model,
            temperature=temperature,
            max_tokens=kwargs.get('max_tokens', 10240),
            **{k: v for k, v in kwargs.items() if k != 'max_tokens'}
        )
        self._bound_client = self._client

    def bind_tools(self, tools: List[Dict[str, Any]]) -> 'AnthropicAdapter':
        """
        绑定工具到Claude模型

        Args:
            tools: 工具定义列表，格式为OpenAI函数调用格式

        Returns:
            返回自身实例以支持链式调用
        """
        if tools:
            self._bound_client = self._client.bind_tools(tools)
        return self

    async def ainvoke(self, messages: List[BaseMessage]) -> BaseMessage:
        """
        异步调用Claude模型

        Args:
            messages: 消息列表

        Returns:
            Claude的响应消息
        """
        return await self._bound_client.ainvoke(messages)

    async def summarize_messages(self, messages: List[BaseMessage]) -> str:
        """
        将消息列表摘要为简洁的文本
        """
        if not messages:
            return "No messages to summarize."

        # 构建摘要请求
        summary_request = [
            SystemMessage(
                content="Please summarize the following conversation in 1-2 sentences, "
                        "focusing on the main task and current progress."),
            HumanMessage(content=f"Conversation to summarize:\n{self._format_messages_for_summary(messages)}")
        ]

        # 使用未绑定工具的客户端进行摘要
        response = await self._client.ainvoke(summary_request)
        return response.content

    @staticmethod
    def _format_messages_for_summary(messages: List[BaseMessage]) -> str:
        """
        将消息格式化为摘要用的文本
        """
        formatted = []
        for msg in messages:
            if isinstance(msg, HumanMessage):
                formatted.append(f"Human: {msg.content}")
            elif isinstance(msg, AIMessage):
                if hasattr(msg, 'tool_calls') and msg.tool_calls:
                    tool_names = [tc.get('name', 'unknown') for tc in msg.tool_calls]
                    formatted.append(f"AI: Called tools: {', '.join(tool_names)}")
                else:
                    formatted.append(f"AI: {msg.content}")
            elif isinstance(msg, ToolMessage):
                formatted.append(f"Tool {msg.name}: {msg.content[:100]}...")
        return "\n".join(formatted)
