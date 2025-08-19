import os
from typing import Literal, List, Optional

from core.types import BaseTool

EditAction = Literal[
    "read",
    "read_lines",
    "create_or_overwrite",
    "insert",
    "append",
    "replace_block",
    "delete_block",
    "replace_line_containing",
    "comment_out_block"
]


class CodeEditorTool(BaseTool):
    name: str = "code_editor"
    description: str = (
        "The primary tool for all file and code manipulation, from simple reads/writes to complex, line-based editing. "
        "Use this for all coding, refactoring, and debugging tasks. "
        "To use it effectively, first decide on your goal (e.g., replace, insert, delete), "
        "then choose the most specific `action` from the available options to accomplish it efficiently."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "description": "The editing action to perform on the file.",
                "enum": [
                    "read",
                    "read_lines",
                    "create_or_overwrite",
                    "insert",
                    "append",
                    "replace_block",
                    "delete_block",
                    "replace_line_containing",
                    "comment_out_block"
                ],
            },
            "path": {
                "type": "string",
                "description": "The relative path to the code file within the workspace.",
            },
            "code_block": {
                "type": "string",
                "description": "The block of code to write, insert, append, or use as replacement.",
            },
            "start_line": {
                "type": "integer",
                "description": "The starting line number for 'insert', 'replace_block', or 'delete_block' actions. "
                               "Lines are 1-indexed.",
            },
            "end_line": {
                "type": "integer",
                "description": "The ending line number for 'replace_block' or 'delete_block' actions. Inclusive.",
            },
            "search_text": {
                "type": "string",
                "description": "A string of text to find the *first* line that needs to be replaced. "
                               "Used with 'replace_line_containing'."
            },
            "replace_with": {
                "type": "string",
                "description": "The new single line of code that will replace the entire line found by 'search_text'."
            }
        },
        "required": ["action", "path"],
    }

    _work_dir: str

    def __init__(self, work_dir: str = "workspace"):
        os.makedirs(work_dir, exist_ok=True)
        self._work_dir = os.path.abspath(work_dir)

    def _get_safe_path(self, path: str) -> str:
        absolute_path = os.path.abspath(os.path.join(self._work_dir, path))
        if not absolute_path.startswith(self._work_dir):
            raise PermissionError(f"Path '{path}' is outside the allowed workspace.")
        return absolute_path

    def _read_lines(self, path: str) -> List[str]:
        if not os.path.exists(path):
            return []
        with open(path, 'r', encoding='utf-8') as f:
            return f.readlines()

    def _write_lines(self, path: str, lines: List[str]):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.writelines(lines)

    def _get_comment_prefix(self, file_path: str) -> str:
        """Determines the appropriate comment prefix based on file extension."""
        ext = os.path.splitext(file_path)[1].lower()
        if ext in ['.py', '.sh', '.rb', '.yml', '.yaml', '.properties']:
            return '# '
        if ext in ['.js', '.jsx', '.ts', 'tsx', '.css', '.scss', '.c', '.cpp', '.java', '.go', '.rs', '.php']:
            return '// '
        # For HTML/XML, block comments are more complex, so we handle it as a special case or simplify.
        # For this tool, we'll simplify and just use a common prefix. A more robust tool could handle block comments.
        return '# '  # Default fallback

    async def run(
            self,
            action: EditAction,
            path: str,
            code_block: Optional[str] = None,
            start_line: Optional[int] = None,
            end_line: Optional[int] = None,
            search_text: Optional[str] = None,
            replace_with: Optional[str] = None
    ) -> str:
        try:
            safe_path = self._get_safe_path(path)

            if action == "read":
                if not os.path.exists(safe_path):
                    return f"Error: File '{path}' does not exist."
                return "".join(self._read_lines(safe_path))

            if action == "read_lines":
                if start_line is None:
                    return "Error: 'start_line' is required for 'read_lines'."
                end_line = end_line or start_line
                lines = self._read_lines(safe_path)
                if not (0 < start_line <= end_line <= len(lines)):
                    return f"Error: Line range {start_line}-{end_line} is out of bounds for file with {len(lines)} lines."
                return "".join(lines[start_line - 1: end_line])

            lines = self._read_lines(safe_path)

            if action == "create_or_overwrite":
                if code_block is None:
                    return "Error: 'code_block' is required."
                self._write_lines(safe_path, [line + '\n' for line in code_block.split('\n')])
                return "File written."

            if action == "append":
                if code_block is None:
                    return "Error: 'code_block' is required."
                lines.extend([line + '\n' for line in code_block.split('\n')])
                self._write_lines(safe_path, lines)
                return "OK"

            if action == "insert":
                if code_block is None:
                    return "Error: 'code_block' is required."
                if start_line is None:
                    return "Error: 'start_line' is required."
                start_index = start_line - 1
                if not (0 <= start_index <= len(lines)):
                    return f"Error: Insert line {start_line} is out of bounds."
                lines[start_index:start_index] = [line + '\n' for line in code_block.split('\n')]
                self._write_lines(safe_path, lines)
                return "OK"

            if action == "replace_block":
                if code_block is None:
                    return "Error: 'code_block' is required."
                if start_line is None:
                    return "Error: 'start_line' is required."
                end_line = end_line or start_line
                start_index, end_index = start_line - 1, end_line
                if not (0 <= start_index < end_index <= len(
                        lines)):
                    return f"Error: Line range {start_line}-{end_line} is out of bounds."
                lines[start_index:end_index] = [line + '\n' for line in code_block.split('\n')]
                self._write_lines(safe_path, lines)
                return "OK"

            if action == "delete_block":
                if start_line is None:
                    return "Error: 'start_line' is required."
                end_line = end_line or start_line
                start_index, end_index = start_line - 1, end_line
                if not (0 <= start_index < end_index <= len(
                        lines)):
                    return f"Error: Line range {start_line}-{end_line} is out of bounds."
                del lines[start_index:end_index]
                self._write_lines(safe_path, lines)
                return "OK"

            if action == "replace_line_containing":
                if search_text is None or replace_with is None:
                    return "Error: 'search_text' and 'replace_with' are required."
                found_index = -1
                for i, line in enumerate(lines):
                    if search_text in line:
                        found_index = i
                        break
                if found_index == -1:
                    return f"Error: Text '{search_text}' not in file '{path}'."
                lines[found_index] = replace_with + '\n'
                self._write_lines(safe_path, lines)
                return "OK"

            if action == "comment_out_block":
                if start_line is None:
                    return "Error: 'start_line' is required."
                end_line = end_line or start_line
                start_index, end_index = start_line - 1, end_line
                if not (0 <= start_index < end_index <= len(
                        lines)):
                    return f"Error: Line range {start_line}-{end_line} is out of bounds."
                prefix = self._get_comment_prefix(safe_path)
                for i in range(start_index, end_index):
                    lines[i] = prefix + lines[i]
                self._write_lines(safe_path, lines)
                return "OK"

            return f"Error: Unknown action '{action}'."

        except PermissionError as e:
            return f"Error: {e}"
        except Exception as e:
            return f"An unexpected error occurred: {e}"
