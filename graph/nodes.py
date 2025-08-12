import json
import logging
from typing import List

from langchain_core.messages import BaseMessage, HumanMessage, ToolMessage

from core.plan_manager import PlanManager
from core.tool_collection import ToolCollection
from core.types import BaseLLM
from prompts.templates import NEXT_STEP_PROMPT_TEMPLATE
from .state import AgentState

logger = logging.getLogger(__name__)


class PlanningAgentNode:
    """
    规划智能体节点
    负责思考和规划下一步行动
    
    采用传统上下文方式：
    - 保持提示前缀稳定，优化缓存命中率
    - 上下文只增不减，避免信息丢失
    - 依靠文件系统作为外部上下文存储
    """

    def __init__(self, llm: BaseLLM, tools: ToolCollection, system_prompt: str, plan_manager: PlanManager):
        """
        初始化规划智能体节点
        
        Args:
            llm: 大语言模型实例
            tools: 工具集合
            system_prompt: 系统提示词
            plan_manager: 计划管理器
        """
        self.llm = llm
        self.tools = tools
        self.system_prompt = system_prompt
        self.plan_manager = plan_manager

    async def think(self, state: AgentState) -> dict:
        print("\n--- AGENT: THINKING ---")

        messages: List[BaseMessage] = state["messages"]
        th_count = state["th_count"]

        context = messages
        # 根据th_count处理Agent空转问题
        if th_count > 1:
            # Agent连续空转，需要强制性prompt
            last_message = messages[-1].content if messages else "No previous message"
            forceful_prompt = f"""
Your previous response was not a valid tool call. You just said: '{last_message}'.

You MUST respond with a tool call to continue. 
Please perform a rigorous self-assessment using the following guide and then select the single most logical next tool to call.
"""
            injection = HumanMessage(content=forceful_prompt)
            context = context + [injection]
        elif th_count > 0:
            # 首次空转，注入思考清单
            current_plan_status = self.plan_manager.get_status_summary_for_prompt()
            next_step_prompt = NEXT_STEP_PROMPT_TEMPLATE.format(
                plan_status=current_plan_status
            )
            injection = HumanMessage(content=next_step_prompt)
            context = context + [injection]

        # 准备绑定了工具的LLM并调用
        llm_with_tools = self.llm.bind_tools(self.tools.get_schemas())
        response = await llm_with_tools.ainvoke(context)

        print(f"--- AGENT: THINKING RESPONSE: {'可能是工具调用！' if not response.content else response.content} ---")

        if hasattr(response, 'tool_calls') and response.tool_calls:
            for tool_call in response.tool_calls:
                print(f" - Tool Call: {tool_call['name']}({json.dumps(tool_call['args'], ensure_ascii=False)})")

        return {
            "messages": [response],
            "plan": self.plan_manager.plan,
            "th_count": th_count + 1,
            "scratchpad": state.get("scratchpad", [])
        }


class ActionNode:
    """
    行动节点
    负责解析和执行工具调用
    """

    def __init__(self, tools: ToolCollection):
        self.tools = tools

    async def execute_tools(self, state: AgentState) -> dict:
        print("--- ACTION: EXECUTING TOOLS ---")

        last_message = state["messages"][-1]
        if not hasattr(last_message, 'tool_calls') or not last_message.tool_calls:
            return {}

        tool_calls = last_message.tool_calls
        print(f"Found {len(tool_calls)} tool calls to execute.")

        is_finished = False
        final_output = None
        results = []
        scratchpad_entries = []
        execution_details = []  # 记录详细执行信息

        for tool_call in tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]

            print(f" - Executing: {tool_name}({json.dumps(tool_args, ensure_ascii=False)})")

            try:
                tool_instance = self.tools.get_tool(tool_name)
                observation = await tool_instance.run(**tool_args)

                # 记录成功的工具调用到scratchpad
                scratchpad_entries.append(f"✓ {tool_name}: {str(observation)[:100]}...")

                # 记录详细执行信息
                execution_details.append(
                    f"✅ {tool_name}({json.dumps(tool_args, ensure_ascii=False, indent=2)})\n   "
                    f"Result: {str(observation)[:300]}")

            except Exception as e:
                observation = f"Error executing tool '{tool_name}': {e}"
                print(f" - Error: {observation}")

                # 记录失败的工具调用到scratchpad
                scratchpad_entries.append(f"✗ {tool_name}: Error - {str(e)[:100]}...")

                # 记录详细错误信息
                execution_details.append(
                    f"❌ {tool_name}({json.dumps(tool_args, ensure_ascii=False, indent=2)})\n   Error: {str(e)}")

            # 创建 ToolMessage 对象而不是字典
            tool_message = ToolMessage(
                content=str(observation),
                tool_call_id=tool_call["id"],
                name=tool_name
            )
            results.append(tool_message)

            if tool_name == "terminate":
                is_finished = True
                final_output = observation

        # 更新scratchpad
        current_scratchpad = state.get("scratchpad", [])
        updated_scratchpad = current_scratchpad + scratchpad_entries

        # 将详细执行信息合并为单个字符串
        detailed_execution_log = "\n\n".join(execution_details) if execution_details else None

        return {
            "messages": results,
            "th_count": 0,
            "is_finished": is_finished,
            "final_output": final_output,
            "scratchpad": updated_scratchpad,
            "execution_details": detailed_execution_log
        }
