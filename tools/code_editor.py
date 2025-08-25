import os
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Literal, List, Optional, Dict, Any, Tuple

from core.types import BaseTool

# 定义工具支持的所有动作
EditAction = Literal["read", "write", "insert", "append", "replace", "delete", "apply_patch"]

# 定义参数的JSON Schema
CODE_EDITOR_PARAMETERS = {
    "type": "object",
    "properties": {
        "action": {
            "type": "string",
            "description": "The primary editing action to perform. 'write' creates or overwrites the entire file. 'apply_patch' applies a unified diff patch transactionally.",
            "enum": ["read", "write", "insert", "append", "replace", "delete", "apply_patch"],
        },
        "path": {
            "type": "string",
            "description": "The relative path to the file within the workspace. Example: 'src/main.py'",
        },
        "content": {
            "type": "string",
            "description": "The new code or text content. Required for 'write', 'insert', 'append', 'replace', and 'apply_patch' actions. "
                           "Can be multi-line. For 'write', this becomes the entire file content. "
                           "For 'apply_patch', this should be a unified diff format patch string.",
        },
        "patch": {
            "type": "string",
            "description": "Unified diff format patch string for 'apply_patch' action. Alternative to using 'content' parameter. "
                           "Format: --- a/file.py\\n+++ b/file.py\\n@@ -1,3 +1,3 @@\\n context\\n-old line\\n+new line",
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
        "\n• 'apply_patch': Apply unified diff format patch transactionally (all-or-nothing)"
        "\n\nFor precise editing (insert/replace/delete), use the 'locator' parameter:"
        "\n• 'line_number': Use when you know exact line numbers"
        "\n• 'search_text': Exact text matching (requires perfect match)"
        "\n• 'fuzzy_text': Smart text matching (ignores minor whitespace differences) - RECOMMENDED for most cases"
        "\n\nThe 'fuzzy_text' locator is especially useful for finding functions, classes, or code patterns "
        "without worrying about exact spacing or indentation."
        "\n\nThe 'apply_patch' action provides transactional editing: either all changes succeed or none are applied, "
        "preventing files from being left in a partially-modified state."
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
            locator: Optional[Dict[str, Any]] = None,
            patch: Optional[str] = None
    ) -> str:
        try:
            safe_path = self._get_safe_path(path)

            # 处理apply_patch操作（特殊处理，可能涉及多个文件）
            if action == "apply_patch":
                patch_content = patch or content
                if patch_content is None:
                    return "Error: 'patch' or 'content' parameter is required for the 'apply_patch' action."
                # ApplyPatchAction需要work_dir和path验证，所以特殊处理
                action_instance = ApplyPatchAction(self._work_dir)
                return action_instance.execute_with_path_validation(safe_path, patch_content, path)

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


# ====================== 工厂类 ======================

class ActionFactory:
    """根据action类型创建相应的操作实例"""

    @staticmethod
    def create_action(action: EditAction) -> 'BaseAction':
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
    def create_locator(locator_by: str) -> 'BaseLocator':
        if locator_by == "line_number":
            return LineNumberLocator()
        elif locator_by == "search_text":
            return SearchTextLocator()
        elif locator_by == "fuzzy_text":
            return FuzzyTextLocator()
        else:
            raise ValueError(f"Unknown locator method: {locator_by}")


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


class ApplyPatchAction(BaseAction):
    """应用统一差异格式补丁操作"""

    def __init__(self, work_dir: str):
        self.patch_parser = PatchParser()
        self.work_dir = work_dir

    def execute_with_path_validation(self, safe_path: str, patch_content: str, original_path: str) -> str:
        """执行补丁应用并验证路径一致性"""
        try:
            # 解析补丁获取文件列表
            patches = self.patch_parser.parse_patch(patch_content)
            if not patches:
                return "Error: No valid patches found in the provided diff content."

            # 验证路径一致性
            validation_result = self._validate_path_consistency(patches, original_path, safe_path)
            if validation_result:
                return validation_result

            # 创建事务性补丁应用器
            applier = TransactionalPatchApplier(self.work_dir)

            # 应用所有补丁（事务性）
            result = applier.apply_patches(patches)
            return result

        except Exception as e:
            return f"Error applying patch: {str(e)}"

    def _validate_path_consistency(self, patches: List[Any], original_path: str, safe_path: str) -> Optional[str]:
        """验证传入路径与补丁中文件路径的一致性"""
        patch_files = []
        for patch in patches:
            # 获取补丁中的文件路径（优先使用new_file，如果没有则使用old_file）
            file_path = patch.new_file or patch.old_file
            patch_files.append(file_path)

        # 先检查所有文件是否实际存在
        missing_files = []
        for patch_file in patch_files:
            full_path = os.path.join(self.work_dir, patch_file)
            if not os.path.exists(full_path):
                missing_files.append(patch_file)

        if missing_files:
            return (f"Error: The following files referenced in the patch do not exist: {', '.join(missing_files)}. "
                    f"Please ensure all target files exist before applying the patch.")

        # 情况1: 单文件补丁 - 验证path是否指向该文件或其父目录
        if len(patch_files) == 1:
            patch_file = patch_files[0]

            # 如果传入的是目录路径（如"." 或 "./"），总是允许
            if original_path in [".", "./"]:
                # 检查补丁文件是否包含路径分隔符（即在子目录中）
                if '/' in patch_file and not patch_file.startswith('./'):
                    return (f"Info: Patch targets file '{patch_file}' in subdirectory. "
                            f"File will be modified relative to working directory.")
                # 目录路径总是有效的
                return None

            # 如果传入的是具体文件路径，检查是否匹配
            elif (original_path.endswith('.py') or original_path.endswith('.js') or
                  original_path.endswith('.ts') or original_path.endswith('.jsx') or
                  original_path.endswith('.tsx') or '.' in os.path.basename(original_path)):
                # 传入的是文件路径
                expected_file = os.path.basename(original_path)
                actual_file = os.path.basename(patch_file)
                if expected_file != actual_file:
                    return (f"Error: Path mismatch for single file patch. "
                            f"Expected file '{expected_file}' but patch targets '{actual_file}'. "
                            f"Please use path='{patch_file}' or path='.' for this patch.")

        # 情况2: 多文件补丁 - path通常应该是目录
        elif len(patch_files) > 1:
            if original_path not in [".", "./"]:
                file_list = ", ".join(patch_files)
                return (f"Info: Multi-file patch detected targeting {len(patch_files)} files: {file_list}. "
                        f"Using working directory as base path. Consider using path='.' for multi-file patches.")

        return None  # 验证通过

    def execute(self, file_path: str, lines: Optional[List[str]], content: Optional[str],
                location: Optional[Tuple[int, int]] = None) -> str:
        """保持向后兼容的execute方法"""
        if content is None:
            return "Error: 'patch' or 'content' is required for 'apply_patch'."

        try:
            # 解析补丁
            patches = self.patch_parser.parse_patch(content)
            if not patches:
                return "Error: No valid patches found in the provided diff content."

            # 创建事务性补丁应用器
            applier = TransactionalPatchApplier(self.work_dir)

            # 应用所有补丁（事务性）
            result = applier.apply_patches(patches)
            return result

        except Exception as e:
            return f"Error applying patch: {str(e)}"


# ====================== 补丁相关类 ======================

@dataclass
class PatchHunk:
    """补丁块的数据结构"""
    old_start: int  # 原文件起始行号
    old_count: int  # 原文件行数
    new_start: int  # 新文件起始行号
    new_count: int  # 新文件行数
    lines: List[Tuple[str, str]]  # (操作类型, 行内容) 列表，操作类型: ' ', '-', '+'


@dataclass
class FilePatch:
    """单个文件的补丁信息"""
    old_file: str
    new_file: str
    hunks: List[PatchHunk]


class PatchParser:
    """统一差异格式补丁解析器"""

    def parse_patch(self, patch_content: str) -> List[FilePatch]:
        """解析补丁内容，返回FilePatch列表"""
        lines = patch_content.strip().split('\n')
        patches = []
        current_patch = None
        current_hunk = None

        i = 0
        while i < len(lines):
            line = lines[i]

            # 解析文件头
            if line.startswith('--- '):
                if current_patch:
                    patches.append(current_patch)

                old_file = self._parse_file_path(line[4:])
                new_file = None

                # 查找对应的+++ 行
                if i + 1 < len(lines) and lines[i + 1].startswith('+++ '):
                    new_file = self._parse_file_path(lines[i + 1][4:])
                    i += 1

                current_patch = FilePatch(old_file, new_file, [])
                current_hunk = None

            # 解析差异块头
            elif line.startswith('@@'):
                if current_patch is None:
                    raise ValueError("Found hunk header without file header")

                hunk_info = self._parse_hunk_header(line)
                current_hunk = PatchHunk(**hunk_info, lines=[])
                current_patch.hunks.append(current_hunk)

            # 解析差异行
            elif current_hunk is not None and (line.startswith(' ') or line.startswith('-') or line.startswith('+')):
                op = line[0]
                content = line[1:] if len(line) > 1 else ''
                current_hunk.lines.append((op, content))

            i += 1

        # 添加最后一个补丁
        if current_patch:
            patches.append(current_patch)

        return patches

    def _parse_file_path(self, file_line: str) -> str:
        """解析文件路径，去掉a/或b/前缀"""
        file_line = file_line.strip()
        if file_line.startswith('a/') or file_line.startswith('b/'):
            return file_line[2:]
        return file_line

    def _parse_hunk_header(self, header_line: str) -> Dict[str, int]:
        """解析差异块头，返回起始行号和行数信息"""
        # 格式：@@ -old_start,old_count +new_start,new_count @@
        match = re.match(r'@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', header_line)
        if not match:
            raise ValueError(f"Invalid hunk header: {header_line}")

        old_start = int(match.group(1))
        old_count = int(match.group(2)) if match.group(2) else 1
        new_start = int(match.group(3))
        new_count = int(match.group(4)) if match.group(4) else 1

        return {
            'old_start': old_start,
            'old_count': old_count,
            'new_start': new_start,
            'new_count': new_count
        }


class TransactionalPatchApplier:
    """事务性补丁应用器"""

    def __init__(self, work_dir: str):
        self.work_dir = work_dir
        self.backups = {}  # 文件路径 -> 原始内容的备份

    def apply_patches(self, patches: List[FilePatch]) -> str:
        """事务性地应用所有补丁"""
        try:
            # 第一阶段：验证所有补丁都可以应用
            self._validate_all_patches(patches)

            # 第二阶段：实际应用所有补丁
            applied_files = []
            for patch in patches:
                file_path = os.path.join(self.work_dir, patch.new_file or patch.old_file)
                self._apply_single_file_patch(patch, file_path)
                applied_files.append(patch.new_file or patch.old_file)

            files_count = len(applied_files)
            hunks_count = sum(len(patch.hunks) for patch in patches)

            return (f"✅ Patch applied successfully! "
                    f"Modified {files_count} file{'s' if files_count != 1 else ''} "
                    f"with {hunks_count} hunk{'s' if hunks_count != 1 else ''}.\n"
                    f"Files: {', '.join(applied_files)}")

        except Exception as e:
            # 如果出错，回滚所有更改
            self._rollback_changes()
            raise e

    def _validate_all_patches(self, patches: List[FilePatch]):
        """验证所有补丁都可以成功应用"""
        for patch in patches:
            file_path = os.path.join(self.work_dir, patch.new_file or patch.old_file)

            # 检查文件是否存在
            if not os.path.exists(file_path):
                raise ValueError(f"File does not exist: {patch.new_file or patch.old_file}")

            # 读取并备份文件内容
            with open(file_path, 'r', encoding='utf-8') as f:
                original_lines = f.readlines()

            self.backups[file_path] = original_lines[:]

            # 验证每个差异块
            for hunk in patch.hunks:
                self._validate_hunk(original_lines, hunk, file_path)

    def _validate_hunk(self, file_lines: List[str], hunk: PatchHunk, file_path: str):
        """验证单个差异块可以应用"""
        # 检查起始位置是否有效
        start_idx = hunk.old_start - 1  # 转换为0-based索引
        if start_idx < 0 or start_idx > len(file_lines):
            raise ValueError(f"Invalid hunk start position {hunk.old_start} in {file_path}")

        # 验证上下文和删除行是否匹配
        file_idx = start_idx
        for op, expected_content in hunk.lines:
            if op == ' ' or op == '-':  # 上下文行或要删除的行
                if file_idx >= len(file_lines):
                    raise ValueError(f"Hunk extends beyond file end in {file_path}")

                actual_content = file_lines[file_idx].rstrip('\n')
                if actual_content != expected_content:
                    raise ValueError(
                        f"Line mismatch in {file_path} at line {file_idx + 1}: "
                        f"expected '{expected_content}', got '{actual_content}'"
                    )

                if op == '-' or op == ' ':
                    file_idx += 1

    def _apply_single_file_patch(self, patch: FilePatch, file_path: str):
        """应用单个文件的补丁"""
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        # 按照差异块从后往前应用，避免行号偏移问题
        for hunk in reversed(patch.hunks):
            lines = self._apply_hunk(lines, hunk)

        # 写回文件
        with open(file_path, 'w', encoding='utf-8') as f:
            f.writelines(lines)

    def _apply_hunk(self, file_lines: List[str], hunk: PatchHunk) -> List[str]:
        """应用单个差异块"""
        result_lines = file_lines[:]
        start_idx = hunk.old_start - 1  # 转换为0-based索引

        # 构建新的行内容
        new_lines = []
        old_idx = start_idx

        for op, content in hunk.lines:
            if op == ' ':  # 上下文行，保持不变
                new_lines.append(result_lines[old_idx])
                old_idx += 1
            elif op == '-':  # 删除行，跳过
                old_idx += 1
            elif op == '+':  # 添加行
                new_lines.append(content + '\n')

        # 替换原始行
        end_idx = start_idx + hunk.old_count
        result_lines[start_idx:end_idx] = new_lines

        return result_lines

    def _rollback_changes(self):
        """回滚所有更改"""
        for file_path, original_content in self.backups.items():
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.writelines(original_content)
            except Exception as e:
                print(f"Warning: Failed to rollback {file_path}: {e}")
