from typing import List, Optional

from langgraph.graph import StateGraph, END

from core.context_builder import ContextBuilder
from core.plan_manager import PlanManager
from core.tool_collection import ToolCollection
from core.types import BaseTool, BaseLLM
from .nodes import PlanningAgentNode, ActionNode
from .router import route_after_thinking, route_after_action
# 导入所有需要的组件
from .state import AgentState


def build_planning_agent_workflow_graph(
        llm: BaseLLM,
        tools: List[BaseTool],
        system_prompt: str,
        plan_manager: PlanManager,
        context_builder: Optional[ContextBuilder] = None,
):
    """
    构建和编译LangGraph工作流图
    
    Args:
        llm: 大语言模型实例
        tools: 工具列表
        system_prompt: 系统提示词
        plan_manager: 计划管理器
        context_builder: 上下文构建器（可选），如果提供将用于专用上下文构建
    
    Returns:
        编译后的工作流图
    """
    # 1. 初始化工具集合
    tool_collection = ToolCollection(tools)

    # 2. 初始化节点类的实例，传入上下文构建器
    agent_node = PlanningAgentNode(
        llm=llm,
        tools=tool_collection,
        system_prompt=system_prompt,
        plan_manager=plan_manager,
        context_builder=context_builder
    )
    action_node = ActionNode(tool_collection)

    # 3. 获取节点方法
    think = agent_node.think
    act = action_node.execute_tools

    # 4. 初始化图
    workflow = StateGraph(AgentState)

    # 5. 添加节点
    # 节点名与绑定的函数/方法相关联
    workflow.add_node("agent", think)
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
    return workflow.compile()
