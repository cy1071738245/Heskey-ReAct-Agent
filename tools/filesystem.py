import os
import shutil
from typing import Literal

from core.types import BaseTool

FileSystemCommand = Literal[
    "list",
    "list_recursive",
    "read",
    "write",
    "append",
    "delete_file",
    "make_directory",
    "delete_directory"
]

LIST_RECURSIVE_IGNORE_DIRS = ['.git', '__pycache__', 'node_modules', '.vite', 'venv', '.venv', '.pytest_cache']


class FileSystemTool(BaseTool):
    name: str = "filesystem"
    description: str = (
        "Performs file system operations within a sandboxed workspace. "
        "Can read, write, append, delete files and directories, and list contents. "
        "Use 'list' for a single directory, or 'list_recursive' to see the entire file tree."
        "All paths are relative to the project's workspace directory."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "The file system operation to perform.",
                "enum": [
                    "list",
                    "list_recursive",
                    "read",
                    "write",
                    "append",
                    "delete_file",
                    "make_directory",
                    "delete_directory"
                ],
            },
            "path": {
                "type": "string",
                "description": "The relative path to the file or directory. E.g., 'src/main.py' or 'data/'.",
                "default": "."
            },
            "content": {
                "type": "string",
                "description": "The content to write to the file. Only used with the 'write' command.",
            },
        },
        "required": ["command", "path"],
    }

    _work_dir: str

    def __init__(self, work_dir: str = "workspace"):
        """
        Initializes the FileSystemTool.

        Args:
            work_dir: The root directory for all file operations, acting as a sandbox.
                      Defaults to 'workspace'.
        """
        # 确保基础目录存在
        os.makedirs(work_dir, exist_ok=True)
        # 将基础目录转换为绝对路径以进行安全检查
        self._work_dir = os.path.abspath(work_dir)

    def _get_safe_path(self, path: str) -> str:
        """
        Validates and resolves a relative path to ensure it's within the sandboxed base directory.
        Prevents directory traversal attacks (e.g., path='../.../system_file').
        """
        # 将用户提供的相对路径与基础目录合并
        absolute_path = os.path.abspath(os.path.join(self._work_dir, path))

        # 安全核心：检查解析后的绝对路径是否仍然以基础目录开头
        if not absolute_path.startswith(self._work_dir):
            raise PermissionError(f"Path '{path}' is outside the allowed workspace.")

        return absolute_path

    async def run(self, command: FileSystemCommand, path: str, content: str = None) -> str:
        """
        Executes the specified file system command safely.
        """
        try:
            safe_path = self._get_safe_path(path)
        except PermissionError as e:
            return f"Error: {e}"
        except Exception as e:
            return f"Error: Invalid path provided. {e}"

        try:
            if command == "read":
                with open(safe_path, 'r', encoding='utf-8') as f:
                    return f.read()

            elif command == "write":
                if content is None:
                    return "Error: 'content' parameter is required for 'write' command."
                # 确保文件的父目录存在
                os.makedirs(os.path.dirname(safe_path), exist_ok=True)
                with open(safe_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                return f"Successfully wrote {len(content)} characters to '{path}'."

            elif command == "append":
                if content is None:
                    return "Error: 'content' parameter is required for 'append' command."
                # 确保文件的父目录存在
                os.makedirs(os.path.dirname(safe_path), exist_ok=True)
                # 使用 'a' 模式来追加内容
                with open(safe_path, 'a', encoding='utf-8') as f:
                    f.write(content)
                return f"Successfully appended {len(content)} characters to '{path}'."

            elif command == "delete_file":
                if not os.path.exists(safe_path) or not os.path.isfile(safe_path):
                    return f"Error: File '{path}' not found."
                os.remove(safe_path)
                return f"File '{path}' deleted successfully."

            elif command == "list":
                if not os.path.exists(safe_path) or not os.path.isdir(safe_path):
                    return f"Error: Directory '{path}' not found."
                files = os.listdir(safe_path)
                return "\n".join(files) if files else "Directory is empty."

            elif command == "list_recursive":
                # 即使path是"."，_get_safe_path也能正确处理
                safe_path = self._get_safe_path(path)

                if not os.path.exists(safe_path) or not os.path.isdir(safe_path):
                    return f"Error: Directory '{path}' not found."

                file_tree = []
                for root, dirs, files in os.walk(safe_path):
                    # 忽略 .git, __pycache__, node_modules 等常见目录
                    dirs[:] = [d for d in dirs if d not in LIST_RECURSIVE_IGNORE_DIRS]

                    level = root.replace(safe_path, '').count(os.sep)
                    indent = ' ' * 4 * level

                    # 添加目录到树中
                    file_tree.append(f"{indent}{os.path.basename(root)}/")

                    sub_indent = ' ' * 4 * (level + 1)
                    # 添加文件到树中
                    for f in files:
                        file_tree.append(f"{sub_indent}{f}")

                return "\n".join(file_tree)

            elif command == "make_directory":
                os.makedirs(safe_path, exist_ok=True)
                return f"Directory '{path}' created successfully."

            elif command == "delete_directory":
                if not os.path.exists(safe_path) or not os.path.isdir(safe_path):
                    return f"Error: Directory '{path}' not found."

                # 安全检查：禁止删除工作区根目录本身
                if safe_path == self._work_dir:
                    return f"Error: Deleting the entire workspace root is not allowed."

                shutil.rmtree(safe_path)
                return f"Directory '{path}' and all its contents deleted successfully."

            else:
                return f"Error: Unknown command '{command}'."

        except Exception as e:
            return f"An unexpected error occurred during '{command}' on '{path}': {e}"
