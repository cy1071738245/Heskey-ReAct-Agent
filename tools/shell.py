import datetime
import hashlib
import os
import re
import shlex  # 引入shlex进行更安全的命令解析
import subprocess
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional, Set, Tuple

from core.types import BaseTool
from tools.input import HumanInputTool


# ShellTool现在使用预处理器架构来处理特定类型的命令
# 所有命令特化逻辑都在BaseShellPreProcessor的子类中实现


class ShellTool(BaseTool):
    name: str = "shell"
    description: str = (
        "Executes a shell command within a secure sandbox.  This tool can automatically detect and handle long-running services "
        "(like web servers) by running them in the background.  It has a built-in security firewall that blocks extremely "
        "dangerous commands (e.g., `sudo`, `reboot`).  For some risky but potentially necessary commands (like `rm`), "
        "it will prompt the human user for authorization before proceeding.  Use this for tasks like installing dependencies, "
        "running tests, or managing processes."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "The shell command to execute. E.g., 'pip install --upgrade pip'.",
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
    _preprocessor_chain: 'ShellPreProcessorChain'

    def __init__(self, work_dir: str = "workspace", preprocessor_chain: Optional['ShellPreProcessorChain'] = None):
        self._work_dir = os.path.abspath(work_dir)
        if not os.path.isdir(self._work_dir):
            os.makedirs(self._work_dir, exist_ok=True)

        # 使用传入的预处理器链，或创建默认的
        self._preprocessor_chain = preprocessor_chain or ShellPreProcessorChain()
        self._human_input_tool = HumanInputTool()

    async def run(self, command: str, timeout: int = 30) -> str:
        """
        Executes the shell command only if it passes the security check.
        Uses preprocessor chain to handle command-specific logic.
        """
        print(f"\n--- SHELL TOOL: Received command '{command}' for execution ---")

        # **核心安全步骤：执行前先检查**
        if not self._is_command_safe(command):
            print(f" - SECURITY WARNING: Command '{command}' contains a potentially dangerous keyword.")
            question = (f"The agent wants to execute a potentially dangerous command: {command}. "
                        "This could lead to data loss or unintended system changes. "
                        "Do you authorize this action? (y/n)")
            response = await self._human_input_tool.run(question)
            if response.lower().strip() in ["human responded: 'y'", "human responded: 'yes'"]:
                print("   - Human authorized the command. Proceeding with caution.")
            else:
                print("   - Human denied the command. Execution aborted.")
                error_message = (
                    f"Error: Execution of command '{command}' is denied for security reasons. "
                    f"This command appears to contain dangerous operations (absolute path deletion, system operations, etc.). "
                    "Please check the command carefully or do it in another way."
                )
                print(f" - SECURITY ALERT: {error_message}")
                return error_message

        # **使用预处理器链处理命令**
        print(" - Processing command through preprocessor chain...")
        processing_result = self._preprocessor_chain.process(command, self._work_dir)

        # 显示预处理信息
        for note in processing_result.preprocessing_notes:
            print(f" - {note}")

        final_command = processing_result.modified_command
        print(f" - Final command: {final_command}")

        # **处理后台命令**
        if processing_result.is_background:
            return await self._execute_background_command(
                final_command,
                processing_result.background_info
            )

        # **处理普通命令**
        return await self._execute_regular_command(final_command, timeout)

    async def _execute_background_command(self, command: str, background_info: dict) -> str:
        """执行后台命令"""
        log_file = background_info["log_file"]
        original_command = background_info["original_command"]
        bg_timeout = background_info.get("timeout", 5)

        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                cwd=self._work_dir,
                timeout=bg_timeout,
                check=False,
                executable='/bin/bash'
            )

            if result.returncode == 0:
                # 等待一下让服务启动
                print(" - Waiting for service to start...")
                time.sleep(5)

                # 自动检查日志状态
                log_status = self._check_service_logs(log_file, original_command)
                return log_status
            else:
                return f"STDERR: {result.stderr.strip()}"

        except subprocess.TimeoutExpired:
            return f"Background cmd timeout, but service may still be starting: {original_command}"
        except Exception as e:
            return f"An unexpected error occurred in ShellTool: {e}"

    async def _execute_regular_command(self, command: str, timeout: int) -> str:
        """执行普通命令"""
        print(f" - Command deemed safe. Executing in '{self._work_dir}'...")

        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                cwd=self._work_dir,
                timeout=timeout,
                check=False,
                executable='/bin/bash'
            )

            if result.returncode == 0:
                if result.stderr or result.stdout:
                    return result.stderr.strip() if result.stderr.strip() else result.stdout.strip()
                else:
                    return "OK"
            else:
                # 构建清晰的错误报告
                error_content = result.stderr.strip() if result.stderr.strip() else result.stdout.strip()
                error_report = (
                    f"**[COMMAND_FAILED]**\n\n"
                    f"**Exit Code:** `{result.returncode}`\n\n"
                    f"**Error Details:**\n"
                    f"```\n"
                    f"{error_content if error_content else 'No output was produced.'}\n"
                    f"```"
                )
                return error_report

        except subprocess.TimeoutExpired:
            return f"Error: Command '{command}' timed out after {timeout} seconds."
        except Exception as e:
            return f"An unexpected error occurred in ShellTool: {e}"

    def _is_command_safe(self, command: str) -> bool:
        """
        Performs a security check on the command to prevent execution of dangerous commands.
        依赖沙盒机制，只禁止最危险的操作。
        """
        # 使用shlex.split来安全地解析命令，避免被复杂的命令绕过
        try:
            parts = shlex.split(command)
        except ValueError:
            return False

        if not parts:
            return False

        # 如果是rm命令，使用专门的rm安全检查
        if 'rm' in command.lower():
            return self._is_safe_rm_operation(command)

        # 只检查最危险的操作 - 系统关键操作
        extremely_dangerous_patterns = [
            # 系统关键操作
            r'\bsudo\b',  # 提权操作
            r'\bsu\b',  # 用户切换
            r'\breboot\b',  # 重启系统
            r'\bshutdown\b',  # 关机系统
            r'\bchown\b',  # 所有权修改
            r'\bmkfs\b',  # 格式化文件系统
            r'\bfdisk\b',  # 磁盘分区
            r'\bdd\b.*if=',  # 底层磁盘写入
        ]

        # 网络相关（可选择性允许某些）
        network_dangerous_patterns = [
            r'\bwget\b.*http',  # 下载任意网络文件
            r'\bcurl\b.*-o',  # 下载并保存文件
        ]

        all_dangerous = extremely_dangerous_patterns + network_dangerous_patterns

        for pattern in all_dangerous:
            if re.search(pattern, command, re.IGNORECASE):
                print(f" - SECURITY ALERT: Command contains dangerous pattern: {pattern}")
                return False

        # 特殊检查：git操作（某些git操作可能是安全的）
        if 'git' in command.lower():
            # 允许常见的安全git操作
            safe_git_patterns = [
                r'git\s+status',
                r'git\s+log',
                r'git\s+diff',
                r'git\s+branch',
                r'git\s+add\s+\.',
                r'git\s+commit',
                r'git\s+push',
                r'git\s+pull',
            ]

            git_safe = any(re.search(pattern, command, re.IGNORECASE) for pattern in safe_git_patterns)
            if not git_safe:
                print(f" - SECURITY ALERT: Git operation not in safe list")
                return False

        return True

    def _is_safe_rm_operation(self, command: str) -> bool:
        """
        在沙盒环境下，大多数rm操作都是相对安全的
        只检查最危险的绝对路径操作
        """
        extremely_dangerous_rm_patterns = [
            r'rm\s+-rf?\s+/\s*$',  # rm -rf /
            r'rm\s+-rf?\s+/\w+',  # rm -rf /any-absolute-path
            r'rm\s+-rf?\s+~/\s*$',  # rm -rf ~/
            r'rm\s+-rf?\s+\*\s*$',  # rm -rf *
            r'rm\s+-rf?\s+\.\.\s*',  # rm -rf ..（可能逃离沙盒）
        ]

        for pattern in extremely_dangerous_rm_patterns:
            if re.search(pattern, command, re.IGNORECASE):
                return False

        # 在工作目录沙盒内的rm操作，默认认为是安全的
        print(f" - SECURITY CHECK: rm operation appears safe within sandbox")
        return True

    def list_preprocessors(self) -> List[str]:
        """列出当前注册的预处理器"""
        return self._preprocessor_chain.list_processors()

    def add_preprocessor(self, processor):
        """添加自定义预处理器"""
        self._preprocessor_chain.register(processor)

    def remove_preprocessor(self, processor_name: str):
        """移除预处理器"""
        self._preprocessor_chain.unregister(processor_name)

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
            recent_logs = ''.join(lines[-50:]).lower()  # 最后50行

            # 常见的错误标志
            error_indicators = ['error', 'exception', 'failed', 'traceback', 'errno', 'cannot', 'refused']
            # 常见的成功标志  
            success_indicators = ['running', 'started', 'listening', 'server', 'ready', 'serving']

            has_error = any(indicator in recent_logs for indicator in error_indicators)
            has_success = any(indicator in recent_logs for indicator in success_indicators)

            if has_error:
                # 提取错误信息的关键行
                error_lines = [line.strip() for line in lines[-50:] if
                               any(err in line.lower() for err in error_indicators)]
                error_summary = '\n'.join(error_lines)
                return f"❌ Service startup failed. Recent errors: \n{error_summary}"
            elif has_success:
                return f"✅ Service appears to be running successfully. Command: {command}"
            else:
                # 显示最后几行日志作为参考
                last_lines = ''.join(lines[-30:]).strip()
                return f"⚠️ Service status unclear. Recent logs: \n{last_lines}"
        except Exception as e:
            return f"⚠️ Could not read log file: {e}"
        finally:
            if os.path.exists(log_file):
                os.remove(log_file)


