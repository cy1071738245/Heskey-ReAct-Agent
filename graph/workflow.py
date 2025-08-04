from typing import List

from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END

from core.plan_manager import PlanManager
from core.tool_collection import ToolCollection
from core.types import BaseTool
from .nodes import PlanningAgentNode, ActionNode
from .router import route_after_thinking, route_after_action
# 导入所有需要的组件
from .state import AgentState


def build_planning_agent_workflow_graph(
        llm: ChatOpenAI,
        tools: List[BaseTool],
        system_prompt: str,
        plan_manager: PlanManager,
):
    """
    Builds and compiles the LangGraph workflow with corrected dependencies.
    """
    # 1. 初始化工具集合
    tool_collection = ToolCollection(tools)

    # 2. 初始化节点类的实例
    agent_node = PlanningAgentNode(llm, tool_collection, system_prompt, plan_manager)
    action_node = ActionNode(tool_collection)

    # 3. None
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
    print("Graph compiled successfully.")
    return workflow.compile()
