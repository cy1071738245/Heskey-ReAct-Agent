import os
from typing import List

from agent.planning_agent import PlanningAgent
from core.plan_manager import PlanManager
from core.types import BaseTool, BaseLLM
from prompts.templates import PlanningSystemPromptConfig, TASK_CONTEXT_SOFTWARE_ENGINEERING
from tools import SearchTool
from tools.code_editor import CodeEditorTool
from tools.context_files import ContextFilesTool
from tools.filesystem import FileSystemTool
from tools.shell import ShellTool
from tools.testing import TestingTool


class ProgrammingAgent(PlanningAgent):
    """
    编程专用智能代理
    
    配备完整的开发工具集，采用简单稳定的上下文策略：
    - 保持提示前缀稳定，优化缓存命中率
    - 上下文只增不减，避免信息丢失
    - 依靠文件系统作为外部上下文存储
    - 使用多种上下文文件管理项目信息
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
        # 创建计划管理器
        plan_manager = PlanManager(output_file=plan_output_file)

        search_api_key = os.getenv("TAVILY_API_KEY")
        # 构建编程工具集，包括上下文文件管理
        additional_tools: List[BaseTool] = [
            ContextFilesTool(work_dir=workspace),
            ShellTool(work_dir=workspace),
            FileSystemTool(work_dir=workspace),
            CodeEditorTool(work_dir=workspace),
            TestingTool(work_dir=workspace),
            SearchTool(
                api_key=search_api_key,
                description=(
                    "A tool for finding specific, up-to-date technical information online. "
                    "Use this ONLY when you encounter: "
                    "1. A specific error message you don't understand. "
                    "2. A need for a specific library, package, or API that you are not familiar with. "
                    "3. A question about the latest version or features of a technology. "
                    "Do NOT use it for general programming logic or algorithms that you should already know."
                )
            )
        ]

        super().__init__(
            llm=llm,
            plan_manager=plan_manager,
            system_prompt_config=PlanningSystemPromptConfig(
                role_definition="你是一个高级AI软件工程师",
                task_context=TASK_CONTEXT_SOFTWARE_ENGINEERING
            ),
            additional_tools=additional_tools
        )
