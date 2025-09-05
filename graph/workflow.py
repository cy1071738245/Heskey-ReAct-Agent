from typing import List

from langgraph.graph import StateGraph, END
from langgraph.types import RetryPolicy, Checkpointer

from core.plan_manager import PlanManager
from core.tool_collection import ToolCollection
from core.types import BaseTool, BaseLLM
from .nodes import PlanningAgentNode, ActionNode
from .router import route_after_thinking, route_after_action
from .state import AgentState


def build_planning_agent_workflow_graph(
        llm: BaseLLM,
        tools: List[BaseTool],
        system_prompt: str,
        plan_manager: PlanManager,
        context_type: str = None,
        memory: Checkpointer = None
):
    """
    构建和编译LangGraph工作流图
    
    Args:
        llm: 大语言模型实例
        tools: 工具列表
        system_prompt: 系统提示词
        plan_manager: 计划管理器
        context_type: 上下文类型
        memory: 记忆实例
    
    Returns:
        编译后的工作流图
    """
    # 1. 初始化工具集合
    tool_collection = ToolCollection(tools)

    # 2. 初始化节点类的实例
    agent_node = PlanningAgentNode(
        llm=llm,
        tools=tool_collection,
        system_prompt=system_prompt,
        plan_manager=plan_manager,
        context_type=context_type
    )
    action_node = ActionNode(tool_collection)

    # 3. 获取节点方法
    think = agent_node.think
    act = action_node.execute_tools

    # 4. 初始化图
    workflow = StateGraph(AgentState)

    # 5. 添加节点
    workflow.add_node("agent", think, retry_policy=RetryPolicy(initial_interval=1, max_attempts=5))
    workflow.add_node("action", act)

    # 6. 设置图的入口点
    workflow.set_entry_point("agent")

    # 7. 添加条件边
    workflow.add_conditional_edges(
        "agent",
        route_after_thinking,
        {
            "action": "action",
            "agent": "agent",
            "end": END,
        }
    )
    workflow.add_conditional_edges(
        "action",
        route_after_action,
        {
            "agent": "agent",
            "end": END,
        }
    )

    # 8. 编译图，生成一个可运行的应用实例
    return workflow.compile(checkpointer=memory)
