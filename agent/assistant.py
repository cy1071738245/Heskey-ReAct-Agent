import os
import time
from typing import Optional, List

from langgraph.types import Checkpointer

from agent.planning_agent import PlanningAgent
from core.plan_manager import PlanManager
from core.types import BaseLLM, BaseTool
from prompts.templates import PlanningSystemPromptConfig
from tools.mcps import get_mcp_tools
from tools.search import SearchTool


class Assistant(PlanningAgent):

    def __init__(
            self,
            llm: BaseLLM,
            plan_output_file: str = None,
            mcp_servers_tools: List[BaseTool] = None,
            memory: Checkpointer = None
    ):
        """
        初始化助手

        Args:
            llm: 大语言模型实例
            plan_output_file: 计划输出文件路径
            mcp_servers_tools: MCP 服务器工具列表
            memory: 检查点内存实例
        """
        tvy_api_key = os.getenv("TAVILY_API_KEY")
        if not tvy_api_key:
            raise ValueError("环境变量 TAVILY_API_KEY 未设置，无法初始化 SearchTool。")

        if mcp_servers_tools:
            additional_tools = [SearchTool(api_key=tvy_api_key), *mcp_servers_tools]
        else:
            additional_tools = [SearchTool(api_key=tvy_api_key)]

        super().__init__(
            llm=llm,
            plan_manager=PlanManager(output_file=plan_output_file),
            system_prompt_config=PlanningSystemPromptConfig(
                role_definition="你是一个智能问答助手",
                task_context=f"当前时间是{time.strftime('%Y-%m-%d %H:%M:%S')}\n请认真回答用户的问题！"
            ),
            additional_tools=additional_tools,
            memory=memory
        )

    @classmethod
    async def create(
            cls,
            llm: BaseLLM,
            mcp_servers_config: Optional[dict] = None,
            plan_output_file: str = None,
            memory: Checkpointer = None,
    ) -> "Assistant":
        """异步工厂函数：加载MCP工具并创建Assistant"""
        mcp_servers_tools = await get_mcp_tools(mcp_servers_config)
        instance = cls(
            llm=llm,
            plan_output_file=plan_output_file,
            mcp_servers_tools=mcp_servers_tools,
            memory=memory,
        )
        return instance
