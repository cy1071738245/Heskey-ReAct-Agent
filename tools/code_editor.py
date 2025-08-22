import os
import re
from abc import ABC, abstractmethod
from difflib import SequenceMatcher
from typing import Literal, List, Optional, Dict, Any, Tuple

from core.types import BaseTool

# 定义工具支持的所有动作
EditAction = Literal["read", "write", "insert", "append", "replace", "delete"]

# 定义参数的JSON Schema
CODE_EDITOR_PARAMETERS = {
    "type": "object",
    "properties": {
        "action": {
            "type": "string",
            "description": "The primary editing action to perform. 'write' creates or overwrites the entire file.",
            "enum": ["read", "write", "insert", "append", "replace", "delete"],
        },
        "path": {
            "type": "string",
            "description": "The relative path to the file within the workspace. Example: 'src/main.py'",
        },
        "content": {
            "type": "string",
            "description": "The new code or text content. Required for 'write', 'insert', 'append', and 'replace' actions. "
                           "Can be multi-line. For 'write', this becomes the entire file content.",
        },
        "locator": {
            "type": "object",
            "description": "Specifies WHERE to perform insert/replace/delete actions. Choose 'line_number' for precise "
                           "line-based editing, 'search_text' for exact matching, or 'fuzzy_text' for flexible matching.",
            "properties": {
                "by": {
                    "type": "string",
                    "description": "The location method: 'line_number', 'search_text', or 'fuzzy_text'.",
                    "enum": ["line_number", "search_text", "fuzzy_text"],
                },
                "text": {
                    "type": "string",
                    "description": "Text to search for. For 'search_text': exact match required. "
                                   "For 'fuzzy_text': flexible matching ignores minor whitespace differences. "
                                   "Example: 'def process_data():' or 'class UserModel:'",
                },
                "start_line": {
                    "type": "integer",
                    "description": "Starting line number (1-indexed) when using 'line_number' locator. Example: 15",
                },
                "end_line": {
                    "type": "integer",
                    "description": "Ending line number (1-indexed, inclusive) for range operations. "
                                   "If omitted, defaults to start_line for single-line operations. Example: 20",
                },
            },
            "required": ["by"],
            # 添加条件必需字段的说明
            "oneOf": [
                {
                    "properties": {
                        "by": {"const": "line_number"},
                        "start_line": {"type": "integer"}
                    },
                    "required": ["by", "start_line"]
                },
                {
                    "properties": {
                        "by": {"const": "search_text"},
                        "text": {"type": "string"}
                    },
                    "required": ["by", "text"]
                },
                {
                    "properties": {
                        "by": {"const": "fuzzy_text"},
                        "text": {"type": "string"}
                    },
                    "required": ["by", "text"]
                }
            ]
        },
    },
    "required": ["action", "path"],
}


