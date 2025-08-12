from typing import List, TypedDict, Optional, Annotated

from langchain_core.messages import BaseMessage
from langgraph.graph import add_messages

from core.plan import Plan


class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]  # 长期对话历史
    plan: Optional[Plan]
    th_count: int
    is_finished: bool
    final_output: Optional[str]
    scratchpad: List[str]  # 短期记忆：本次任务的Thought-Action-Observation链