class ShellPreProcessorChain:
    """Shell命令预处理器链"""

    def __init__(self):
        self._processors: List[BaseShellPreProcessor] = []
        self._register_default_processors()

    def _register_default_processors(self):
        """注册默认的预处理器"""
        self.register(WorkDirectoryPreProcessor())
        self.register(LongRunningCommandPreProcessor())
        self.register(PythonVenvPreProcessor())
        self.register(CurlPreProcessor())

    def register(self, processor: 'BaseShellPreProcessor'):
        """注册预处理器"""
        self._processors.append(processor)
        # 按优先级排序
        self._processors.sort(key=lambda p: p.priority)

    def unregister(self, processor_name: str):
        """注销预处理器"""
        self._processors = [p for p in self._processors if p.name != processor_name]

    def process(self, command: str, work_dir: str) -> 'CommandProcessingResult':
        """处理命令，按优先级依次应用可用的预处理器"""
        current_command = command
        all_notes = []
        is_background = False
        background_info = None

        for processor in self._processors:
            if processor.can_process(current_command, work_dir):
                print(f" - Applying {processor.name} preprocessor")
                result = processor.process(current_command, work_dir)

                # 更新命令和状态
                current_command = result.modified_command
                all_notes.extend(result.preprocessing_notes)

                # 后台执行标志只能设置一次
                if result.is_background:
                    is_background = True
                    background_info = result.background_info
                    break  # 后台命令不继续处理

        return CommandProcessingResult(
            modified_command=current_command,
            is_background=is_background,
            background_info=background_info,
            preprocessing_notes=all_notes
        )

    def list_processors(self) -> List[str]:
        """列出所有注册的预处理器"""
        return [f"{p.name} (priority: {p.priority})" for p in self._processors]


