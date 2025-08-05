import os
from typing import Literal, List

from core.types import BaseTool

EditAction = Literal["create_or_overwrite", "insert", "append", "replace_block", "delete_block"]


class CodeEditorTool(BaseTool):
    name: str = "code_editor"
    description: str = (
        "A powerful tool for creating, reading, and intelligently editing code files. "
        "Use it for all code writing, bug fixing, and refactoring tasks. "
        "Specify the action to perform: create/overwrite, insert, append, or replace/delete specific blocks."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "description": "The editing action to perform on the file.",
                "enum": ["create_or_overwrite", "insert", "append", "replace_block", "delete_block", "read"],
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

    async def run(self, action: EditAction, path: str, code_block: str = None, start_line: int = None,
                  end_line: int = None) -> str:
        try:
            safe_path = self._get_safe_path(path)

            if action == "read":
                if not os.path.exists(safe_path):
                    return f"Error: File '{path}' does not exist."
                return "".join(self._read_lines(safe_path))

            if code_block is None:
                return f"Error: 'code_block' is required for action '{action}'."

            if action == "create_or_overwrite":
                self._write_lines(safe_path, [line + '\n' for line in code_block.split('\n')])
                return f"File '{path}' created/overwritten successfully."

            lines = self._read_lines(safe_path)
            new_code_lines = [line + '\n' for line in code_block.split('\n')]

            if action == "append":
                lines.extend(new_code_lines)
                self._write_lines(safe_path, lines)
                return f"Code appended to '{path}' successfully."

            if start_line is None:
                return f"Error: 'start_line' is required for action '{action}'."

            # Convert 1-indexed line numbers to 0-indexed list indices
            start_index = start_line - 1

            if action == "insert":
                if not (0 <= start_index <= len(lines)):
                    return f"Error: Insert line number {start_line} is out of bounds for file '{path}' with {len(lines)} lines."
                lines[start_index:start_index] = new_code_lines
                self._write_lines(safe_path, lines)
                return f"Code inserted at line {start_line} in '{path}' successfully."

            if end_line is None:
                end_line = start_line  # Default to a single line replacement/deletion

            end_index = end_line  # The slice end index is exclusive

            if not (0 <= start_index < end_index <= len(lines)):
                return f"Error: Line range {start_line}-{end_line} is out of bounds for file '{path}' with {len(lines)} lines."

            if action == "replace_block":
                lines[start_index:end_index] = new_code_lines
                self._write_lines(safe_path, lines)
                return f"Code block from line {start_line} to {end_line} in '{path}' replaced successfully."

            if action == "delete_block":
                del lines[start_index:end_index]
                self._write_lines(safe_path, lines)
                return f"Code block from line {start_line} to {end_line} in '{path}' deleted successfully."

        except PermissionError as e:
            return f"Error: {e}"
        except Exception as e:
            return f"An unexpected error occurred: {e}"
