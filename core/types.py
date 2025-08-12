from abc import ABC, abstractmethod
from enum import Enum
from typing import Dict, Any, List

from langchain_core.messages import BaseMessage

# 上下文管理相关常量
MAX_MESSAGES_BEFORE_SUMMARY = 20  # 超过此数量的消息将触发摘要
MAX_CONTEXT_TOKENS = 8000  # Token数阈值，超过时触发摘要


class AgentStateEnum(Enum):
    IDLE = "IDLE"
    RUNNING = "RUNNING"
    FINISHED = "FINISHED"
    FAILED = "FAILED"


class BaseTool(ABC):
    name: str
    description: str
    parameters: Dict[str, Any]

    @abstractmethod
    async def run(self, **kwargs: Any) -> str:
        pass

    def get_schema(self) -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


class BaseLLM(ABC):
    """
    An abstract base class for Large Language Models, providing a unified interface
    for tool binding and invocation, regardless of the underlying provider.
    """

    @abstractmethod
    def bind_tools(self, tools: List[Dict[str, Any]]) -> 'BaseLLM':
        """
        Binds a list of tool schemas to the LLM for function calling.
        This method should return a new, bound LLM instance or self.
        """
        pass

    @abstractmethod
    async def ainvoke(self, messages: List[BaseMessage]) -> BaseMessage:
        """
        Asynchronously invokes the LLM with a list of messages.
        The implementation must ensure the returned message is a standardized
        LangChain message object (e.g., AIMessage with .tool_calls).
        """
        pass

    @abstractmethod
    async def summarize_messages(self, messages: List[BaseMessage]) -> str:
        """
        Summarizes a list of messages into a concise summary.
        Used for context window management.
        """
        pass
