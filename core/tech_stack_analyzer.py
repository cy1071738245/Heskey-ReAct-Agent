"""
技术栈智能分析器
使用LLM分析用户需求，智能推断合适的技术栈和项目架构
"""
from dataclasses import dataclass
from typing import Dict, List, Optional

from langchain_core.messages import SystemMessage, HumanMessage

from .types import BaseLLM


@dataclass
class TechStackRecommendation:
    """技术栈推荐结果"""
    backend: Optional[str] = None
    frontend: Optional[str] = None
    database: Optional[str] = None
    deployment: Optional[str] = None
    project_type: str = "web_application"
    complexity: str = "medium"
    confidence: float = 0.8
    reasoning: str = ""


class TechStackAnalyzer:
    """
    技术栈智能分析器
    
    使用LLM分析用户需求，推断最合适的技术栈组合
    """

    def __init__(self, llm: BaseLLM):
        """
        初始化技术栈分析器
        
        Args:
            llm: LLM实例，用于需求分析
        """
        self.llm = llm

    async def analyze_requirements(self, user_request: str, context: Dict = None) -> TechStackRecommendation:
        """
        分析用户需求，推荐技术栈
        
        Args:
            user_request: 用户需求描述
            context: 额外上下文信息（如用户偏好、现有技术栈等）
            
        Returns:
            技术栈推荐结果
        """
        analysis_prompt = self._build_analysis_prompt(user_request, context)

        try:
            # 调用LLM进行分析
            messages = [
                SystemMessage(content=self._get_system_prompt()),
                HumanMessage(content=analysis_prompt)
            ]

            response = await self.llm.ainvoke(messages)
            result = self._parse_llm_response(response.content)

            return result

        except Exception as e:
            # 分析失败时返回默认推荐
            return TechStackRecommendation(
                backend="python_fastapi",
                frontend="react",
                reasoning=f"Analysis failed ({str(e)}), using default stack"
            )

    def _get_system_prompt(self) -> str:
        """获取技术栈分析的系统提示词"""
        return """
你是一个资深的技术架构师，擅长根据项目需求推荐最合适的技术栈。

分析用户需求时，请考虑：
1. 项目类型和规模
2. 性能和扩展性要求
3. 开发复杂度和学习曲线
4. 生态系统和社区支持

请以JSON格式返回分析结果：
{
    "backend": "python_fastapi|node_express|python_django|java_spring|go_gin",
    "frontend": "react|vue|angular|vanilla_js|next_js",
    "database": "postgresql|mysql|mongodb|sqlite|redis",
    "deployment": "docker|kubernetes|heroku|vercel|aws",
    "project_type": "web_application|api_service|data_dashboard|mobile_app|desktop_app",
    "complexity": "simple|medium|complex",
    "confidence": 0.8,
    "reasoning": "详细的推荐理由"
}

如果需求不明确，优先推荐学习曲线平缓、生态成熟的技术栈。
"""

    def _build_analysis_prompt(self, user_request: str, context: Dict = None) -> str:
        """构建分析提示词"""
        prompt = f"请分析以下项目需求并推荐技术栈：\n\n用户需求：{user_request}\n\n"

        if context:
            if context.get("user_preferences"):
                prompt += f"用户偏好：{context['user_preferences']}\n"
            if context.get("existing_stack"):
                prompt += f"现有技术栈：{context['existing_stack']}\n"
            if context.get("team_expertise"):
                prompt += f"团队技能：{context['team_expertise']}\n"

        prompt += "请提供技术栈推荐和详细理由。"
        return prompt

    def _parse_llm_response(self, response_content: str) -> TechStackRecommendation:
        """解析LLM响应为结构化数据"""
        try:
            import json
            import re

            # 尝试提取JSON部分
            json_match = re.search(r'\{.*\}', response_content, re.DOTALL)
            if json_match:
                json_str = json_match.group()
                data = json.loads(json_str)

                return TechStackRecommendation(
                    backend=data.get("backend"),
                    frontend=data.get("frontend"),
                    database=data.get("database"),
                    deployment=data.get("deployment"),
                    project_type=data.get("project_type", "web_application"),
                    complexity=data.get("complexity", "medium"),
                    confidence=float(data.get("confidence", 0.8)),
                    reasoning=data.get("reasoning", "")
                )
            else:
                # 如果没有JSON，尝试从文本中提取关键信息
                return self._extract_from_text(response_content)

        except Exception as e:
            # 解析失败，返回基于文本内容的推断
            return self._extract_from_text(response_content)

    def _extract_from_text(self, text: str) -> TechStackRecommendation:
        """从自然语言文本中提取技术栈信息"""
        text_lower = text.lower()

        # 简单的关键词匹配推断
        backend = None
        frontend = None

        # 后端技术栈推断
        if any(word in text_lower for word in ["fastapi", "fast api"]):
            backend = "python_fastapi"
        elif any(word in text_lower for word in ["django"]):
            backend = "python_django"
        elif any(word in text_lower for word in ["express", "node"]):
            backend = "node_express"
        elif any(word in text_lower for word in ["spring", "java"]):
            backend = "java_spring"
        elif any(word in text_lower for word in ["python", "api"]):
            backend = "python_fastapi"  # 默认Python推荐

        # 前端技术栈推断
        if any(word in text_lower for word in ["react"]):
            frontend = "react"
        elif any(word in text_lower for word in ["vue"]):
            frontend = "vue"
        elif any(word in text_lower for word in ["angular"]):
            frontend = "angular"
        elif any(word in text_lower for word in ["next", "next.js"]):
            frontend = "next_js"

        # 项目复杂度推断
        complexity = "simple"
        if any(word in text_lower for word in ["复杂", "大型", "企业级", "complex", "large"]):
            complexity = "complex"
        elif any(word in text_lower for word in ["中等", "medium"]):
            complexity = "medium"

        return TechStackRecommendation(
            backend=backend,
            frontend=frontend,
            complexity=complexity,
            reasoning=f"基于文本分析推断: {text[:200]}...",
            confidence=0.6  # 文本推断置信度较低
        )

    def get_knowledge_queries(self, recommendation: TechStackRecommendation) -> List[str]:
        """
        根据技术栈推荐生成知识库查询词
        
        Args:
            recommendation: 技术栈推荐结果
            
        Returns:
            知识库查询关键词列表
        """
        queries = []

        # 后端相关查询
        if recommendation.backend:
            backend_map = {
                "python_fastapi": ["FastAPI", "Python API", "FastAPI patterns"],
                "python_django": ["Django", "Django patterns", "Django best practices"],
                "node_express": ["Express.js", "Node.js API", "Express patterns"],
                "java_spring": ["Spring Boot", "Java API", "Spring patterns"],
                "go_gin": ["Gin framework", "Go API", "Gin patterns"]
            }
            queries.extend(backend_map.get(recommendation.backend, [recommendation.backend]))

        # 前端相关查询
        if recommendation.frontend:
            frontend_map = {
                "react": ["React", "React components", "React patterns"],
                "vue": ["Vue.js", "Vue components", "Vue patterns"],
                "angular": ["Angular", "Angular components", "Angular patterns"],
                "next_js": ["Next.js", "React SSR", "Next.js patterns"]
            }
            queries.extend(frontend_map.get(recommendation.frontend, [recommendation.frontend]))

        # 基于项目复杂度的查询
        if recommendation.complexity == "complex":
            queries.extend(["architecture patterns", "scalability", "microservices"])
        elif recommendation.complexity == "simple":
            queries.extend(["simple patterns", "quick start", "minimal setup"])

        # 基于项目类型的查询
        type_queries = {
            "web_application": ["web development", "full stack"],
            "api_service": ["API design", "REST API", "API patterns"],
            "data_dashboard": ["data visualization", "dashboard design"],
            "mobile_app": ["mobile development", "app patterns"]
        }
        queries.extend(type_queries.get(recommendation.project_type, []))

        return list(set(queries))  # 去重