@dataclass
class CommandProcessingResult:
    """命令处理结果"""
    modified_command: str
    is_background: bool = False
    background_info: Optional[dict] = None
    preprocessing_notes: List[str] = None

    def __post_init__(self):
        if self.preprocessing_notes is None:
            self.preprocessing_notes = []


class BaseShellPreProcessor(ABC):
    """Shell命令预处理器抽象基类"""

    @property
    @abstractmethod
    def name(self) -> str:
        """预处理器名称"""
        pass

    @property
    @abstractmethod
    def priority(self) -> int:
        """处理优先级，数值越小优先级越高"""
        pass

    @abstractmethod
    def can_process(self, command: str, work_dir: str) -> bool:
        """判断是否能处理这个命令"""
        pass

    @abstractmethod
    def process(self, command: str, work_dir: str) -> CommandProcessingResult:
        """处理命令，返回处理结果"""
        pass


class WorkDirectoryPreProcessor(BaseShellPreProcessor):
    """工作目录预处理器"""

    @property
    def name(self) -> str:
        return "work_directory"

    @property
    def priority(self) -> int:
        return 50  # 高优先级，最早执行

    def can_process(self, command: str, work_dir: str) -> bool:
        """总是可以处理（除非命令已经是cd开头）"""
        return work_dir and not command.strip().startswith("cd ")

    def process(self, command: str, work_dir: str) -> CommandProcessingResult:
        """为命令添加工作目录切换"""
        # 处理bash命令的特殊情况
        if command.strip() == "bash":
            modified_command = f"cd {work_dir}"
            note = "Converting bash command to directory change"
        else:
            modified_command = f"cd {work_dir} && {command}"
            note = f"Adding work directory: {work_dir}"

        return CommandProcessingResult(
            modified_command=modified_command,
            preprocessing_notes=[note]
        )


