"""
写作Agent专用上下文构建器
专注于写作风格、语法规范、参考资料等写作相关上下文
"""
from typing import List, Dict, Any

from langchain_core.messages import BaseMessage

from core.context_builder import ContextBuilder, ContextBuilderFactory
from core.plan import Step
from core.plan_manager import PlanManager
from core.types import BaseLLM
from graph.state import AgentState
from tools.memory import MemoryTool


class WritingContextBuilder(ContextBuilder):
    """
    写作Agent专用上下文构建器
    
    专注于：
    - 写作风格识别和应用
    - 语法规范和写作技巧
    - 参考资料和素材检索
    - 写作任务类型识别
    """

    def __init__(self, plan_manager: PlanManager, memory_tool: MemoryTool = None, llm: BaseLLM = None):
        """
        初始化写作上下文构建器
        
        Args:
            plan_manager: 计划管理器
            memory_tool: 记忆工具实例
            llm: LLM实例（可选）
        """
        self.plan_manager = plan_manager
        self.memory_tool = memory_tool or MemoryTool()
        self.llm = llm

    def get_builder_type(self) -> str:
        """获取构建器类型标识"""
        return "writing"

    async def build_context(self, state: AgentState, system_prompt: str) -> List[BaseMessage]:
        """
        构建写作Agent的专用上下文
        
        Args:
            state: 当前Agent状态
            system_prompt: 基础系统提示词
            
        Returns:
            优化后的消息列表
        """
        messages = state.get("messages", [])

        # 1. 识别当前写作焦点
        current_focus = await self._identify_current_focus()

        # 2. 检索写作相关上下文
        relevant_context = await self._retrieve_relevant_context(current_focus, state)

        # 3. 组装写作专用消息
        focused_messages = self._assemble_messages(
            messages, system_prompt, current_focus, relevant_context
        )

        return focused_messages

    async def _identify_current_focus(self) -> Dict[str, Any]:
        """
        识别当前写作任务焦点
        
        Returns:
            包含写作焦点信息的字典
        """
        focus_info = {
            "task": None,
            "step_description": "",
            "keywords": [],
            "context_type": "general",
            "writing_type": "article",  # article, blog, email, report, creative, academic
            "writing_stage": "planning",  # planning, drafting, editing, reviewing
            "target_audience": "general",
            "writing_style": "neutral"  # formal, casual, academic, creative
        }

        try:
            # 获取下一个待执行步骤
            next_step_json = self.plan_manager.get_next_step()

            if "Error" not in next_step_json and "All steps" not in next_step_json:
                # 解析步骤信息
                step = Step.model_validate_json(next_step_json)
                focus_info["task"] = step
                focus_info["step_description"] = step.description

                # 从步骤描述中提取写作相关关键词和确定上下文类型
                description = step.description.lower()
                focus_info["keywords"] = self._extract_writing_keywords(description)
                focus_info["context_type"] = self._determine_writing_context_type(description)
                focus_info["writing_type"] = self._determine_writing_type(description)
                focus_info["writing_stage"] = self._determine_writing_stage(description)
                focus_info["writing_style"] = self._determine_writing_style(description)

        except Exception as e:
            print(f"Warning: Failed to identify writing focus: {e}")

        return focus_info

    async def _retrieve_relevant_context(
            self,
            focus_info: Dict[str, Any],
            state: AgentState
    ) -> Dict[str, Any]:
        """
        检索写作相关的上下文信息
        
        Args:
            focus_info: 焦点信息
            state: Agent状态
            
        Returns:
            写作相关上下文信息
        """
        context = {
            "memories": [],
            "writing_guides": [],
            "style_references": [],
            "scratchpad_summary": "",
            "plan_context": ""
        }

        # 1. 检索写作相关记忆
        if focus_info["keywords"]:
            try:
                # 为每个写作关键词搜索记忆
                all_memories = []
                for keyword in focus_info["keywords"][:2]:  # 限制关键词数量
                    memory_results = await self.memory_tool._search_memories(keyword, limit=1)
                    if "Found" in memory_results:
                        all_memories.append(memory_results)

                context["memories"] = all_memories
            except Exception as e:
                print(f"Warning: Failed to retrieve writing memories: {e}")

        # 2. 根据写作类型检索特定指南
        writing_type = focus_info.get("writing_type", "article")
        type_queries = {
            "article": ["article writing", "journalism", "news writing"],
            "blog": ["blog writing", "content marketing", "SEO writing"],
            "email": ["email writing", "business communication", "formal correspondence"],
            "report": ["report writing", "business writing", "data presentation"],
            "creative": ["creative writing", "storytelling", "narrative techniques"],
            "academic": ["academic writing", "research papers", "scholarly communication"]
        }

        if writing_type in type_queries:
            try:
                for query in type_queries[writing_type][:1]:
                    results = await self.memory_tool._search_memories(query, limit=1)
                    if "Found" in results:
                        context["writing_guides"].append(results)
            except Exception as e:
                print(f"Warning: Failed to retrieve writing guides: {e}")

        # 3. 根据写作风格检索参考资料
        writing_style = focus_info.get("writing_style", "neutral")
        style_queries = {
            "formal": ["formal writing", "business style", "professional communication"],
            "casual": ["conversational writing", "informal style", "friendly tone"],
            "academic": ["academic style", "scholarly writing", "research methodology"],
            "creative": ["creative style", "literary techniques", "artistic expression"]
        }

        if writing_style in style_queries:
            try:
                for query in style_queries[writing_style][:1]:
                    results = await self.memory_tool._search_memories(query, limit=1)
                    if "Found" in results:
                        context["style_references"].append(results)
            except Exception as e:
                print(f"Warning: Failed to retrieve style references: {e}")

        # 4. 获取scratchpad摘要
        scratchpad = state.get("scratchpad", [])
        if scratchpad:
            # 取最近的几条scratchpad记录
            recent_scratchpad = scratchpad[-3:] if len(scratchpad) > 3 else scratchpad
            context["scratchpad_summary"] = "Recent actions: " + "; ".join(recent_scratchpad)

        # 5. 获取计划上下文
        if focus_info["task"]:
            context["plan_context"] = f"Current step ({focus_info['task'].id}): {focus_info['step_description']}"

        return context

    def _extract_writing_keywords(self, description: str) -> List[str]:
        """从步骤描述中提取写作相关关键词"""
        # 写作相关关键词映射
        keyword_patterns = {
            "article": ["article", "news", "story", "journalism", "报道", "文章"],
            "blog": ["blog", "post", "content", "SEO", "博客", "内容"],
            "email": ["email", "message", "correspondence", "communication", "邮件", "信件"],
            "report": ["report", "analysis", "summary", "findings", "报告", "分析"],
            "creative": ["story", "novel", "creative", "fiction", "narrative", "创作", "故事"],
            "editing": ["edit", "revise", "proofread", "improve", "修改", "编辑"],
            "research": ["research", "source", "reference", "citation", "调研", "资料"],
            "style": ["tone", "style", "voice", "format", "风格", "语调"],
            "structure": ["structure", "outline", "organization", "flow", "结构", "大纲"]
        }

        keywords = []
        for category, patterns in keyword_patterns.items():
            if any(pattern in description for pattern in patterns):
                keywords.append(category)

        return keywords or ["general"]

    def _determine_writing_context_type(self, description: str) -> str:
        """确定写作上下文类型"""
        if any(word in description for word in ["article", "news", "journalism", "报道"]):
            return "journalism"
        elif any(word in description for word in ["blog", "content", "SEO", "博客"]):
            return "content_marketing"
        elif any(word in description for word in ["email", "message", "correspondence", "邮件"]):
            return "business_communication"
        elif any(word in description for word in ["report", "analysis", "summary", "报告"]):
            return "business_writing"
        elif any(word in description for word in ["story", "creative", "fiction", "创作"]):
            return "creative_writing"
        elif any(word in description for word in ["research", "academic", "scholarly", "学术"]):
            return "academic_writing"
        else:
            return "general_writing"

    def _determine_writing_type(self, description: str) -> str:
        """确定写作类型"""
        if any(word in description for word in ["blog", "post", "博客"]):
            return "blog"
        elif any(word in description for word in ["email", "message", "邮件"]):
            return "email"
        elif any(word in description for word in ["report", "analysis", "报告"]):
            return "report"
        elif any(word in description for word in ["story", "creative", "fiction", "创作"]):
            return "creative"
        elif any(word in description for word in ["academic", "research", "学术"]):
            return "academic"
        else:
            return "article"

    def _determine_writing_stage(self, description: str) -> str:
        """确定写作阶段"""
        if any(word in description for word in ["plan", "outline", "structure", "规划", "大纲"]):
            return "planning"
        elif any(word in description for word in ["edit", "revise", "improve", "修改", "编辑"]):
            return "editing"
        elif any(word in description for word in ["review", "check", "proofread", "检查", "审核"]):
            return "reviewing"
        else:
            return "drafting"

    def _determine_writing_style(self, description: str) -> str:
        """确定写作风格"""
        if any(word in description for word in ["formal", "business", "professional", "正式", "商务"]):
            return "formal"
        elif any(word in description for word in ["casual", "conversational", "friendly", "随意", "友好"]):
            return "casual"
        elif any(word in description for word in ["academic", "scholarly", "research", "学术", "研究"]):
            return "academic"
        elif any(word in description for word in ["creative", "artistic", "literary", "创意", "文学"]):
            return "creative"
        else:
            return "neutral"

    def _create_enhanced_system_prompt(
            self,
            base_prompt: str,
            focus_info: Dict[str, Any],
            context: Dict[str, Any]
    ) -> str:
        """创建写作专用的增强系统提示词"""

        enhanced_prompt = base_prompt + "\n\n"

        # 添加当前写作焦点信息
        if focus_info.get("task"):
            enhanced_prompt += f"## Current Writing Focus: \n{context.get('plan_context', '')}\n"
            enhanced_prompt += f"Writing Type: {focus_info.get('writing_type', 'article')}\n"
            enhanced_prompt += f"Writing Stage: {focus_info.get('writing_stage', 'drafting')}\n"
            enhanced_prompt += f"Writing Style: {focus_info.get('writing_style', 'neutral')}\n\n"

        # 添加写作指南
        if context.get("writing_guides"):
            enhanced_prompt += "## Writing Guidelines:\n"
            for guide in context["writing_guides"]:
                enhanced_prompt += f"{guide}\n\n"

        # 添加风格参考
        if context.get("style_references"):
            enhanced_prompt += "## Style References:\n"
            for reference in context["style_references"]:
                enhanced_prompt += f"{reference}\n\n"

        # 添加相关记忆
        if context.get("memories"):
            enhanced_prompt += "## Relevant Writing Knowledge:\n"
            for memory in context["memories"][:1]:  # 限制记忆数量
                enhanced_prompt += f"{memory}\n\n"

        # 添加scratchpad摘要
        if context.get("scratchpad_summary"):
            enhanced_prompt += f"## Recent Context: \n{context['scratchpad_summary']}\n\n"

        # 根据上下文类型添加写作指导
        context_guidance = self._get_writing_context_guidance(focus_info.get("context_type", "general"))
        if context_guidance:
            enhanced_prompt += f"## Writing Guidance: \n{context_guidance}\n\n"

        return enhanced_prompt

    def _get_writing_context_guidance(self, context_type: str) -> str:
        """获取写作特定上下文的指导信息"""
        guidance_map = {
            "journalism": "Focus on clear, factual reporting. Use the inverted pyramid structure. Include who, what, when, where, why.",
            "content_marketing": "Focus on audience engagement, SEO optimization, clear headings, and actionable content.",
            "business_communication": "Focus on clarity, professionalism, proper formatting, and clear call-to-action.",
            "business_writing": "Focus on data-driven insights, clear structure, executive summary, and actionable recommendations.",
            "creative_writing": "Focus on narrative voice, character development, vivid descriptions, and emotional resonance.",
            "academic_writing": "Focus on evidence-based arguments, proper citations, logical structure, and scholarly tone.",
            "general_writing": "Focus on clarity, coherence, proper grammar, and audience-appropriate tone."
        }

        return guidance_map.get(context_type, "")


# 注册写作上下文构建器到工厂
ContextBuilderFactory.register("writing", WritingContextBuilder)
