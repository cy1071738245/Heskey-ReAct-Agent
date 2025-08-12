"""
编程Agent专用上下文构建器
专注于技术栈识别、代码规范、最佳实践等编程相关上下文
"""
from typing import List, Dict, Any

from langchain_core.messages import BaseMessage, SystemMessage

from core.context_builder import ContextBuilder, ContextBuilderFactory
from core.plan import Step
from core.plan_manager import PlanManager
from core.tech_stack_analyzer import TechStackAnalyzer, TechStackRecommendation
from core.types import BaseLLM
from graph.state import AgentState
from tools.memory import MemoryTool


class ProgrammingContextBuilder(ContextBuilder):
    """
    编程Agent专用上下文构建器
    
    专注于：
    - 技术栈智能识别
    - 编程规范和最佳实践检索
    - 代码相关知识库搜索
    - 开发任务焦点识别
    """

    def __init__(self, plan_manager: PlanManager, memory_tool: MemoryTool = None, llm: BaseLLM = None):
        """
        初始化编程上下文构建器
        
        Args:
            plan_manager: 计划管理器
            memory_tool: 记忆工具实例
            llm: LLM实例，用于技术栈分析
        """
        self.plan_manager = plan_manager
        self.memory_tool = memory_tool or MemoryTool()

        # 技术栈分析器
        self.tech_stack_analyzer = TechStackAnalyzer(llm) if llm else None

    def get_builder_type(self) -> str:
        """获取构建器类型标识"""
        return "programming"

    async def build_context(self, state: AgentState, system_prompt: str) -> List[BaseMessage]:
        """
        构建编程Agent的专用上下文
        
        Args:
            state: 当前Agent状态
            system_prompt: 基础系统提示词
            
        Returns:
            优化后的消息列表
        """
        messages = state.get("messages", [])

        # 1. 识别当前编程焦点
        current_focus = await self._identify_current_focus()

        # 2. 智能分析技术栈需求
        tech_stack_recommendation = await self._analyze_tech_stack_requirements(state, current_focus)

        # 3. 检索编程相关上下文
        relevant_context = await self._retrieve_relevant_context(current_focus, state)
        relevant_context["tech_stack_recommendation"] = tech_stack_recommendation

        # 4. 组装编程专用消息
        focused_messages = self._assemble_programming_messages(
            messages, system_prompt, current_focus, relevant_context
        )

        return focused_messages

    async def _identify_current_focus(self) -> Dict[str, Any]:
        """
        识别当前编程任务焦点
        
        Returns:
            包含编程焦点信息的字典
        """
        focus_info = {
            "task": None,
            "step_description": "",
            "keywords": [],
            "context_type": "general",
            "programming_phase": "planning"  # planning, implementation, debugging, testing
        }

        try:
            # 获取下一个待执行步骤
            next_step_json = self.plan_manager.get_next_step()

            if "Error" not in next_step_json and "All steps" not in next_step_json:
                # 解析步骤信息
                step = Step.model_validate_json(next_step_json)
                focus_info["task"] = step
                focus_info["step_description"] = step.description

                # 从步骤描述中提取编程相关关键词和确定上下文类型
                description = step.description.lower()
                focus_info["keywords"] = self._extract_programming_keywords(description)
                focus_info["context_type"] = self._determine_programming_context_type(description)
                focus_info["programming_phase"] = self._determine_programming_phase(description)

        except Exception as e:
            print(f"Warning: Failed to identify programming focus: {e}")

        return focus_info

    async def _analyze_tech_stack_requirements(
            self,
            state: AgentState,
            focus_info: Dict[str, Any]
    ) -> TechStackRecommendation:
        """
        智能分析技术栈需求（编程Agent专用）
        
        Args:
            state: Agent状态
            focus_info: 焦点信息
            
        Returns:
            技术栈推荐结果
        """
        if not self.tech_stack_analyzer:
            # 如果没有技术栈分析器，返回默认推荐
            return TechStackRecommendation(
                backend="python_fastapi",
                frontend="react",
                reasoning="No tech stack analyzer available, using programming defaults"
            )

        try:
            # 获取用户原始请求
            user_request = ""
            messages = state.get("messages", [])

            # 从消息历史中提取用户请求
            for message in messages:
                if hasattr(message, 'content') and message.content:
                    if not message.content.startswith("## Current Plan Status"):
                        user_request = message.content
                        break

            # 结合当前步骤描述和编程阶段分析技术栈
            analysis_context = user_request
            if focus_info.get("step_description"):
                analysis_context += f"\n当前步骤: {focus_info['step_description']}"
                analysis_context += f"\n开发阶段: {focus_info.get('programming_phase', 'implementation')}"

            # 调用技术栈分析器
            recommendation = await self.tech_stack_analyzer.analyze_requirements(
                analysis_context,
                context={
                    "current_step": focus_info.get("step_description", ""),
                    "context_type": focus_info.get("context_type", "general"),
                    "programming_phase": focus_info.get("programming_phase", "implementation")
                }
            )

            return recommendation

        except Exception as e:
            print(f"Warning: Tech stack analysis failed: {e}")
            return TechStackRecommendation(
                backend="python_fastapi",
                frontend="react",
                reasoning=f"Analysis failed ({str(e)}), using programming defaults"
            )

    async def _retrieve_relevant_context(
            self,
            focus_info: Dict[str, Any],
            state: AgentState
    ) -> Dict[str, Any]:
        """
        检索编程相关的上下文信息
        
        Args:
            focus_info: 焦点信息
            state: Agent状态
            
        Returns:
            编程相关上下文信息
        """
        context = {
            "memories": [],
            "tech_specifications": [],
            "scratchpad_summary": "",
            "plan_context": "",
            "programming_knowledge": []
        }

        # 1. 检索编程相关记忆
        if focus_info["keywords"]:
            try:
                # 为每个编程关键词搜索记忆
                all_memories = []
                for keyword in focus_info["keywords"][:2]:  # 限制关键词数量
                    memory_results = await self.memory_tool._search_memories(keyword, limit=1)
                    if "Found" in memory_results:
                        all_memories.append(memory_results)

                context["memories"] = all_memories
            except Exception as e:
                print(f"Warning: Failed to retrieve programming memories: {e}")

        # 2. 根据编程阶段检索特定知识
        programming_phase = focus_info.get("programming_phase", "implementation")
        phase_queries = {
            "planning": ["architecture patterns", "project structure", "tech stack"],
            "implementation": ["coding patterns", "best practices", "quick start"],
            "debugging": ["debugging tips", "error handling", "troubleshooting"],
            "testing": ["testing patterns", "test automation", "quality assurance"]
        }

        if programming_phase in phase_queries:
            try:
                for query in phase_queries[programming_phase][:2]:
                    results = await self.memory_tool._search_memories(query, limit=1)
                    if "Found" in results:
                        context["programming_knowledge"].append(results)
            except Exception as e:
                print(f"Warning: Failed to retrieve phase-specific knowledge: {e}")

        # 3. 获取scratchpad摘要
        scratchpad = state.get("scratchpad", [])
        if scratchpad:
            # 取最近的几条scratchpad记录
            recent_scratchpad = scratchpad[-3:] if len(scratchpad) > 3 else scratchpad
            context["scratchpad_summary"] = "Recent actions: " + "; ".join(recent_scratchpad)

        # 4. 获取计划上下文
        if focus_info["task"]:
            context["plan_context"] = f"Current step ({focus_info['task'].id}): {focus_info['step_description']}"

        return context

    def _extract_programming_keywords(self, description: str) -> List[str]:
        """从步骤描述中提取编程相关关键词"""
        # 编程相关关键词映射
        keyword_patterns = {
            "api": ["api", "endpoint", "rest", "http", "request", "response", "服务"],
            "frontend": ["react", "vue", "angular", "component", "ui", "interface", "page", "前端", "界面"],
            "backend": ["server", "database", "model", "service", "backend", "后端", "数据库"],
            "testing": ["test", "testing", "verify", "check", "validate", "测试", "验证"],
            "debugging": ["debug", "fix", "error", "issue", "problem", "bug", "调试", "错误"],
            "deployment": ["deploy", "build", "run", "start", "launch", "部署", "构建"],
            "configuration": ["config", "setup", "install", "configure", "environment", "配置", "安装"],
            "authentication": ["auth", "login", "register", "jwt", "session", "认证", "登录"],
            "database": ["sql", "query", "table", "migration", "orm", "数据库", "查询"]
        }

        keywords = []
        for category, patterns in keyword_patterns.items():
            if any(pattern in description for pattern in patterns):
                keywords.append(category)

        return keywords or ["general"]

    def _determine_programming_context_type(self, description: str) -> str:
        """确定编程上下文类型"""
        if any(word in description for word in ["api", "endpoint", "rest", "http", "服务"]):
            return "api_development"
        elif any(word in description for word in ["react", "vue", "component", "ui", "frontend", "前端", "界面"]):
            return "frontend_development"
        elif any(word in description for word in ["database", "sql", "query", "数据库"]):
            return "database_development"
        elif any(word in description for word in ["test", "testing", "verify", "测试"]):
            return "testing"
        elif any(word in description for word in ["debug", "fix", "error", "调试"]):
            return "debugging"
        elif any(word in description for word in ["deploy", "build", "run", "部署"]):
            return "deployment"
        else:
            return "general_programming"

    def _determine_programming_phase(self, description: str) -> str:
        """确定编程开发阶段"""
        if any(word in description for word in ["plan", "design", "architecture", "structure", "规划", "设计"]):
            return "planning"
        elif any(word in description for word in ["test", "testing", "verify", "测试", "验证"]):
            return "testing"
        elif any(word in description for word in ["debug", "fix", "error", "issue", "调试", "修复"]):
            return "debugging"
        else:
            return "implementation"

    def _assemble_programming_messages(
            self,
            original_messages: List[BaseMessage],
            system_prompt: str,
            focus_info: Dict[str, Any],
            relevant_context: Dict[str, Any]
    ) -> List[BaseMessage]:
        """
        组装编程专用消息列表
        
        Args:
            original_messages: 原始消息列表
            system_prompt: 基础系统提示词
            focus_info: 焦点信息
            relevant_context: 相关上下文
            
        Returns:
            优化后的消息列表
        """
        focused_messages = []

        # 1. 增强的编程专用系统提示词
        enhanced_system_prompt = self._create_enhanced_system_prompt(
            system_prompt, focus_info, relevant_context
        )
        focused_messages.append(SystemMessage(content=enhanced_system_prompt))

        # 2. 只保留最近的关键消息
        recent_messages = self._select_relevant_messages(original_messages, focus_info)
        focused_messages.extend(recent_messages)

        return focused_messages

    def _create_enhanced_system_prompt(
            self,
            base_prompt: str,
            focus_info: Dict[str, Any],
            context: Dict[str, Any]
    ) -> str:
        """创建编程专用的增强系统提示词"""

        enhanced_prompt = base_prompt + "\n\n"

        # 添加当前编程焦点信息
        if focus_info.get("task"):
            enhanced_prompt += f"## Current Programming Focus: \n{context.get('plan_context', '')}\n"
            enhanced_prompt += f"Development Phase: {focus_info.get('programming_phase', 'implementation')}\n\n"

        # 添加技术栈推荐和规范
        tech_stack_recommendation = context.get("tech_stack_recommendation")
        if tech_stack_recommendation and tech_stack_recommendation.backend:
            enhanced_prompt += f"## Recommended Tech Stack:\n"
            enhanced_prompt += f"- Backend: {tech_stack_recommendation.backend}\n"
            if tech_stack_recommendation.frontend:
                enhanced_prompt += f"- Frontend: {tech_stack_recommendation.frontend}\n"
            if tech_stack_recommendation.database:
                enhanced_prompt += f"- Database: {tech_stack_recommendation.database}\n"
            enhanced_prompt += f"- Complexity: {tech_stack_recommendation.complexity}\n"
            enhanced_prompt += f"- Reasoning: {tech_stack_recommendation.reasoning}\n\n"

        # 添加技术规范
        if context.get("tech_specifications"):
            enhanced_prompt += "## Technical Specifications:\n"
            for spec in context["tech_specifications"][:2]:  # 限制规范数量
                enhanced_prompt += f"{spec}\n\n"

        # 添加编程阶段特定知识
        if context.get("programming_knowledge"):
            enhanced_prompt += "## Phase-Specific Knowledge:\n"
            for knowledge in context["programming_knowledge"][:1]:  # 限制知识数量
                enhanced_prompt += f"{knowledge}\n\n"

        # 添加相关记忆
        if context.get("memories"):
            enhanced_prompt += "## Relevant Programming Knowledge:\n"
            for memory in context["memories"][:1]:  # 限制记忆数量
                enhanced_prompt += f"{memory}\n\n"

        # 添加scratchpad摘要
        if context.get("scratchpad_summary"):
            enhanced_prompt += f"## Recent Context: \n{context['scratchpad_summary']}\n\n"

        # 根据上下文类型添加编程指导
        context_guidance = self._get_programming_context_guidance(focus_info.get("context_type", "general"))
        if context_guidance:
            enhanced_prompt += f"## Programming Guidance: \n{context_guidance}\n\n"

        return enhanced_prompt

    def _get_programming_context_guidance(self, context_type: str) -> str:
        """获取编程特定上下文的指导信息"""
        guidance_map = {
            "api_development": "Focus on API design, HTTP methods, status codes, data validation, and OpenAPI documentation.",
            "frontend_development": "Focus on component structure, state management, user experience, and responsive design.",
            "database_development": "Focus on schema design, query optimization, data integrity, and migration strategies.",
            "testing": "Focus on test coverage, edge cases, unit tests, integration tests, and verification strategies.",
            "debugging": "Focus on error analysis, root cause identification, systematic problem-solving, and logging.",
            "deployment": "Focus on environment setup, dependency management, CI/CD, and launch procedures.",
            "general_programming": "Focus on code quality, best practices, maintainability, and documentation."
        }

        return guidance_map.get(context_type, "")


# 注册编程上下文构建器到工厂
ContextBuilderFactory.register("programming", ProgrammingContextBuilder)