class LongRunningCommandPreProcessor(BaseShellPreProcessor):
    """长期运行命令预处理器"""

    # 长期运行的服务命令关键词
    LONG_RUNNING_COMMANDS: Set[str] = {
        # Python
        "uvicorn", "gunicorn", "flask run", "python manage.py runserver",
        "daphne", "streamlit run",

        # Node.js / JavaScript / TypeScript
        "npm run", "npm start", "pnpm run", "pnpm dev", "pnpm start",
        "yarn dev", "yarn start", "node ", "next start", "nuxt start",
        "vite dev", "vite preview", "vite --",

        # General
        "serve", "http-server", "python -m http.server", "python3 -m http.server",

        # Go
        "go run main.go",

        # Ruby
        "rails server",

        # Java
        "java -jar",
    }

    @property
    def name(self) -> str:
        return "long_running_command"

    @property
    def priority(self) -> int:
        return 200  # 较低优先级，在其他处理器后执行

    def __init__(self):
        self._long_running_pattern = re.compile(
            r'\b(' + '|'.join(re.escape(s) for s in self.LONG_RUNNING_COMMANDS) + r')\b',
            re.IGNORECASE
        )

    def can_process(self, command: str, work_dir: str) -> bool:
        """判断是否为长期运行命令"""
        # 排除初始化和安装类命令
        initialization_patterns = [
            r'npm\s+create', r'npm\s+install', r'npm\s+i\b',
            r'yarn\s+create', r'yarn\s+install',
            r'pnpm\s+install', r'pnpm\s+i\b', r'pnpm\s+add',
            r'pip\s+install', r'poetry\s+install',
            r'composer\s+install', r'bundle\s+install',
        ]

        # 排除构建和测试类命令
        build_patterns = [
            r'npm\s+run\s+build', r'npm\s+run\s+test',
            r'yarn\s+build', r'yarn\s+test',
            r'pnpm\s+run\s+build', r'pnpm\s+run\s+test', r'pnpm\s+build', r'pnpm\s+test',
            r'vite\s+build', r'next\s+build', r'nuxt\s+build',
        ]

        # 如果匹配初始化或构建模式，不是长期运行命令
        for pattern in initialization_patterns + build_patterns:
            if re.search(pattern, command, re.IGNORECASE):
                return False

        # 检查是否匹配长期运行命令模式
        return self._long_running_pattern.search(command) is not None

    def process(self, command: str, work_dir: str) -> CommandProcessingResult:
        """将长期运行命令转换为后台运行"""
        background_cmd, log_file = self._convert_to_background_command(command, work_dir)

        return CommandProcessingResult(
            modified_command=background_cmd,
            is_background=True,
            background_info={
                "log_file": log_file,
                "original_command": command,
                "timeout": 5  # 后台命令启动超时较短
            },
            preprocessing_notes=[
                f"Detected long-running service command: {command}",
                f"Converting to background mode: {background_cmd}",
                f"Log file: {log_file}"
            ]
        )

    def _convert_to_background_command(self, command: str, work_dir: str) -> Tuple[str, str]:
        """将长期运行命令转换为后台运行格式"""
        # 基于命令和时间生成唯一的日志文件名
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        command_hash = hashlib.md5(command.encode()).hexdigest()[:8]
        log_file = os.path.join(work_dir, f"service_{timestamp}_{command_hash}.log")

        # 对于复合命令（包含&&, ||, ;等），需要用bash -c包装
        if any(op in command for op in ['&&', '||', ';', '|']):
            background_cmd = f"nohup bash -c '{command}' > {log_file} 2>&1 &"
        else:
            background_cmd = f"nohup {command} > {log_file} 2>&1 &"

        return background_cmd, log_file