class CodeEditorTool(BaseTool):
    name: str = "code_editor"
    description: str = (
        "A powerful and precise tool for reading, writing, and editing files and code. "
        "\n\nSupported actions:"
        "\n• 'read': Read entire file content"
        "\n• 'write': Create new file or completely overwrite existing file"
        "\n• 'insert': Insert content at specific location"
        "\n• 'append': Add content to end of file"
        "\n• 'replace': Replace content at specific location"
        "\n• 'delete': Remove content at specific location"
        "\n\nFor precise editing (insert/replace/delete), use the 'locator' parameter:"
        "\n• 'line_number': Use when you know exact line numbers"
        "\n• 'search_text': Exact text matching (requires perfect match)"
        "\n• 'fuzzy_text': Smart text matching (ignores minor whitespace differences) - RECOMMENDED for most cases"
        "\n\nThe 'fuzzy_text' locator is especially useful for finding functions, classes, or code patterns "
        "without worrying about exact spacing or indentation."
    )
    parameters: dict = CODE_EDITOR_PARAMETERS

    _work_dir: str

    def __init__(self, work_dir: str = "workspace"):
        os.makedirs(work_dir, exist_ok=True)
        self._work_dir = os.path.abspath(work_dir)

    def _get_safe_path(self, path: str) -> str:
        """Ensures the path is within the sandboxed workspace."""
        absolute_path = os.path.abspath(os.path.join(self._work_dir, path))
        if not absolute_path.startswith(self._work_dir):
            raise PermissionError(f"Path '{path}' is outside the allowed workspace.")
        return absolute_path

    def _read_lines(self, path: str) -> Optional[List[str]]:
        """Reads a file and returns its lines, or None if it doesn't exist."""
        if not os.path.exists(path):
            return None
        with open(path, 'r', encoding='utf-8') as f:
            return f.readlines()

    def _write_lines(self, path: str, lines: List[str]):
        """Writes lines to a file, creating parent directories if needed."""
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.writelines(lines)

    async def run(
            self,
            action: EditAction,
            path: str,
            content: Optional[str] = None,
            locator: Optional[Dict[str, Any]] = None
    ) -> str:
        try:
            safe_path = self._get_safe_path(path)

            # 创建操作实例
            action_instance = ActionFactory.create_action(action)

            # 处理不需要定位的操作
            if action in ["read", "write", "append"]:
                lines = self._read_lines(safe_path) if action != "write" else None

                # 对于read操作，检查文件是否存在
                if action == "read" and lines is None:
                    return f"Error: File '{path}' does not exist."

                # 对于append操作，检查文件是否存在
                if action == "append" and lines is None:
                    return f"Error: File '{path}' does not exist. You may need to 'write' it first."

                return action_instance.execute(safe_path, lines, content, None)

            # 处理需要定位的操作
            if action in ["insert", "replace", "delete"]:
                if locator is None:
                    return f"Error: 'locator' parameter is required for the '{action}' action."

                # 读取文件内容用于定位
                lines = self._read_lines(safe_path)
                if lines is None:
                    return f"Error: File '{path}' does not exist. You may need to 'write' it first."

                # 创建定位器实例并执行定位
                locator_by = locator.get("by")
                if locator_by is None:
                    return "Error: 'locator.by' parameter is required."

                locator_instance = LocatorFactory.create_locator(locator_by)
                location = locator_instance.locate(lines, locator)

                # 执行操作
                return action_instance.execute(safe_path, lines, content, location)

        except ValueError as e:
            return f"Error: {e}"
        except PermissionError as e:
            return f"Error: {e}"
        except Exception as e:
            return f"An unexpected error occurred in CodeEditorTool: {e}"


class BaseLocator(ABC):
    """定位器抽象基类"""

    @abstractmethod
    def locate(self, lines: List[str], locator_params: Dict[str, Any]) -> Tuple[int, int]:
        """
        定位文件中的位置
        返回: (start_index, end_index) 行索引（0-based）
        """
        pass


class BaseAction(ABC):
    """操作抽象基类"""

    @abstractmethod
    def execute(self, file_path: str, lines: Optional[List[str]], content: Optional[str],
                location: Optional[Tuple[int, int]] = None) -> str:
        """
        执行具体的文件操作
        Args:
            file_path: 文件路径
            lines: 文件行列表（对于读操作可能为None）
            content: 操作内容
            location: 定位结果 (start_index, end_index)
        Returns:
            操作结果消息
        """
        pass


class LineNumberLocator(BaseLocator):
    """基于行号的定位器"""

    def locate(self, lines: List[str], locator_params: Dict[str, Any]) -> Tuple[int, int]:
        start_line = locator_params.get("start_line")
        if start_line is None:
            raise ValueError("'locator.start_line' is required for line_number locator.")

        end_line = locator_params.get("end_line", start_line)
        start_index, end_index = start_line - 1, end_line

        if not (0 <= start_index <= len(lines) and start_index <= end_index <= len(lines)):
            raise ValueError(f"Line range {start_line}-{end_line} is out of bounds for file with {len(lines)} lines.")

        return start_index, end_index


