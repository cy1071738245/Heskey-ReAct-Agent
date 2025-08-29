import os
from typing import List, Optional

from langgraph.types import Checkpointer

from agent.planning_agent import PlanningAgent
from core.plan_manager import PlanManager
from core.types import BaseTool, BaseLLM
from prompts.templates import PlanningSystemPromptConfig, create_planning_system_prompt, \
    TASK_CONTEXT_SOFTWARE_ENGINEERING
from service.knowledge_base_service import knowledge_service
from tools import SearchTool
from tools.browser import BrowserTool
from tools.code_editor import CodeEditorTool
from tools.code_linter import CodeLinterTool
from tools.context_files import ContextFilesTool
from tools.filesystem import FileSystemTool
from tools.mcps import get_mcp_tools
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
    - 支持动态技术栈规范查询
    """

    def __init__(
            self,
            llm: BaseLLM,
            plan_output_file: str = None,
            workspace: str = None,
            mcp_servers_tools: List[BaseTool] = None,
            memory: Checkpointer = None
    ):
        """
        初始化编程代理
        
        Args:
            llm: 大语言模型实例
            plan_output_file: 计划输出文件路径
            workspace: 工作目录
            mcp_servers_tools: MCP 服务器工具列表
            memory: 记忆实例
        """
        # 创建计划管理器
        plan_manager = PlanManager(output_file=plan_output_file)

        search_api_key = os.getenv("TAVILY_API_KEY")
        # 构建编程工具集
        additional_tools: List[BaseTool] = [
            ContextFilesTool(work_dir=workspace),
            ShellTool(work_dir=workspace),
            FileSystemTool(work_dir=workspace),
            CodeEditorTool(work_dir=workspace),
            CodeLinterTool(work_dir=workspace),
            TestingTool(work_dir=workspace),
            BrowserTool(work_dir=workspace),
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
        if mcp_servers_tools:
            additional_tools.extend(mcp_servers_tools)

        self.role_definition = "你是一个高级AI软件工程师"
        super().__init__(
            llm=llm,
            plan_manager=plan_manager,
            system_prompt_config=PlanningSystemPromptConfig(
                role_definition=self.role_definition,
                task_context=TASK_CONTEXT_SOFTWARE_ENGINEERING
            ),
            additional_tools=additional_tools,
            memory=memory
        )

    @classmethod
    async def create(
            cls,
            llm: BaseLLM,
            plan_output_file: str = None,
            workspace: str = None,
            mcp_servers_config: Optional[dict] = None,
            memory: Checkpointer = None
    ) -> "ProgrammingAgent":
        """
        加载MCP工具并创建编程代理

        Args:
            llm: 大语言模型实例
            plan_output_file: 计划输出文件路径
            workspace: 工作目录
            mcp_servers_config: MCP 服务器配置
            memory: 记忆实例
        """
        mcp_servers_tools = await get_mcp_tools(mcp_servers_config)
        # 初始化编程代理
        return cls(
            llm=llm,
            plan_output_file=plan_output_file,
            workspace=workspace,
            mcp_servers_tools=mcp_servers_tools,
            memory=memory
        )

    async def invoke(self, user_request: str, session_id: str = None, max_iterations: int = 100, verbose: bool = False):
        """
        执行用户请求的任务，支持动态技术栈识别
        
        Args:
            user_request: 用户的任务请求
            session_id: 会话ID，用于区分不同的任务执行上下文
            max_iterations: 最大迭代次数
            verbose: 是否打印详细信息
        
        Returns:
            执行结果字典
        """

        if verbose:
            print(f"\n🔍 解析用户技术栈偏好...")

        backend_tech, frontend_tech = knowledge_service.parse_user_tech_preferences(user_request)

        if verbose:
            print(f"   后端技术栈: {backend_tech}")
            print(f"   前端技术栈: {frontend_tech}")

        # 获取对应的技术规范
        backend_spec, frontend_spec = knowledge_service.get_tech_specifications(backend_tech, frontend_tech)

        enhanced_task_context = f"""
{TASK_CONTEXT_SOFTWARE_ENGINEERING}

---

## 📋 当前任务的技术栈规范

基于用户需求，本次任务将采用以下技术栈规范：

### 后端技术栈规范 ({backend_tech.upper()})
{backend_spec}

### 前端技术栈规范 ({frontend_tech.upper()})  
{frontend_spec}

---

**⚠️  重要提醒：**
- 你必须严格按照上述技术栈规范进行开发
- 这些规范已根据用户需求动态选择，请勿偏离
- 如需其他技术栈支持，请明确告知用户并获得确认

"""

        # 动态更新system_prompt
        self.system_prompt = create_planning_system_prompt(
            role_definition=self.role_definition,
            task_context=enhanced_task_context,
            available_tools=self.tools
        )

        if verbose:
            print(f"✅ 技术栈规范已加载，准备开始执行...")

        return await super().invoke(user_request, session_id, max_iterations, verbose)