class PythonVenvPreProcessor(BaseShellPreProcessor):
    """Python虚拟环境预处理器"""

    @property
    def name(self) -> str:
        return "python_venv"

    @property
    def priority(self) -> int:
        return 100  # 中等优先级

    def can_process(self, command: str, work_dir: str) -> bool:
        """判断命令是否需要Python虚拟环境处理"""
        python_indicators = [
            "python", "pip", "pytest", "uvicorn", "fastapi",
            "flask", "django-admin", "manage.py", "gunicorn",
            "streamlit", "daphne"
        ]

        command_lower = command.lower()
        return any(indicator in command_lower for indicator in python_indicators)

    def process(self, command: str, work_dir: str) -> CommandProcessingResult:
        """将命令包装为在虚拟环境中执行"""
        venv_info = self._find_virtual_environment(work_dir)
        if not venv_info:
            return CommandProcessingResult(
                modified_command=command,
                preprocessing_notes=["No virtual environment found, using system Python"]
            )

        python_path, activate_script = venv_info

        # 检查命令是否已经明确指定了venv路径
        if work_dir in command and ("venv/bin/" in command or ".venv/bin/" in command):
            # 转换显式的venv路径为激活模式
            relative_python = os.path.relpath(python_path, work_dir)
            command = command.replace(relative_python, "python")
            command = command.replace("venv/bin/python", "python")
            command = command.replace(".venv/bin/python", "python")
            note = "Converting explicit venv path to activation mode"
        else:
            note = "Wrapping with virtual environment activation"

        # 构建激活命令
        wrapped_command = f"source {activate_script} && {command}"

        return CommandProcessingResult(
            modified_command=wrapped_command,
            preprocessing_notes=[note, f"Using virtual environment: {os.path.dirname(activate_script)}"]
        )

    def _find_virtual_environment(self, work_dir: str) -> Optional[Tuple[str, str]]:
        """寻找项目中的虚拟环境"""
        venv_patterns = [
            "backend/venv",
            "venv",
            ".venv",
            "env",
            ".env"
        ]

        for pattern in venv_patterns:
            venv_dir = os.path.join(work_dir, pattern)
            if os.path.isdir(venv_dir):
                python_path = os.path.join(venv_dir, "bin", "python")
                activate_script = os.path.join(venv_dir, "bin", "activate")

                if os.path.exists(python_path) and os.path.exists(activate_script):
                    return python_path, activate_script

        return None


class CurlPreProcessor(BaseShellPreProcessor):
    """
    一个专门用于增强`curl`命令的预处理器。
    它会自动添加-L（跟随重定向）和-i（包含响应头）参数，
    以提供更丰富、更准确的网络请求反馈。
    """

    @property
    def name(self) -> str:
        return "curl_enhancer"

    @property
    def priority(self) -> int:
        # 它的优先级应该比较高，在venv等处理器之前或之后都可以，
        # 但必须在WorkDirectoryPreProcessor之后。150是一个安全的值。
        return 150

    def can_process(self, command: str, work_dir: str) -> bool:
        """
        判断命令是否是一个需要增强的curl命令。
        """
        # 使用shlex安全解析，只检查第一个词是否是curl
        try:
            parts = shlex.split(command)
            return parts and "curl" in parts
        except ValueError:
            return False

    def process(self, command: str, work_dir: str) -> CommandProcessingResult:
        """
        为curl命令添加 -L 和 -i 参数。
        """
        sub_commands = command.split("&&")
        new_sub_commands = []
        enhanced = False
        notes = []
        for sub_cmd in sub_commands:
            # 去除首尾空格
            sub_cmd = sub_cmd.strip()

            # 判断这个子命令是否是curl命令
            if re.search(r'^\s*curl\b', sub_cmd):
                try:
                    parts = shlex.split(sub_cmd)

                    # 检查参数
                    has_l = "-L" in parts or "--location" in parts
                    has_i = "-i" in parts or "--include" in parts

                    # 在'curl'后面插入参数
                    if not has_i:
                        parts.insert(1, "-i")
                        if not enhanced: notes.append("Enhanced curl with -i (include headers).")
                    if not has_l:
                        parts.insert(1, "-L")
                        if not enhanced: notes.append("Enhanced curl with -L (follow redirects).")

                    # 只有在真正修改了的情况下才标记
                    if not has_l or not has_i:
                        enhanced = True

                    # 重组这个子命令
                    new_sub_commands.append(shlex.join(parts))

                except ValueError:
                    # 如果子命令解析失败，保持原样
                    new_sub_commands.append(sub_cmd)
            else:
                # 如果不是curl命令，直接添加回去
                new_sub_commands.append(sub_cmd)

        if not enhanced:
            return CommandProcessingResult(modified_command=command)

        modified_command = " && ".join(new_sub_commands)

        return CommandProcessingResult(
            modified_command=modified_command,
            preprocessing_notes=notes
        )