class SearchTextLocator(BaseLocator):
    """基于精确文本搜索的定位器"""

    def locate(self, lines: List[str], locator_params: Dict[str, Any]) -> Tuple[int, int]:
        text_to_find = locator_params.get("text")
        if text_to_find is None:
            raise ValueError("'locator.text' is required for search_text locator.")

        file_content_str = "".join(lines)
        start_char_index = file_content_str.find(text_to_find)
        if start_char_index == -1:
            raise ValueError(f"Could not find the locator text. Please ensure the text is an exact match, "
                             f"including whitespace and newlines.")

        # 正确计算字符索引对应的行索引
        start_index = file_content_str[:start_char_index].count('\n')

        # 计算结束行索引：如果搜索文本包含换行符，需要加上换行符数量
        text_newline_count = text_to_find.count('\n')
        if text_newline_count > 0:
            # 多行文本：结束索引是开始行索引 + 文本中的换行符数量 + 1
            end_index = start_index + text_newline_count + 1
        else:
            # 单行文本：结束索引是开始行索引 + 1
            end_index = start_index + 1

        return start_index, end_index


class FuzzyTextLocator(BaseLocator):
    """基于模糊文本搜索的定位器"""

    def __init__(self):
        self.threshold = 0.7

    def locate(self, lines: List[str], locator_params: Dict[str, Any]) -> Tuple[int, int]:
        text_to_find = locator_params.get("text")
        if text_to_find is None:
            raise ValueError("'locator.text' is required for fuzzy_text locator.")

        file_content_str = "".join(lines)
        start_char_index, end_char_index, match_ratio = self._fuzzy_find_best_match(
            file_content_str, text_to_find, threshold=self.threshold
        )

        if start_char_index == -1:
            raise ValueError(f"Could not find a fuzzy match for '{text_to_find}'. Best match ratio: {match_ratio: .2%}")

        # 将字符索引转换为行索引
        start_index = file_content_str[:start_char_index].count('\n')
        end_index = file_content_str[:end_char_index].count('\n') + 1
        return start_index, end_index

    def _normalize_whitespace(self, text: str) -> str:
        """规范化文本中的空白字符，用于模糊匹配"""
        lines = [line.strip() for line in text.split('\n')]
        normalized_lines = []
        for line in lines:
            normalized_line = re.sub(r'\s+', ' ', line)
            normalized_lines.append(normalized_line)
        return '\n'.join(normalized_lines)

    def _fuzzy_find_best_match(self, file_content: str, target_text: str, threshold: float = 0.7) -> Tuple[
        int, int, float]:
        """在文件内容中找到与目标文本最匹配的位置"""
        normalized_target = self._normalize_whitespace(target_text)
        file_lines = file_content.split('\n')

        best_match_ratio = 0
        best_start_char = -1
        best_end_char = -1

        # 尝试单行匹配
        for i, line in enumerate(file_lines):
            normalized_line = self._normalize_whitespace(line)
            matcher = SequenceMatcher(None, normalized_line, normalized_target)
            ratio = matcher.ratio()

            if ratio > best_match_ratio and ratio >= threshold:
                best_match_ratio = ratio
                char_pos = sum(len(file_lines[j]) + 1 for j in range(i))
                best_start_char = char_pos
                best_end_char = char_pos + len(line)

        # 如果单行匹配不够好，尝试多行匹配
        if best_match_ratio < 0.9 and '\n' in normalized_target:
            target_lines = normalized_target.split('\n')
            target_line_count = len(target_lines)

            for i in range(len(file_lines) - target_line_count + 1):
                candidate_lines = file_lines[i:i + target_line_count]
                normalized_candidate = self._normalize_whitespace('\n'.join(candidate_lines))

                matcher = SequenceMatcher(None, normalized_candidate, normalized_target)
                ratio = matcher.ratio()

                if ratio > best_match_ratio and ratio >= threshold:
                    best_match_ratio = ratio
                    char_pos = sum(len(file_lines[j]) + 1 for j in range(i))
                    end_char_pos = sum(len(file_lines[j]) + 1 for j in range(i + target_line_count))
                    best_start_char = char_pos
                    best_end_char = end_char_pos - 1

        return best_start_char, best_end_char, best_match_ratio


class ReadAction(BaseAction):
    """读取文件操作"""

    def execute(self, file_path: str, lines: Optional[List[str]], content: Optional[str],
                location: Optional[Tuple[int, int]] = None) -> str:
        if lines is None:
            return f"Error: File '{file_path}' does not exist."
        return "".join(lines)


