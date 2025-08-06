import json
from typing import List

from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage, ToolMessage
from langchain_openai import ChatOpenAI

from core.plan_manager import PlanManager
from core.tool_collection import ToolCollection
from prompts.templates import NEXT_STEP_PROMPT_TEMPLATE
from .state import AgentState


class PlanningAgentNode:

    def __init__(self, llm: ChatOpenAI, tools: ToolCollection, system_prompt: str, plan_manager: PlanManager):
        self.llm = llm
        self.tools = tools
        self.system_prompt = system_prompt
        self.plan_manager = plan_manager

    async def think(self, state: AgentState) -> dict:
        print("\n--- AGENT: THINKING ---")

        messages: List[BaseMessage] = state["messages"]

        # 注入系统身份 (仅在对话开始时)
        if not any(isinstance(m, SystemMessage) for m in messages):
            system_message = SystemMessage(content=self.system_prompt)
            messages = [system_message, *messages]

        # 准备并注入动态的"思考检查清单"
        current_plan_status = self.plan_manager.get_status_summary_for_prompt()
        next_step_prompt = NEXT_STEP_PROMPT_TEMPLATE.format(
            plan_status=current_plan_status
        )

        # 将思考清单作为最后一条user消息注入
        injection = HumanMessage(content=next_step_prompt)

        # 准备绑定了工具的LLM
        llm_with_tools = self.llm.bind_tools(self.tools.get_schemas())

        # 调用LLM
        response = await llm_with_tools.ainvoke(messages + [injection])

        print(f"--- AGENT: THINKING RESPONSE: {'可能是工具调用！' if not response.content else response.content} ---")

        if hasattr(response, 'tool_calls') and response.tool_calls:
            for tool_call in response.tool_calls:
                print(f" - Tool Call: {tool_call['name']}({json.dumps(tool_call['args'], ensure_ascii=False)})")

        # 返回对状态的更新：只返回新的assistant消息
        return {"messages": [response]}


class ActionNode:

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
        for tool_call in tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]

            print(f" - Executing: {tool_name}({json.dumps(tool_args, ensure_ascii=False)})")

            try:
                tool_instance = self.tools.get_tool(tool_name)
                observation = await tool_instance.run(**tool_args)
            except Exception as e:
                observation = f"Error executing tool '{tool_name}': {e}"
                print(f" - Error: {observation}")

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

        return {
            "messages": results,
            "is_finished": is_finished,
            "final_output": final_output,
        }
