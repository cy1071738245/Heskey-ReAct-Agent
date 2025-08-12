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
    
    让Agent能够创建和管理多种类型的上下文文件：
    - plan: 执行计划
    - requirements: 需求文档  
    - tech_stack: 技术栈文档
    - architecture: 系统架构文档
    - progress: 开发进度
    - issues: 问题记录
    - decisions: 决策记录
    - notes: 临时笔记
    """

    name = "context_files"
    description = "管理项目上下文文件，支持创建、读取、更新多种类型的文档"
    parameters: dict = {
        "type": "object",
        "properties": {
            "operation": {
                "type": "string",
                "description": "操作类型",
                "enum": ["create", "read", "update", "append", "list", "delete"]
            },
            "file_type": {
                "type": "string",
                "description": "文件类型",
                "enum": ["plan", "requirements", "tech_stack", "architecture", "progress", "issues", "decisions",
                         "notes"]
            },
            "content": {
                "type": "string",
                "description": "文件内容（用于create、update、append操作）"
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
