import os

from agent.planning_agent import PlanningAgent
from core.plan_manager import PlanManager
from core.types import BaseLLM
from prompts.templates import PlanningSystemPromptConfig
from tools.search import SearchTool


class Assistant(PlanningAgent):

    def __init__(
            self,
            llm: BaseLLM,
            plan_output_file: str = None
    ):
        tvy_api_key = os.getenv("TAVILY_API_KEY")
        if not tvy_api_key:
            raise ValueError("环境变量 TAVILY_API_KEY 未设置，无法初始化 SearchTool。")

        super().__init__(
            llm=llm,
            system_prompt_config=PlanningSystemPromptConfig(role_definition="你是一个智能问答助手", task_context="回答用户的问题"),
            additional_tools=[SearchTool(api_key=tvy_api_key)],
            plan_manager=PlanManager(output_file=plan_output_file)
        )
