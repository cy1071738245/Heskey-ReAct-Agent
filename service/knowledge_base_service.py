import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from prompts.templates import BACKEND_SPECIFICATION_PYTHON, FRONTEND_SPECIFICATION_REACT


class KnowledgeBaseService:
    """
    知识库服务
    """

    _instance = None
    _knowledge_base = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._knowledge_base is None:
            self._load_knowledge_base()

    def _load_knowledge_base(self) -> None:
        """加载knowledge_base.json文件"""
        try:
            kb_path = Path(__file__).parent.parent / "knowledge_base.json"
            with open(kb_path, 'r', encoding='utf-8') as f:
                self._knowledge_base = json.load(f)
            print(f"✅ 知识库加载成功，共 {len(self._knowledge_base)} 条记录")
        except Exception as e:
            print(f"❌ 知识库加载失败: {e}")
            self._knowledge_base = []

    def get_tech_specifications(self, backend_tech: str = None, frontend_tech: str = None) -> Tuple[str, str]:
        """
        获取指定技术栈的规范
        
        Args:
            backend_tech: 后端技术栈名称 (如: fastapi, django, spring_boot, express)
            frontend_tech: 前端技术栈名称 (如: react, vue, angular)
        
        Returns:
            Tuple[backend_spec, frontend_spec]: 后端和前端技术规范
        """
        backend_spec = None  # self._get_tech_spec("backend", backend_tech)
        frontend_spec = None  # self._get_tech_spec("frontend", frontend_tech)

        # 如果没找到，使用默认规范
        if not backend_spec:
            backend_spec = KnowledgeBaseService._get_default_backend_spec()
            print(f"⚠️  未找到 {backend_tech} 后端规范，使用默认Python/FastAPI规范")

        if not frontend_spec:
            frontend_spec = KnowledgeBaseService._get_default_frontend_spec()
            print(f"⚠️  未找到 {frontend_tech} 前端规范，使用默认React规范")

        return backend_spec, frontend_spec

    def _get_tech_spec(self, domain: str, framework: str) -> Optional[str]:
        """
        从知识库中查询特定技术栈的规范
        
        Args:
            domain: 领域 (backend/frontend)
            framework: 框架名称
        
        Returns:
            技术规范字符串，如果未找到返回None
        """
        if not framework or not self._knowledge_base:
            return None

        # 标准化框架名称进行模糊匹配
        framework_lower = framework.lower().replace("_", "").replace("-", "")

        for item in self._knowledge_base:
            metadata = item.get("metadata", {})
            if (metadata.get("category") == "tech_specifications" and
                    metadata.get("domain") == domain):

                # 多种匹配方式
                item_framework = metadata.get("framework", "").lower().replace("_", "").replace("-", "")
                item_language = metadata.get("language", "").lower()

                if (framework_lower in item_framework or
                        item_framework in framework_lower or
                        framework_lower in item_language):
                    print(f"✅ 找到 {domain} 规范: {metadata.get('framework')} ({metadata.get('language')})")
                    return item.get("text", "")

        return None

    @staticmethod
    def _get_default_backend_spec() -> str:
        """
        返回默认的后端技术规范(Python/FastAPI)
        """
        return BACKEND_SPECIFICATION_PYTHON

    @staticmethod
    def _get_default_frontend_spec() -> str:
        """
        返回默认的前端技术规范(React)
        """
        return FRONTEND_SPECIFICATION_REACT

    def list_available_stacks(self) -> Dict[str, List[str]]:
        """列出可用的技术栈"""
        if not self._knowledge_base:
            return {"backend": ["fastapi"], "frontend": ["react"]}

        stacks = {"backend": [], "frontend": []}

        for item in self._knowledge_base:
            metadata = item.get("metadata", {})
            if metadata.get("category") == "tech_specifications":
                domain = metadata.get("domain")
                framework = metadata.get("framework")
                if domain in stacks and framework:
                    stacks[domain].append(framework.lower())

        # 添加默认选项
        if "fastapi" not in stacks["backend"]:
            stacks["backend"].append("fastapi")
        if "react" not in stacks["frontend"]:
            stacks["frontend"].append("react")

        return stacks

    def parse_user_tech_preferences(self, user_request: str) -> Tuple[str, str]:
        """
        从用户请求中解析技术栈偏好
        
        Args:
            user_request: 用户请求文本
        
        Returns:
            Tuple[backend_tech, frontend_tech]: 解析出的技术栈偏好
        """
        request_lower = user_request.lower()

        # 默认技术栈
        backend_tech = "fastapi"
        frontend_tech = "react"

        # 可用技术栈
        available_stacks = self.list_available_stacks()

        # 查找后端技术栈关键词
        for stack in available_stacks["backend"]:
            if stack in request_lower:
                backend_tech = stack
                break

        # 查找前端技术栈关键词
        for stack in available_stacks["frontend"]:
            if stack in request_lower:
                frontend_tech = stack
                break

        # 特殊关键词映射
        keyword_mapping = {
            "django": "django",
            "spring": "spring_boot",
            "springboot": "spring_boot",
            "spring boot": "spring_boot",
            "express": "express",
            "express.js": "express",
            "vue": "vue",
            "vue.js": "vue",
            "angular": "angular",
            "python": "fastapi",  # Python默认映射到FastAPI
            "node": "express",  # Node默认映射到Express
            "nodejs": "express",
            "node.js": "express"
        }

        for keyword, tech in keyword_mapping.items():
            if keyword in request_lower:
                if tech in available_stacks["backend"]:
                    backend_tech = tech
                elif tech in available_stacks["frontend"]:
                    frontend_tech = tech

        return backend_tech, frontend_tech


knowledge_service = KnowledgeBaseService()
