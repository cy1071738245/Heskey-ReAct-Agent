from typing import List

from agent.planning_agent import PlanningAgent
from core.context_builder import ContextBuilderFactory
from core.plan_manager import PlanManager
from core.types import BaseTool, BaseLLM
from prompts.templates import PlanningSystemPromptConfig, TASK_CONTEXT_SOFTWARE_ENGINEERING
from tools.code_editor import CodeEditorTool
from tools.filesystem import FileSystemTool
from tools.memory import MemoryTool
from tools.shell import ShellTool
from tools.testing import TestingTool


class ProgrammingAgent(PlanningAgent):
    """
    编程专用智能代理
    
    自动配置编程相关的工具和上下文构建器：
    - 使用编程专用的上下文构建策略
    - 集成技术栈智能识别
    - 配备完整的开发工具集
    """

    def __init__(
            self,
            llm: BaseLLM,
            plan_output_file: str = None,
            workspace: str = None
    ):
        """
        初始化编程代理
        
        Args:
            llm: 大语言模型实例
            plan_output_file: 计划输出文件路径
            workspace: 工作目录
        """
        # 构建编程工具集
        additional_tools: List[BaseTool] = [
            ShellTool(work_dir=workspace),
            FileSystemTool(work_dir=workspace),
            CodeEditorTool(work_dir=workspace),
            TestingTool(work_dir=workspace)
        ]

        plan_manager = PlanManager(output_file=plan_output_file)

        # 创建专用上下文构建器
        programming_context_builder = ContextBuilderFactory.create(
            "programming",
            plan_manager=plan_manager,
            memory_tool=MemoryTool(),
            llm=llm
        )

        super().__init__(
            llm=llm,
            system_prompt_config=PlanningSystemPromptConfig(
                role_definition="你是一个高级AI软件工程师",
                task_context=TASK_CONTEXT_SOFTWARE_ENGINEERING
            ),
            additional_tools=additional_tools,
            plan_manager=plan_manager,
            context_builder=programming_context_builder
        )
