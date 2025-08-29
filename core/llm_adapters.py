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
            # 如果已知需要转换，直接使用转换后的格式
            if self._need_convert:
                print("🔄 使用已知的消息转换模式...")
                converted_messages = self._convert_messages_for_proxy(messages)
                if not self._verify_clean_messages(converted_messages):
                    raise RuntimeError("消息转换失败，仍然包含tool_calls")
                response = await self._bound_client.ainvoke(converted_messages)
            else:
                # # 先验证消息序列的完整性
                # if not self._validate_message_sequence(messages):
                #     print("⚠️ 检测到消息序列中有未响应的tool_calls，自动启用消息转换")
                #     self._need_convert = True
                #     converted_messages = self._convert_messages_for_proxy(messages)
                #     if not self._verify_clean_messages(converted_messages):
                #         raise RuntimeError("消息转换失败，仍然包含tool_calls")
                #     response = await self._bound_client.ainvoke(converted_messages)
                # else:
                #     response = await self._bound_client.ainvoke(messages)
                response = await self._bound_client.ainvoke(messages)
            return response
        except Exception as e:
            error_str = str(e)
            print(f"❌ LLM调用失败: {error_str}")

            # 检查多种可能的格式兼容性错误
            is_format_error = ("Error code: 400" in error_str and (
                    "bad_response_status_code" in error_str or
                    "tool_calls" in error_str or
                    "tool_call_id" in error_str or
                    "invalid_request_error" in error_str
            ))

            if is_format_error:
                if not self._need_convert:
                    self._need_convert = True
                    print(f"⚠️ 检测到OpenAI API格式错误，启用消息转换模式")
                    print(f"🔧 原始错误详情: {error_str}")

                    try:
                        print("🚀 开始消息转换重试...")
                        converted_messages = self._convert_messages_for_proxy(messages)

                        # 验证转换结果
                        if not self._verify_clean_messages(converted_messages):
                            print("❌ 转换后仍然检测到tool_calls，这是严重问题!")
                            raise RuntimeError("消息转换失败，仍然包含tool_calls")

                        print("✅ 转换后验证通过，消息已完全清洁")
                        response = await self._bound_client.ainvoke(converted_messages)
                        print("✅ 使用转换后的格式成功重试!")
                        return response
                    except Exception as fallback_error:
                        print(f"❌ 即使转换格式后仍然失败: {str(fallback_error)}")
                        raise e
                else:
                    print("❌ 已经在转换模式下，但仍然失败")
                    raise e
            else:
                print(f"❌ 非格式错误，直接抛出: {error_str}")
                raise e

    @staticmethod
    def _convert_messages_for_proxy(messages: List[BaseMessage]) -> List[BaseMessage]:
        """
        转换消息格式，完全移除所有tool_calls相关内容
        确保与OpenAI API的完全兼容性
        
        Args:
            messages: 原始消息列表
            
        Returns:
            完全清理后的消息列表
        """
        print(f"🔄 开始转换消息，原始消息数量: {len(messages)}")

        converted = []
        system_content = ""
        tool_calls_found = 0
        tool_messages_found = 0

        # 1. 提取所有SystemMessage的内容
        for msg in messages:
            if isinstance(msg, SystemMessage):
                if system_content:
                    system_content += "\n\n" + msg.content
                else:
                    system_content = msg.content

        # 2. 过滤掉SystemMessage，处理其余消息
        non_system_messages = [m for m in messages if not isinstance(m, SystemMessage)]

        # 3. 逐个处理消息，完全重建
        for i, msg in enumerate(non_system_messages):
            if isinstance(msg, HumanMessage):
                # HumanMessage直接复制内容，创建新对象
                new_msg = HumanMessage(content=msg.content)
                converted.append(new_msg)
            elif isinstance(msg, AIMessage):
                # 检查是否有tool_calls
                if hasattr(msg, 'tool_calls') and msg.tool_calls:
                    tool_calls_found += len(msg.tool_calls)
                    # 将tool_calls转换为文本描述
                    descriptions = []
                    # 如果有原始content，先包含它
                    if msg.content:
                        descriptions.append(msg.content)
                    # 添加tool_calls的描述
                    for tool_call in msg.tool_calls:
                        tool_name = tool_call.get('name', 'unknown_tool')
                        tool_args = tool_call.get('args', {})
                        args_str = json.dumps(tool_args, ensure_ascii=False, indent=2)
                        descriptions.append(
                            f"[工具调用] {tool_name}: \n参数: {args_str}"
                        )
                    # 创建新的AIMessage，只包含文本内容，不包含tool_calls
                    content = "\n\n".join(descriptions)
                    new_msg = AIMessage(content=content)
                else:
                    # 没有tool_calls的普通AIMessage，直接复制内容
                    new_msg = AIMessage(content=msg.content or "")
                converted.append(new_msg)
            elif isinstance(msg, ToolMessage):
                tool_messages_found += 1
                # 将ToolMessage转换为HumanMessage
                content = f"[工具执行结果] {msg.name}:\n{msg.content}"
                new_msg = HumanMessage(content=content)
                converted.append(new_msg)
            else:
                # 其他类型的消息，尝试保留内容
                if hasattr(msg, 'content'):
                    new_msg = HumanMessage(content=str(msg.content))
                    converted.append(new_msg)

        # 4. 如果有SystemMessage内容，合并到第一个HumanMessage
        if system_content and converted:
            if isinstance(converted[0], HumanMessage):
                converted[0].content = system_content + "\n\n" + converted[0].content
            else:
                converted.insert(0, HumanMessage(content=system_content))
        elif system_content:
            converted.insert(0, HumanMessage(content=system_content))

        print(f"✅ 消息转换完成: ")
        print(f" - 转换后消息数量: {len(converted)}")
        print(f" - 清理的tool_calls: {tool_calls_found}")
        print(f" - 清理的tool_messages: {tool_messages_found}")

        # 5. 验证转换后的消息中没有tool_calls
        for i, msg in enumerate(converted):
            if hasattr(msg, 'tool_calls') and msg.tool_calls:
                print(f"⚠️ 警告: 第{i}个消息仍然包含tool_calls!")
                # 强制清理
                msg.tool_calls = None

        # 6. 最终安全检查：确保没有任何消息包含tool_calls相关属性
        cleaned_final = []
        for i, msg in enumerate(converted):
            # 创建完全干净的消息对象
            if isinstance(msg, HumanMessage):
                clean_msg = HumanMessage(content=msg.content)
            elif isinstance(msg, AIMessage):
                clean_msg = AIMessage(content=msg.content)
            elif isinstance(msg, SystemMessage):
                clean_msg = SystemMessage(content=msg.content)
            else:
                # 其他类型转换为HumanMessage
                clean_msg = HumanMessage(content=str(getattr(msg, 'content', '')))

            cleaned_final.append(clean_msg)

        print(f"🔒 最终安全检查完成，返回 {len(cleaned_final)} 个完全清洁的消息")
        return cleaned_final

    @staticmethod
    def _verify_clean_messages(messages: List[BaseMessage]) -> bool:
        """
        验证消息列表中是否完全没有tool_calls相关内容
        
        Args:
            messages: 要验证的消息列表
            
        Returns:
            True if clean, False if any tool_calls found
        """
        for i, msg in enumerate(messages):
            # 检查是否有tool_calls属性
            if hasattr(msg, 'tool_calls') and msg.tool_calls:
                print(f"❌ 第{i}个消息仍包含tool_calls: {len(msg.tool_calls)}个")
                return False

            # 检查是否是ToolMessage
            if isinstance(msg, ToolMessage):
                print(f"❌ 第{i}个消息仍是ToolMessage: {msg.name}")
                return False

        return True

    @staticmethod
    def _validate_message_sequence(messages: List[BaseMessage]) -> bool:
        """
        验证消息序列是否符合OpenAI API格式要求
        主要检查tool_calls和tool_responses是否匹配
        
        Args:
            messages: 要验证的消息列表
            
        Returns:
            True if valid, False otherwise
        """
        pending_tool_calls = {}

        for msg in messages:
            if isinstance(msg, AIMessage) and hasattr(msg, 'tool_calls') and msg.tool_calls:
                # 记录pending的tool_calls
                for tool_call in msg.tool_calls:
                    tool_call_id = tool_call.get('id')
                    if tool_call_id:
                        pending_tool_calls[tool_call_id] = tool_call

            elif isinstance(msg, ToolMessage):
                # 找到对应的tool_call响应
                if msg.tool_call_id in pending_tool_calls:
                    del pending_tool_calls[msg.tool_call_id]

        # 如果还有未响应的tool_calls，则序列无效
        if pending_tool_calls:
            print(f"⚠️ 发现 {len(pending_tool_calls)} 个未响应的tool_calls: ")
            for tool_call_id, tool_call in pending_tool_calls.items():
                print(f" - {tool_call_id}: {tool_call.get('name', 'unknown')}")
            return False

        return True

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
        异步调用Claude模型进行摘要

        Args:
            messages: 消息列表

        Returns:
            Claude的响应消息
        """
        return await super().summarize_messages(messages)
