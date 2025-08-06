from typing import List

from agent.planning_agent import PlanningAgent
from core.types import BaseTool, BaseLLM
from prompts.templates import PlanningSystemPromptConfig, TASK_CONTEXT_SOFTWARE_ENGINEERING
from tools.code_editor import CodeEditorTool
from tools.filesystem import FileSystemTool
from tools.shell import ShellTool
from tools.testing import TestingTool


class ProgrammingAgent(PlanningAgent):

    def __init__(
            self,
            llm: BaseLLM,
            plan_output_file: str = None,
            workspace: str = None
    ):
        additional_tools: List[BaseTool] = [
            ShellTool(work_dir=workspace),
            FileSystemTool(work_dir=workspace),
            CodeEditorTool(work_dir=workspace),
            TestingTool(work_dir=workspace)
        ]
        super().__init__(
            llm=llm,
            system_prompt_config=PlanningSystemPromptConfig(role_definition="你是一个非常专业的软件工程师",
                                                            task_context=TASK_CONTEXT_SOFTWARE_ENGINEERING),
            additional_tools=additional_tools,
            plan_output_file=plan_output_file
        )
