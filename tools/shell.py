import os
import re
import shlex  # 引入shlex进行更安全的命令解析
import subprocess
import time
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
    "wget",  # 网络下载
    "git",  # Git命令可能会克隆恶意仓库或修改配置
}

# 长期运行的服务命令关键词
LONG_RUNNING_COMMANDS: Set[str] = {
    # Python
    "uvicorn",
    "gunicorn",
    "flask run",
    "python manage.py runserver",  # Django
    "daphne",  # Django Channels
    "streamlit run",  # Streamlit

    # Node.js / JavaScript / TypeScript
    "npm run",  # **匹配所有 `npm run <script>` 形式的命令**
    "npm start",  # 保留以防万一
    "yarn dev",  # yarn run dev 的简写
    "yarn start",
    "node ",  # 匹配直接用node启动的服务器，注意后面的空格
    "next start",
    "nuxt start",
    "vite dev",  # 明确指定vite dev
    "vite preview",  # 明确指定vite preview
    "vite --",  # vite 带参数的情况

    # General
    "serve",
    "http-server",
    "python -m http.server",  # Python HTTP server
    "python3 -m http.server",

    # Go
    "go run main.go",  # Often long-running for web servers

    # Ruby
    "rails server",

    # Java (less common for shell tool, but possible)
    "java -jar",
}


