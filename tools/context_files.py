"""
ContextFilesTool - 上下文文件操作工具

提供Agent操作上下文文件的接口：
- 创建和管理各种类型的上下文文件
- 支持文件的读写和更新
- 为Agent提供结构化的外部记忆
"""

from core.context_files import ContextFileManager
from core.types import BaseTool


class ContextFilesTool(BaseTool):
    """
    上下文文件操作工具
    
    管理4种核心上下文文件：
    - requirements: 需求分析（对决策至关重要）
    - tech_stack: 技术栈选择（影响所有开发决策）  
    - architecture: 系统架构（指导实现方向）
    - issues: 问题记录（避免重复踩坑）
    """

    name = "context_files"
    description = "Manage project context files: requirements analysis, technology stack, system architecture, problem records"
    parameters: dict = {
        "type": "object",
        "properties": {
            "operation": {
                "type": "string",
                "description": "Operation type",
                "enum": ["create", "read", "update", "append", "list", "delete"]
            },
            "file_type": {
                "type": "string",
                "description": "File types: requirements(Requirements), tech_stack(Technology Stack), architecture(Architecture), issues(Problems)",
                "enum": ["requirements", "tech_stack", "architecture", "issues"]
            },
            "content": {
                "type": "string",
                "description": "File content (for create, update, and append operations)"
            }
        },
        "required": ["operation"]
    }

    def __init__(self, work_dir: str = "workspace"):
        """
        初始化上下文文件工具
        
        Args:
            work_dir: 上下文文件存储目录
        """
        self.file_manager = ContextFileManager(work_dir)

    async def run(self, operation: str, **kwargs) -> str:
        """
        执行上下文文件操作
        
        支持的操作：
        - create: 创建文件
        - read: 读取文件
        - update: 更新文件
        - append: 追加内容
        - list: 列出文件状态
        - delete: 删除文件
        
        Args:
            operation: 操作类型
            **kwargs: 操作参数
            
        Returns:
            操作结果
        """
        if operation == "create":
            return self._create_file(
                file_type=kwargs.get("file_type", ""),
                content=kwargs.get("content", None)
            )
        elif operation == "read":
            return self._read_file(
                file_type=kwargs.get("file_type", "")
            )
        elif operation == "update":
            return self._update_file(
                file_type=kwargs.get("file_type", ""),
                content=kwargs.get("content", "")
            )
        elif operation == "append":
            return self._append_file(
                file_type=kwargs.get("file_type", ""),
                content=kwargs.get("content", "")
            )
        elif operation == "list":
            return self._list_files()
        elif operation == "delete":
            return self._delete_file(
                file_type=kwargs.get("file_type", "")
            )
        else:
            return f"未知操作: {operation}. 支持的操作: create, read, update, append, list, delete"

    def _create_file(self, file_type: str, content: str = None) -> str:
        """创建上下文文件"""
        if not file_type:
            return "错误：file_type 不能为空"
        return self.file_manager.create_file(file_type, content)

    def _read_file(self, file_type: str) -> str:
        """读取上下文文件"""
        if not file_type:
            return "错误：file_type 不能为空"
        return self.file_manager.read_file(file_type)

    def _update_file(self, file_type: str, content: str) -> str:
        """更新上下文文件（覆盖模式）"""
        if not file_type:
            return "错误：file_type 不能为空"
        if not content:
            return "错误：content 不能为空"
        return self.file_manager.update_file(file_type, content, append=False)

    def _append_file(self, file_type: str, content: str) -> str:
        """追加内容到上下文文件"""
        if not file_type:
            return "错误：file_type 不能为空"
        if not content:
            return "错误：content 不能为空"
        return self.file_manager.update_file(file_type, content, append=True)

    def _list_files(self) -> str:
        """列出所有上下文文件状态"""
        return self.file_manager.list_files()

    def _delete_file(self, file_type: str) -> str:
        """删除上下文文件"""
        if not file_type:
            return "错误：file_type 不能为空"
        return self.file_manager.delete_file(file_type)
