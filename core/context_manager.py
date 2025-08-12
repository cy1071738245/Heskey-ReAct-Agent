"""
上下文管理器 - 实现智能记忆管理
支持对话历史摘要、scratchpad管理等上下文工程优化功能
"""
from typing import Optional, List

from langchain_core.messages import SystemMessage, HumanMessage, BaseMessage

from graph.state import AgentState
from .types import BaseLLM, MAX_MESSAGES_BEFORE_SUMMARY


class ContextManager:
    """
    智能上下文管理器
    
    负责：
    1. 监控messages历史长度，触发摘要机制
    2. 管理scratchpad短期记忆
    3. 优化上下文窗口大小
    """

    def __init__(self, llm: BaseLLM):
        """
        初始化上下文管理器
        
        Args:
            llm: LLM实例，用于生成摘要
        """
        self.llm = llm
        self.conversation_summary: Optional[str] = None

    async def manage_context(self, state: AgentState) -> AgentState:
        """
        管理AgentState的上下文，在需要时进行摘要
        
        Args:
            state: 当前的Agent状态
            
        Returns:
            优化后的Agent状态
        """
        messages = state["messages"]

        # 检查是否需要摘要
        if len(messages) > MAX_MESSAGES_BEFORE_SUMMARY:
            state = await self._summarize_old_messages(state)

        return state

    async def _summarize_old_messages(self, state: AgentState) -> AgentState:
        """
        摘要旧消息，保持上下文窗口可控
        """
        messages = state["messages"]

        # 保留最新的5条消息，摘要其余的
        messages_to_keep = 5
        if len(messages) <= messages_to_keep:
            return state

        # 分离要摘要的消息和要保留的消息
        old_messages = messages[:-messages_to_keep]
        recent_messages = messages[-messages_to_keep:]

        # 生成摘要
        try:
            summary = await self.llm.summarize_messages(old_messages)

            # 更新对话摘要
            if self.conversation_summary:
                # 如果已有摘要，则合并
                combined_summary_request = [
                    SystemMessage(content="Combine these two conversation summaries into one concise summary:"),
                    HumanMessage(content=f"Previous summary: {self.conversation_summary}\nNew summary: {summary}")
                ]
                combined_response = await self.llm.summarize_messages(combined_summary_request)
                self.conversation_summary = combined_response
            else:
                self.conversation_summary = summary

            # 构建新的消息列表：摘要 + 最新消息
            summary_message: BaseMessage = SystemMessage(
                content=f"Previous conversation summary: {self.conversation_summary}"
            )

            # 更新状态中的messages
            state["messages"]: List[BaseMessage] = [summary_message] + recent_messages

            # 记录摘要操作到scratchpad
            if "scratchpad" in state:
                state["scratchpad"].append(f"Summarized {len(old_messages)} old messages into: {summary[:100]}...")

        except Exception as e:
            # 摘要失败时的降级处理：简单删除最旧的消息
            state["messages"] = messages[-MAX_MESSAGES_BEFORE_SUMMARY:]
            if "scratchpad" in state:
                state["scratchpad"].append(f"Context management: Removed old messages due to summary error: {str(e)}")

        return state

    def add_to_scratchpad(self, state: AgentState, entry: str) -> AgentState:
        """
        向scratchpad添加条目
        
        Args:
            state: Agent状态
            entry: 要添加的条目
            
        Returns:
            更新后的状态
        """
        if "scratchpad" not in state:
            state["scratchpad"] = []

        state["scratchpad"].append(entry)

        # 保持scratchpad适中的大小（最多20条）
        if len(state["scratchpad"]) > 20:
            state["scratchpad"] = state["scratchpad"][-20:]

        return state

    def get_context_info(self, state: AgentState) -> str:
        """
        获取当前上下文信息用于调试
        
        Args:
            state: Agent状态
            
        Returns:
            上下文信息字符串
        """
        messages_count = len(state.get("messages", []))
        scratchpad_count = len(state.get("scratchpad", []))

        info = f"Messages: {messages_count}, Scratchpad: {scratchpad_count}"
        if self.conversation_summary:
            info += f", Has Summary: Yes"
        else:
            info += f", Has Summary: No"

        return info