class ShellTool(BaseTool):
    name: str = "shell"
    description: str = (
        "Executes a sandboxed shell command for tasks like installing dependencies or running tests. "
        "High-risk commands like 'rm', 'mv', 'wget', 'git'... are forbidden."
        "The command must be safe and not contain any dangerous operations."
        "If it is a file or directory operation command, please refer to the tools of the filesystem."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "The shell command to execute. E.g., 'pip install flask' or 'uvicorn main:app --reload'.",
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
        self._blacklisted_pattern = re.compile(
            r'\b(' + '|'.join(re.escape(s) for s in DANGEROUS_COMMANDS) + r')\b',
            re.IGNORECASE
        )
        self._long_running_pattern = re.compile(
            r'\b(' + '|'.join(re.escape(s) for s in LONG_RUNNING_COMMANDS) + r')\b',
            re.IGNORECASE
        )

    def _is_long_running_command(self, command: str) -> bool:
        """检查命令是否为长期运行服务命令"""

        # 排除初始化和安装类命令，这些不是长期运行服务
        initialization_patterns = [
            r'npm\s+create',  # npm create xxx
            r'npm\s+install',  # npm install
            r'npm\s+i\b',  # npm i
            r'yarn\s+create',  # yarn create xxx
            r'yarn\s+install',  # yarn install
            r'pip\s+install',  # pip install xxx
            r'poetry\s+install',  # poetry install
            r'composer\s+install',  # composer install
            r'bundle\s+install',  # bundle install (Ruby)
        ]

        # 排除构建和测试类命令，这些是短期任务
        build_patterns = [
            r'npm\s+run\s+build',  # npm run build
            r'npm\s+run\s+test',  # npm run test
            r'yarn\s+build',  # yarn build
            r'yarn\s+test',  # yarn test
            r'vite\s+build',  # vite build
            r'next\s+build',  # next build
            r'nuxt\s+build',  # nuxt build
        ]

        # 如果命令匹配初始化或构建模式，直接返回False
        for pattern in initialization_patterns + build_patterns:
            if re.search(pattern, command, re.IGNORECASE):
                return False

        # 然后再检查是否为长期运行命令
        return self._long_running_pattern.search(command) is not None

    def _convert_to_background_command(self, command: str) -> tuple[str, str]:
        """将长期运行命令转换为后台运行格式，返回(后台命令, 日志文件路径)"""
        import hashlib
        import datetime

        # 基于命令和时间生成唯一的日志文件名
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        command_hash = hashlib.md5(command.encode()).hexdigest()[:8]
        log_file = os.path.join(self._work_dir, f"service_{timestamp}_{command_hash}.log")

        # 对于复合命令（包含&&, ||, ;等），需要用bash -c包装
        if any(op in command for op in ['&&', '||', ';', '|']):
            # 使用bash -c确保复合命令能正确执行
            background_cmd = f"nohup bash -c '{command}' > {log_file} 2>&1 &"
        else:
            # 直接使用nohup
            background_cmd = f"nohup {command} > {log_file} 2>&1 &"

        return background_cmd, log_file

    def _check_service_logs(self, log_file: str, command: str) -> str:
        """检查服务日志，判断启动状态"""
        if not os.path.exists(log_file):
            return f"⚠️ Log file not found: {log_file}. Service may still be starting."

        try:
            with open(log_file, 'r') as f:
                lines = f.readlines()

            if not lines:
                return f"⚠️ Log file is empty. Service may still be starting."

            # 检查最后几行日志
            recent_logs = ''.join(lines[-30:]).lower()  # 最后30行

            # 常见的错误标志
            error_indicators = ['error', 'exception', 'failed', 'traceback', 'errno', 'cannot', 'refused']
            # 常见的成功标志  
            success_indicators = ['running', 'started', 'listening', 'server', 'ready', 'serving']

            has_error = any(indicator in recent_logs for indicator in error_indicators)
            has_success = any(indicator in recent_logs for indicator in success_indicators)

            if has_error:
                # 提取错误信息的关键行
                error_lines = [line.strip() for line in lines[-30:] if
                               any(err in line.lower() for err in error_indicators)]
                error_summary = '\n'.join(error_lines)
                return f"❌ Service startup failed. Recent errors: \n{error_summary}"
            elif has_success:
                return f"✅ Service appears to be running successfully. Command: {command}"
            else:
                # 显示最后几行日志作为参考
                last_lines = ''.join(lines[-5:]).strip()
                return f"⚠️ Service status unclear. Recent logs: \n{last_lines}"
        except Exception as e:
            return f"⚠️ Could not read log file: {e}"
        finally:
            # 清理日志文件
            if os.path.exists(log_file):
                os.remove(log_file)

    def _is_command_safe(self, command: str) -> bool:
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

        if self._blacklisted_pattern.search(command):
            print(f" - SECURITY ALERT: Command '{command}' contains a blacklisted keyword.")
            return False

        return True

    async def run(self, command: str, timeout: int = 30) -> str:
        """
        Executes the shell command only if it passes the security check.
        """
        print(f"\n--- SHELL TOOL: Received command '{command}' for execution ---")

        # **核心安全步骤：执行前先检查**
        if not self._is_command_safe(command):
            error_message = (
                f"Error: Execution of command '{command}' is denied for security reasons. "
                f"Forbidden commands include: {', '.join(sorted(DANGEROUS_COMMANDS))}"
            )
            print(f" - SECURITY ALERT: {error_message}")
            return error_message

        # 处理bash命令，如果设置了工作目录，先切换到工作目录
        if command.strip() == "bash":
            command = f"cd {self._work_dir}"

        # 如果设置了工作目录且命令不是cd开头，自动添加工作目录切换
        if self._work_dir and not command.strip().startswith("cd "):
            command = f"cd {self._work_dir} && {command}"

        # 检查是否为长期运行命令
        if self._is_long_running_command(command):
            print(f" - Detected long-running service command: {command}")
            # 转换为后台命令
            background_cmd, log_file = self._convert_to_background_command(command)
            print(f" - Converting to background mode: {background_cmd}")
            print(f" - Log file: {log_file}")

            try:
                result = subprocess.run(
                    background_cmd,
                    shell=True,
                    capture_output=True,
                    text=True,
                    cwd=self._work_dir,
                    timeout=10,  # 后台命令启动超时较短
                    check=False
                )

                if result.returncode == 0:
                    # 等待一下让服务启动
                    print(" - Waiting for service to start...")
                    time.sleep(5)  # 给服务更多时间启动

                    # 自动检查日志状态
                    log_status = self._check_service_logs(log_file, command)
                    return f"Background service started. {log_status}"
                else:
                    error_output = f"❌ Failed to start background service (Exit Code: {result.returncode})"
                    if result.stderr:
                        error_output += f"\nError: {result.stderr.strip()}"
                    return error_output

            except subprocess.TimeoutExpired:
                return f"⚠️ Background service command timeout, but service may still be starting: {command}"
            except Exception as e:
                return f"❌ Failed to start background service: {e}"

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
