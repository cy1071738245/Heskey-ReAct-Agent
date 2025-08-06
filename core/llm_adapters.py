import json
from typing import List, Dict, Any

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import BaseMessage, AIMessage, HumanMessage, ToolMessage
from langchain_openai import ChatOpenAI

from core.types import BaseLLM


class OpenAIAdapter(BaseLLM):

    def __init__(self, model: str, temperature: float = 0, **kwargs):
        self._client = ChatOpenAI(model=model, temperature=temperature, **kwargs)
        self._bound_client = self._client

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
        异步调用OpenAI模型

        Args:
            messages: 消息列表

        Returns:
            OpenAI的响应消息
        """
        return await self._bound_client.ainvoke(messages)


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
        self._tools_bound = False

    def bind_tools(self, tools: List[Dict[str, Any]]) -> 'AnthropicAdapter':
        """
        绑定工具到Claude模型

        Args:
            tools: 工具定义列表，格式为OpenAI函数调用格式

        Returns:
            返回自身实例以支持链式调用
        """
        if tools:
            # Claude支持标准的OpenAI工具格式
            self._bound_client = self._client.bind_tools(tools)
            self._tools_bound = True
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

    @staticmethod
    def _convert_messages_for_claude(messages: List[BaseMessage]) -> List[BaseMessage]:
        """
        转换消息格式以确保Claude API兼容性
        某些Claude API提供商可能不完全支持工具调用格式
        """
        converted_messages = []

        for message in messages:
            if isinstance(message, AIMessage) and hasattr(message, 'tool_calls') and message.tool_calls:
                # 如果遇到兼容性问题，将tool_calls转换为文本描述
                tool_calls_text = []
                for tool_call in message.tool_calls:
                    tool_calls_text.append(
                        f"调用工具: {tool_call['name']}({json.dumps(tool_call['args'], ensure_ascii=False)})"
                    )

                content = message.content or ""
                if tool_calls_text:
                    content += "\n\n" + "\n".join(tool_calls_text)

                converted_messages.append(AIMessage(content=content))

            elif isinstance(message, ToolMessage):
                # 将ToolMessage转换为HumanMessage
                converted_messages.append(
                    HumanMessage(content=f"工具 {message.name} 执行结果: {message.content}")
                )
            else:
                # 其他消息类型保持不变
                converted_messages.append(message)

        return converted_messages
