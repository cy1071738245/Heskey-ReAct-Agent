import json
import os
from typing import Dict, Any

from core.types import BaseTool


class MemoryTool(BaseTool):
    """
    记忆工具
    
    使用文件存储和关键词匹配搜索
    """

    name = "memory"
    description = "记忆工具，支持保存和搜索知识片段"
    parameters = {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "命令类型: save, search, list_categories, delete",
                "enum": ["save", "search", "list_categories", "delete"]
            },
            "content": {
                "type": "string",
                "description": "知识内容 (用于save命令)"
            },
            "category": {
                "type": "string",
                "description": "知识分类 (用于save和search命令)"
            },
            "title": {
                "type": "string",
                "description": "知识标题 (用于save和delete命令)"
            },
            "query": {
                "type": "string",
                "description": "搜索查询 (用于search命令)"
            },
            "limit": {
                "type": "integer",
                "description": "搜索结果限制 (用于search命令，默认5)"
            }
        },
        "required": ["command"]
    }

    def __init__(self, memory_dir: str = "memory"):
        """
        初始化记忆工具
        
        Args:
            memory_dir: 记忆文件存储目录
        """
        self.memory_dir = memory_dir
        self.memory_file = os.path.join(memory_dir, "knowledge.json")
        self._ensure_memory_dir()

    def _ensure_memory_dir(self):
        """确保记忆目录存在"""
        if not os.path.exists(self.memory_dir):
            os.makedirs(self.memory_dir)

        # 如果记忆文件不存在，创建一个空的
        if not os.path.exists(self.memory_file):
            self._save_memory_data({})

    def _load_memory_data(self) -> Dict[str, Any]:
        """加载记忆数据"""
        try:
            with open(self.memory_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def _save_memory_data(self, data: Dict[str, Any]):
        """保存记忆数据"""
        with open(self.memory_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    async def run(self, command: str, **kwargs) -> str:
        """
        执行记忆工具命令
        
        支持的命令：
        - save: 保存知识片段
        - search: 搜索知识片段  
        - list_categories: 列出所有分类
        - delete: 删除知识片段
        
        Args:
            command: 命令类型
            **kwargs: 命令参数
            
        Returns:
            执行结果
        """
        if command == "save":
            return await self._save_knowledge(
                content=kwargs.get("content", ""),
                category=kwargs.get("category", "general"),
                title=kwargs.get("title", "")
            )
        elif command == "search":
            return await self._search_knowledge(
                query=kwargs.get("query", ""),
                category=kwargs.get("category", None),
                limit=kwargs.get("limit", 5)
            )
        elif command == "list_categories":
            return await self._list_categories()
        elif command == "delete":
            return await self._delete_knowledge(
                title=kwargs.get("title", ""),
                category=kwargs.get("category", "")
            )
        else:
            return f"未知命令: {command}. 支持的命令: save, search, list_categories, delete"

    async def _save_knowledge(self, content: str, category: str, title: str) -> str:
        """保存知识片段"""
        if not content.strip():
            return "错误：内容不能为空"

        if not title.strip():
            title = content[:50] + "..." if len(content) > 50 else content

        data = self._load_memory_data()

        if category not in data:
            data[category] = {}

        data[category][title] = {
            "content": content,
            "title": title,
            "category": category
        }

        self._save_memory_data(data)
        return f"已保存知识片段 '{title}' 到分类 '{category}'"

    async def _search_knowledge(self, query: str, category: str = None, limit: int = 5) -> str:
        """搜索知识片段"""
        if not query.strip():
            return "错误：搜索查询不能为空"

        data = self._load_memory_data()
        results = []

        # 简单的关键词匹配搜索
        query_lower = query.lower()

        for cat_name, items in data.items():
            if category and cat_name != category:
                continue

            for title, item in items.items():
                content = item.get("content", "").lower()
                title_lower = title.lower()

                if query_lower in content or query_lower in title_lower:
                    results.append({
                        "title": title,
                        "category": cat_name,
                        "content": item.get("content", "")[:200] + "..." if len(
                            item.get("content", "")) > 200 else item.get("content", "")
                    })

        if not results:
            return f"未找到与 '{query}' 相关的知识片段"

        # 限制结果数量
        results = results[:limit]

        result_text = f"找到 {len(results)} 个相关知识片段:\n\n"
        for i, item in enumerate(results, 1):
            result_text += f"{i}. 【{item['category']}】{item['title']}\n"
            result_text += f"   {item['content']}\n\n"

        return result_text

    async def _list_categories(self) -> str:
        """列出所有分类"""
        data = self._load_memory_data()

        if not data:
            return "暂无保存的知识分类"

        result = "知识分类列表:\n\n"
        for category, items in data.items():
            result += f"📁 {category} ({len(items)} 个项目)\n"

        return result

    async def _delete_knowledge(self, title: str, category: str) -> str:
        """删除知识片段"""
        if not title.strip() or not category.strip():
            return "错误：标题和分类都不能为空"

        data = self._load_memory_data()

        if category not in data:
            return f"分类 '{category}' 不存在"

        if title not in data[category]:
            return f"在分类 '{category}' 中未找到标题为 '{title}' 的知识片段"

        del data[category][title]

        # 如果分类为空，删除分类
        if not data[category]:
            del data[category]

        self._save_memory_data(data)
        return f"已删除知识片段 '{title}' (分类: {category})"
