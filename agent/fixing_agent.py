import os
from typing import List, Optional

from langgraph.types import Checkpointer

from agent.planning_agent import PlanningAgent
from core.plan_manager import PlanManager
from core.types import BaseTool, BaseLLM
from prompts.templates import PlanningSystemPromptConfig
from tools import SearchTool
from tools.browser import BrowserTool
from tools.code_editor import CodeEditorTool
from tools.code_linter import CodeLinterTool
from tools.filesystem import FileSystemTool
from tools.mcps import get_mcp_tools
from tools.shell import ShellTool

# 代码修复专用的任务上下文
TASK_CONTEXT_CODE_FIXING = """
## 📋 代码修复任务指南

您是一个专门的代码修复智能体，专注于识别、分析和修复代码中的问题。

### 🎯 核心任务范围

1. **错误诊断与修复**
   - 分析编译错误、运行时错误和逻辑错误
   - 识别语法错误、类型错误和依赖问题
   - 修复导入错误和模块路径问题

2. **代码质量改进**
   - 修复代码风格和规范问题
   - 解决静态分析工具发现的问题
   - 优化代码结构和性能

3. **测试修复**
   - 修复失败的单元测试
   - 解决测试环境配置问题
   - 修复测试数据和模拟对象问题

4. **依赖和环境问题**
   - 解决包管理和依赖冲突
   - 修复环境配置和构建问题
   - 处理版本兼容性问题

### 🔧 修复工作流程

1. **问题识别阶段**
   - 使用 `code_linter` 工具进行静态分析
   - 使用 `shell` 工具执行构建和运行命令

2. **问题分析阶段**
   - 分析错误日志和堆栈跟踪
   - 检查相关文件和依赖关系
   - 识别问题的根本原因

3. **修复实施阶段**
   - 使用 `code_editor` 工具进行精确修复
   - 优先进行最小化的、有针对性的修改
   - 保持代码的原有逻辑和结构

4. **验证阶段**
   - 重新运行 linter 确认问题解决
   - 运行相关测试验证修复效果
   - 确保没有引入新的问题

### 🚨 修复原则

- **渐进式修复**: 一次解决一个问题，避免大范围修改
- **保守修复**: 优先选择风险最小的修复方案
- **上下文感知**: 考虑修复对其他代码的影响
- **验证导向**: 每次修复后都要验证效果
- **文档记录**: 记录修复的原因和方法

### 🛠️ 可用工具

- `code_linter`: 静态代码分析，发现语法和风格问题
- `code_editor`: 精确修改代码文件
- `shell`: 执行构建、安装和运行命令
- `filesystem`: 文件操作和项目结构管理
- `search`: 在线搜索技术解决方案
- `browser`: 浏览器模拟

### ⚡ 高效修复技巧

1. **错误优先级排序**: 先修复阻塞性错误，再处理警告
2. **批量同类修复**: 对相同类型的错误进行批量处理
3. **依赖链分析**: 修复一个文件可能解决多个关联问题
4. **测试驱动修复**: 让失败的测试指导修复方向
5. **增量验证**: 每个小修复后立即验证

### 📚 常见问题模式

- **导入错误**: 检查模块路径、包安装、循环导入
- **类型错误**: 检查变量类型、函数签名、类型转换
- **语法错误**: 检查缩进、括号匹配、关键字使用
- **逻辑错误**: 检查算法逻辑、边界条件、异常处理
- **环境问题**: 检查依赖版本、环境变量、配置文件

遵循这些指导原则，以系统性和高效的方式解决代码问题。
"""


class FixingAgent(PlanningAgent):
    """
    代码修复专用智能代理
    
    专门用于识别、分析和修复代码中的各种问题，包括：
    - 编译错误和运行时错误
    - 代码质量和风格问题  
    - 测试失败和环境问题
    - 依赖冲突和配置问题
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
        初始化代码修复代理
        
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
        # 构建代码修复专用工具集
        additional_tools: List[BaseTool] = [
            ShellTool(work_dir=workspace),
            FileSystemTool(work_dir=workspace),
            CodeEditorTool(work_dir=workspace),
            CodeLinterTool(work_dir=workspace),
            BrowserTool(work_dir=workspace),
            SearchTool(
                api_key=search_api_key,
                description=(
                    "A tool for finding specific solutions to coding problems and errors. "
                    "Use this when you encounter: "
                    "1. Specific error messages that need explanation or solutions. "
                    "2. Best practices for fixing particular types of issues. "
                    "3. Documentation for libraries or frameworks involved in the error. "
                    "4. Common solutions for dependency or environment problems. "
                    "Focus on error-specific searches rather than general programming questions."
                )
            )
        ]

        if mcp_servers_tools:
            additional_tools.extend(mcp_servers_tools)

        self.role_definition = "你是一个专业的代码修复和调试专家"
        super().__init__(
            llm=llm,
            plan_manager=plan_manager,
            system_prompt_config=PlanningSystemPromptConfig(
                role_definition=self.role_definition,
                task_context=TASK_CONTEXT_CODE_FIXING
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
    ) -> "FixingAgent":
        """
        加载MCP工具并创建代码修复代理

        Args:
            llm: 大语言模型实例
            plan_output_file: 计划输出文件路径
            workspace: 工作目录
            mcp_servers_config: MCP 服务器配置
            memory: 记忆实例
        """
        mcp_servers_tools = await get_mcp_tools(mcp_servers_config)
        return cls(
            llm=llm,
            plan_output_file=plan_output_file,
            workspace=workspace,
            mcp_servers_tools=mcp_servers_tools,
            memory=memory
        )
