import json
import logging
from typing import List, Optional

from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage, ToolMessage

from core.context_builder import ContextBuilder
from core.context_manager import ContextManager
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
    
    这是一个通用节点，支持不同类型的上下文构建策略
    """

    def __init__(
            self,
            llm: BaseLLM,
            tools: ToolCollection,
            system_prompt: str,
            plan_manager: PlanManager,
            context_builder: Optional[ContextBuilder] = None
    ):
        """
        初始化规划智能体节点
        
        Args:
            llm: 大语言模型实例
            tools: 工具集合
            system_prompt: 系统提示词
            plan_manager: 计划管理器
            context_builder: 上下文构建器（可选，如果不提供则使用传统上下文）
        """
        self.llm = llm
        self.tools = tools
        self.system_prompt = system_prompt
        self.plan_manager = plan_manager
        self.context_builder = context_builder
        self.context_manager = ContextManager(llm)

    async def think(self, state: AgentState) -> dict:
        print("\n--- AGENT: THINKING ---")

        # 1. 智能记忆管理：检查并摘要历史消息
        # state = await self.context_manager.manage_context(state)

        messages: List[BaseMessage] = state["messages"]
        th_count = state["th_count"]

        has_plan = state.get("plan") is not None
        has_context_builder = self.context_builder is not None

        # 2. 动态上下文构建：如果存在计划且有上下文构建器则使用专用上下文
        try:
            if has_plan and has_context_builder:
                # 使用专用上下文构建器
                context = await self.context_builder.build_context(state, self.system_prompt)
                builder_type = self.context_builder.get_builder_type()
                print(f"--- AGENT: Using focused {builder_type} context ({len(context)} messages) ---")
            else:
                # 使用传统方法：无计划或无专用构建器
                if not any(isinstance(m, SystemMessage) for m in messages):
                    system_message = SystemMessage(content=self.system_prompt)
                    messages = [system_message, *messages]
                context = messages
                print(f"--- AGENT: Using traditional context ({len(context)} messages) ---")
        except Exception as e:
            print(f"Warning: Context building failed, falling back to traditional method: {e}")
            # 降级处理：使用传统方法
            if not any(isinstance(m, SystemMessage) for m in messages):
                system_message = SystemMessage(content=self.system_prompt)
                messages = [system_message, *messages]
            context = messages

        # 3. 根据th_count处理Agent空转问题
        if th_count > 1:
            # Agent连续空转，需要强制性prompt
            last_message = messages[-1].content if messages else "No previous message"
            forceful_prompt = f"""
                            "Your previous response was not a valid tool call. You just said: '{last_message}'.\n\n"
                            "You MUST respond with a tool call to continue. \n"
                            "Please perform a rigorous self-assessment using the following guide and then select the single most logical next tool to call."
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

        # 记录思考上下文到scratchpad
        context_info = self.context_manager.get_context_info(state)
        context_type = "focused" if (has_plan and has_context_builder) else "traditional"
        state = self.context_manager.add_to_scratchpad(
            state, f"Thinking (attempt {th_count + 1}, {context_type}): {context_info}"
        )

        # 4. 准备绑定了工具的LLM并调用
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

        for tool_call in tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]

            print(f" - Executing: {tool_name}({json.dumps(tool_args, ensure_ascii=False)})")

            try:
                tool_instance = self.tools.get_tool(tool_name)
                observation = await tool_instance.run(**tool_args)

                # 记录成功的工具调用到scratchpad
                scratchpad_entries.append(f"✓ {tool_name}: {str(observation)[:100]}...")

            except Exception as e:
                observation = f"Error executing tool '{tool_name}': {e}"
                print(f" - Error: {observation}")

                # 记录失败的工具调用到scratchpad
                scratchpad_entries.append(f"✗ {tool_name}: Error - {str(e)[:100]}...")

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

        return {
            "messages": results,
            "th_count": 0,
            "is_finished": is_finished,
            "final_output": final_output,
            "scratchpad": updated_scratchpad
        }
