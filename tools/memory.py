from typing import Any

from core.types import BaseTool
from core.vector_store import VectorStoreInterface, VectorDocument, VectorStoreFactory


class MemoryTool(BaseTool):
    """
    向量化长期记忆工具
    使用抽象的向量数据库接口，支持多种向量数据库后端
    """
    name: str = "memory"
    description: str = (
        "Advanced long-term memory management with vector search capabilities. "
        "Use 'save' to store knowledge with automatic vectorization "
        "and 'search' to retrieve semantically relevant information. "
        "Also supports 'add_knowledge' for bulk knowledge import and 'list_categories' for memory organization."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "Memory operation to perform",
                "enum": ["save", "search", "add_knowledge", "list_categories", "delete"]
            },
            "query": {
                "type": "string",
                "description": "Search query for retrieving memories (required for 'search')"
            },
            "text": {
                "type": "string",
                "description": "Text to save as memory (required for 'save')"
            },
            "category": {
                "type": "string",
                "description": "Category/tag for the memory (optional for 'save')",
                "default": "general"
            },
            "knowledge_type": {
                "type": "string",
                "description": "Type of knowledge for bulk import (e.g., 'api_patterns', 'debugging_tips')",
                "enum": ["api_patterns", "debugging_tips", "tech_specs", "best_practices"]
            },
            "memory_id": {
                "type": "string",
                "description": "Memory ID for deletion (required for 'delete')"
            },
            "limit": {
                "type": "integer",
                "description": "Maximum number of search results to return (default: 3)",
                "default": 3
            }
        },
        "required": ["command"]
    }

    def __init__(self, vector_store: VectorStoreInterface = None, store_type: str = "simple_file"):
        """
        初始化记忆工具
        
        Args:
            vector_store: 向量存储实例，如果为None则自动创建
            store_type: 向量存储类型（用于自动创建）
        """
        if vector_store is None:
            self.vector_store = VectorStoreFactory.create_store(store_type)
        else:
            self.vector_store = vector_store

        self._golden_knowledge_initialized = False

    async def _ensure_golden_knowledge(self):
        """确保黄金知识已初始化（延迟初始化）"""
        if self._golden_knowledge_initialized:
            return

        try:
            # 检查是否已经初始化过
            search_result = await self.vector_store.search("fastapi", k=1, filter_dict={"type": "tech_specs"})
            if not search_result:
                await self._init_golden_knowledge()
            self._golden_knowledge_initialized = True
        except Exception as e:
            print(f"Warning: Failed to ensure golden knowledge: {e}")
            self._golden_knowledge_initialized = True  # 避免重复尝试

    async def _init_golden_knowledge(self):
        """预装一些有用的编程知识"""
        golden_knowledge = [
            {
                "id": "fastapi_basic_pattern",
                "text": "FastAPI basic pattern: from fastapi import FastAPI; app = FastAPI(); @app.get('/path'); def endpoint(): return {'result': 'data'}; Use uvicorn for running: uvicorn main:app --reload",
                "category": "api_patterns",
                "metadata": {"type": "tech_specs", "framework": "fastapi"}
            },
            {
                "id": "react_component_pattern",
                "text": "React component pattern: function Component() { const [state, setState] = useState(initial); useEffect(() => { /* side effects */ }, [dependencies]); return <div>{content}</div>; }",
                "category": "api_patterns",
                "metadata": {"type": "tech_specs", "framework": "react"}
            },
            {
                "id": "debugging_strategy",
                "text": "Debugging strategy: 1) Read error messages carefully 2) Check logs and console output 3) Add print statements or console.log 4) Use debugger/breakpoints 5) Test in isolation 6) Review recent changes",
                "category": "debugging_tips",
                "metadata": {"type": "best_practices", "skill": "debugging"}
            },
            {
                "id": "api_error_handling",
                "text": "API error handling best practices: Use try-catch blocks, return proper HTTP status codes (400 for client errors, 500 for server errors), provide clear error messages, log errors for debugging",
                "category": "best_practices",
                "metadata": {"type": "best_practices", "domain": "api_design"}
            }
        ]

        # 转换为VectorDocument并添加
        docs = []
        for knowledge in golden_knowledge:
            doc = VectorDocument(
                id=knowledge["id"],
                text=knowledge["text"],
                metadata={
                    "category": knowledge["category"],
                    **knowledge["metadata"]
                }
            )
            docs.append(doc)

        await self.vector_store.add_documents(docs)

    async def run(self, command: str, **kwargs: Any) -> str:
        """执行记忆操作"""
        # 确保黄金知识已初始化
        await self._ensure_golden_knowledge()

        if command == "save":
            return await self._save_memory(**kwargs)
        elif command == "search":
            return await self._search_memories(**kwargs)
        elif command == "add_knowledge":
            return await self._add_knowledge(**kwargs)
        elif command == "list_categories":
            return await self._list_categories(**kwargs)
        elif command == "delete":
            return await self._delete_memory(**kwargs)
        else:
            return f"Error: Unknown command '{command}'"

    async def _save_memory(self, text: str = None, category: str = "general", **kwargs) -> str:
        """保存记忆"""
        if not text:
            return "Error: 'text' is required for save operation"

        # 生成唯一ID
        import hashlib
        memory_id = hashlib.md5(f"{text}_{category}_{self._get_timestamp()}".encode()).hexdigest()[:8]

        doc = VectorDocument(
            id=memory_id,
            text=text,
            metadata={
                "category": category,
                "timestamp": self._get_timestamp(),
                "type": "user_memory"
            }
        )

        success = await self.vector_store.add_documents([doc])
        return "Memory saved." if success else "Error: Failed to save memory"

    async def _search_memories(self, query: str = None, limit: int = 3, **kwargs) -> str:
        """搜索记忆（向量化搜索）"""
        if not query:
            return "Error: 'query' is required for search operation"

        results = await self.vector_store.search(query, k=limit)

        if not results:
            return f"No relevant memories found for: '{query}'"

        # 格式化结果
        formatted_results = []
        for doc in results:
            category = doc.metadata.get("category", "unknown")
            text_preview = doc.text[:200] + ("..." if len(doc.text) > 200 else "")
            formatted_results.append(f"[{category}] {text_preview}")

        return f"Found {len(results)} relevant memories:\n" + "\n\n".join(formatted_results)

    async def _add_knowledge(self, knowledge_type: str = None, **kwargs) -> str:
        """批量添加特定类型的知识"""
        if not knowledge_type:
            return "Error: 'knowledge_type' is required for add_knowledge operation"

        # 预定义的知识库
        knowledge_bases = {
            "api_patterns": [
                "RESTful API design: Use proper HTTP methods (GET for read, POST for create, PUT for update, DELETE for remove)",
                "API versioning: Use URL versioning like /api/v1/ or header-based versioning",
                "API pagination: Use limit/offset or cursor-based pagination for large datasets"
            ],
            "debugging_tips": [
                "Network debugging: Check browser dev tools Network tab, verify request/response headers and status codes",
                "Database debugging: Check connection strings, verify table/column names, review query syntax",
                "Frontend debugging: Use browser console, check for JavaScript errors, verify component state updates"
            ],
            "tech_specs": [
                "Python virtual environments: python -m venv venv && source venv/bin/activate (Linux/Mac) or venv\\Scripts\\activate (Windows)",
                "Docker basics: docker build -t name . && docker run -p 8000:8000 name",
                "Git workflow: git add . && git commit -m 'message' && git push origin branch"
            ],
            "best_practices": [
                "Code organization: Separate concerns, use meaningful names, write self-documenting code",
                "Security practices: Validate inputs, sanitize outputs, use HTTPS, never commit secrets",
                "Testing strategy: Write unit tests, integration tests, and end-to-end tests"
            ]
        }

        if knowledge_type not in knowledge_bases:
            return f"Error: Unknown knowledge type '{knowledge_type}'"

        # 添加知识到向量存储
        docs = []
        knowledge_items = knowledge_bases[knowledge_type]

        for i, item in enumerate(knowledge_items):
            doc = VectorDocument(
                id=f"{knowledge_type}_{i}_{self._get_timestamp()}",
                text=item,
                metadata={
                    "category": knowledge_type,
                    "type": "predefined_knowledge",
                    "timestamp": self._get_timestamp()
                }
            )
            docs.append(doc)

        success = await self.vector_store.add_documents(docs)
        return f"Added {len(docs)} {knowledge_type} entries." if success else "Error: Failed to add knowledge"

    async def _list_categories(self, **kwargs) -> str:
        """列出所有记忆类别"""
        # 简单实现：搜索所有文档并提取类别
        all_docs = await self.vector_store.search("", k=100)  # 获取大量文档来统计类别

        categories = set()
        for doc in all_docs:
            category = doc.metadata.get("category", "unknown")
            categories.add(category)

        if not categories:
            return "No memory categories found."

        return f"Available categories: {', '.join(sorted(categories))}"

    async def _delete_memory(self, memory_id: str = None, **kwargs) -> str:
        """删除指定记忆"""
        if not memory_id:
            return "Error: 'memory_id' is required for delete operation"

        success = await self.vector_store.delete_documents([memory_id])
        return "Memory deleted." if success else "Error: Failed to delete memory or memory not found"

    @staticmethod
    def _get_timestamp() -> str:
        """获取当前时间戳"""
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