class WriteAction(BaseAction):
    """写入文件操作"""

    def execute(self, file_path: str, lines: Optional[List[str]], content: Optional[str],
                location: Optional[Tuple[int, int]] = None) -> str:
        if content is None:
            return "Error: 'content' is required for the 'write' action."

        # 规范化内容：确保每行结尾有换行符，但不重复添加
        content_lines = content.split('\n')
        if content_lines and content_lines[-1] == '':  # 如果最后是空字符串，说明原来就以\n结尾
            normalized_lines = [line + '\n' for line in content_lines[:-1]]
        else:  # 否则需要为每行添加换行符
            normalized_lines = [line + '\n' for line in content_lines]

        # 确保目录存在
        dir_path = os.path.dirname(file_path)
        if dir_path:  # 只有当目录路径不为空时才创建
            os.makedirs(dir_path, exist_ok=True)

        with open(file_path, 'w', encoding='utf-8') as f:
            f.writelines(normalized_lines)
        return f"File written successfully."


class AppendAction(BaseAction):
    """追加文件操作"""

    def execute(self, file_path: str, lines: Optional[List[str]], content: Optional[str],
                location: Optional[Tuple[int, int]] = None) -> str:
        if content is None:
            return "Error: 'content' is required for the 'append' action."
        lines.extend([line + '\n' for line in content.split('\n')])

        # 确保目录存在
        dir_path = os.path.dirname(file_path)
        if dir_path:
            os.makedirs(dir_path, exist_ok=True)

        with open(file_path, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        return f"Content appended successfully."


class InsertAction(BaseAction):
    """插入文件操作"""

    def execute(self, file_path: str, lines: Optional[List[str]], content: Optional[str],
                location: Optional[Tuple[int, int]] = None) -> str:
        if content is None:
            return "Error: 'content' is required for 'insert'."
        lines[location[0]:location[0]] = [line + '\n' for line in (content or "").split('\n')]

        # 确保目录存在
        dir_path = os.path.dirname(file_path)
        if dir_path:
            os.makedirs(dir_path, exist_ok=True)

        with open(file_path, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        return f"Content inserted successfully before line {location[0] + 1}."


class ReplaceAction(BaseAction):
    """替换文件操作"""

    def execute(self, file_path: str, lines: Optional[List[str]], content: Optional[str],
                location: Optional[Tuple[int, int]] = None) -> str:
        if content is None:
            return "Error: 'content' is required for 'replace'."
        lines[location[0]:location[1]] = [line + '\n' for line in (content or "").split('\n')]

        # 确保目录存在
        dir_path = os.path.dirname(file_path)
        if dir_path:
            os.makedirs(dir_path, exist_ok=True)

        with open(file_path, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        return "Content replaced successfully."


class DeleteAction(BaseAction):
    """删除文件操作"""

    def execute(self, file_path: str, lines: Optional[List[str]], content: Optional[str],
                location: Optional[Tuple[int, int]] = None) -> str:
        del lines[location[0]:location[1]]

        # 确保目录存在
        dir_path = os.path.dirname(file_path)
        if dir_path:
            os.makedirs(dir_path, exist_ok=True)

        with open(file_path, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        return "Content deleted successfully."


# ====================== 工厂类 ======================

class ActionFactory:
    """根据action类型创建相应的操作实例"""

    @staticmethod
    def create_action(action: EditAction) -> BaseAction:
        if action == "read":
            return ReadAction()
        elif action == "write":
            return WriteAction()
        elif action == "append":
            return AppendAction()
        elif action == "insert":
            return InsertAction()
        elif action == "replace":
            return ReplaceAction()
        elif action == "delete":
            return DeleteAction()
        else:
            raise ValueError(f"Unknown action type: {action}")


class LocatorFactory:
    """根据locator类型创建相应的定位器实例"""

    @staticmethod
    def create_locator(locator_by: str) -> BaseLocator:
        if locator_by == "line_number":
            return LineNumberLocator()
        elif locator_by == "search_text":
            return SearchTextLocator()
        elif locator_by == "fuzzy_text":
            return FuzzyTextLocator()
        else:
            raise ValueError(f"Unknown locator method: {locator_by}")
