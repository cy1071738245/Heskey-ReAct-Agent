import os
import shlex  # 引入shlex进行更安全的命令解析
import subprocess
from typing import Set

from core.types import BaseTool

# 定义一个高危命令的黑名单
# 这是一个基础列表，可以根据需要进行扩展
DANGEROUS_COMMANDS: Set[str] = {
    "rm",  # 文件删除
    "mv",  # 文件移动/重命名 (可能移出工作区)
    "cp",  # 文件复制 (可能复制到敏感区域)
    "chmod",  # 权限修改
    "chown",  # 所有权修改
    "sudo",  # 提权
    "su",  # 切换用户
    "dd",  # 底层磁盘写入
    "mkfs",  # 格式化文件系统
    "fdisk",  # 磁盘分区
    "reboot",  # 重启系统
    "shutdown",  # 关机系统
    "kill",  # 杀进程 (可能会杀掉关键进程)
    "pkill",
    "wget",  # 网络下载
    "curl",  # 网络请求与下载
    "git",  # Git命令可能会克隆恶意仓库或修改配置
}


class ShellTool(BaseTool):
    name: str = "shell"
    description: str = (
        "Executes a sandboxed shell command for tasks like installing dependencies or running tests. "
        "High-risk commands like 'rm', 'mv', 'curl', 'wget', 'git' are forbidden."
        "The command must be safe and not contain any dangerous operations."
        "If it is a file or directory operation command, please refer to the tools of the filesystem."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "The shell command to execute. E.g., 'pip install flask' or 'pytest'.",
            },
            "timeout": {
                "type": "integer",
                "description": "The timeout for the command in seconds. Defaults to 30.",
                "default": 30,
            }
        },
        "required": ["command"],
    }

    _work_dir: str

    def __init__(self, work_dir: str = "workspace"):
        self._work_dir = os.path.abspath(work_dir)
        if not os.path.isdir(self._work_dir):
            os.makedirs(self._work_dir, exist_ok=True)

    @staticmethod
    def _is_command_safe(command: str) -> bool:
        """
        Performs a security check on the command to prevent execution of dangerous commands.
        """
        # 使用shlex.split来安全地解析命令，避免被复杂的命令绕过
        # 例如： "echo 'hello'; rm -rf /"
        try:
            parts = shlex.split(command)
        except ValueError:
            # 如果命令包含未闭合的引号，shlex会报错
            return False

        if not parts:
            return False  # 空命令不安全

        # 获取命令的第一个部分，即主命令
        main_command = parts[0]

        # 检查主命令是否在我们的黑名单中
        if main_command in DANGEROUS_COMMANDS:
            return False

        # 还可以添加其他检查，例如：
        # - 检查是否包含管道符 `|` 并结合黑名单命令
        # - 检查是否包含重定向 `>` 来写入工作区外的文件
        # ...

        return True

    async def run(self, command: str, timeout: int = 30) -> str:
        """
        Executes the shell command only if it passes the security check.
        """
        print(f"\n--- SHELL TOOL: Received command '{command}' for execution ---")

        # **核心安全步骤：执行前先检查**
        if not ShellTool._is_command_safe(command):
            error_message = (
                f"Error: Execution of command '{command}' is denied for security reasons. "
                f"Forbidden commands include: {', '.join(sorted(DANGEROUS_COMMANDS))}"
            )
            print(f" - SECURITY ALERT: {error_message}")
            return error_message

        print(f" - Command deemed safe. Executing in '{self._work_dir}'...")

        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                cwd=self._work_dir,
                timeout=timeout,
                check=False
            )

            # 成功时只返回STDOUT，失败时包含错误信息
            if result.returncode == 0:
                if result.stdout:
                    return result.stdout.strip()
                else:
                    return "OK"
            else:
                # 失败时返回错误信息
                output = f"Command failed (Exit Code: {result.returncode})"
                if result.stderr:
                    output += f"\nError: {result.stderr.strip()}"
                return output

        except subprocess.TimeoutExpired:
            return f"Error: Command '{command}' timed out after {timeout} seconds."
        except Exception as e:
            return f"An unexpected error occurred: {e}"
