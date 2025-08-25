import json
import os
import subprocess
from dataclasses import dataclass
from typing import Literal, Optional, Dict, List, Tuple

from core.types import BaseTool


@dataclass
class LinterResult:
    """Linter执行结果的结构化数据"""
    success: bool
    issues_found: bool
    message: str
    raw_output: str
    issues_count: int = 0


# 项目根目录查找策略配置
@dataclass
class ProjectRootStrategy:
    """项目根目录查找策略"""
    markers: List[str]  # 项目标识文件列表，按优先级排序
    max_depth: int = 10  # 向上查找的最大深度
    require_any: bool = True  # True: 找到任一标识文件即可，False: 必须找到所有


# 定义我们支持的语言和对应的linter配置
LINTER_CONFIG = {
    "python": {
        "command": ["flake8", "--max-line-length=120", "{file_path}"],
        "install_check": ["flake8", "--version"],
        "install_command": "pip install flake8",
        "config_files": [".flake8", "setup.cfg", "tox.ini"],
        "description": "Python code style checker",
        "project_root_strategy": ProjectRootStrategy(
            markers=["pyproject.toml", "setup.py", "requirements.txt", ".git", "Pipfile"],
            max_depth=8
        )
    },
    "java": {
        "command": ["checkstyle", "-c", "checkstyle.xml", "{file_path}"],
        "install_check": ["checkstyle", "--version"],
        "install_command": "Download from https://checkstyle.org",
        "description": "Java code style checker",
        "project_root_strategy": ProjectRootStrategy(
            markers=["pom.xml", "build.gradle", "build.gradle.kts", ".git"],
            max_depth=8
        )
    },
    "javascript": {
        "command": ["npx", "eslint", "--format", "stylish", "{file_path}"],
        "install_check": ["npx", "eslint", "--version"],
        "install_command": "npm install eslint --save-dev",
        "config_files": [".eslintrc.js", ".eslintrc.json", ".eslintrc.yml", "package.json"],
        "description": "JavaScript code linter",
        "project_root_strategy": ProjectRootStrategy(
            markers=["package.json", ".git", "yarn.lock", "pnpm-lock.yaml"],
            max_depth=10
        )
    },
    "typescript": {
        "command": ["npx", "eslint", "--format", "stylish", "{file_path}"],
        "install_check": ["npx", "eslint", "--version"],
        "install_command": "npm install eslint @typescript-eslint/parser @typescript-eslint/eslint-plugin --save-dev",
        "config_files": [".eslintrc.js", ".eslintrc.json", ".eslintrc.yml", "package.json", "tsconfig.json"],
        "description": "TypeScript code linter",
        "project_root_strategy": ProjectRootStrategy(
            markers=["package.json", "tsconfig.json", ".git", "yarn.lock", "pnpm-lock.yaml"],
            max_depth=10
        )
    }
}

# 从配置中动态生成支持的语言列表
SupportedLanguage = Literal["python", "javascript", "typescript"]


class CodeLinterTool(BaseTool):
    name: str = "code_linter"
    description: str = (
        "Statically analyzes source code files for syntax errors, coding style issues, and other potential problems."
        "Automatically detects programming language based on file extension."
        "Supports Python, JavaScript, and TypeScript."
        "Try to run this tool after modifying files (supported language files) using `code_editor` to ensure code quality."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Relative path to the source code file to check (e.g. 'backend/main.py', 'frontend/src/App.tsx', 'utils/helper.js')"
            },
            "skip_dependency_check": {
                "type": "boolean",
                "description": "Whether to skip dependency checking (default: false)",
                "default": False
            }
        },
        "required": ["path"],
    }

    _work_dir: str
    _project_config: Dict = {}

    def __init__(self, work_dir: str = "workspace"):
        self._work_dir = os.path.abspath(work_dir)
        os.makedirs(self._work_dir, exist_ok=True)
        self._load_project_config()

    def _load_project_config(self) -> None:
        """加载项目级别的linter配置"""
        config_path = os.path.join(self._work_dir, '.linter-config.json')
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    self._project_config = json.load(f)
                print(f"📋 Loaded project linter config from {config_path}")
            except Exception as e:
                print(f"⚠️ Warning: Failed to load project config: {e}")
                self._project_config = {}
        else:
            self._project_config = {}

    async def run(self, path: str, skip_dependency_check: bool = False) -> str:
        """运行适当的linter检查指定文件"""
        print(f"\n🔍 CODE LINTER: 分析 '{path}'")

        try:
            # 路径安全检查
            safe_path = os.path.abspath(os.path.join(self._work_dir, path))
            if not safe_path.startswith(self._work_dir):
                return "❌ 错误: 文件路径超出工作目录范围。"

            if not os.path.isfile(safe_path):
                return f"❌ 错误: 文件 '{path}' 不存在。"

            # 语言检测
            language = self._get_language_from_path(path)
            if not language:
                supported_exts = [".py", ".js", ".jsx", ".mjs", ".ts", ".tsx"]
                return f"⚠️ 警告: 不支持的文件类型 '{path}'。支持的扩展名: {', '.join(supported_exts)}"

            print(f"📝 检测到语言: {language}")

            # 依赖检查
            if not skip_dependency_check:
                tool_available, check_message = self._check_tool_availability(language)
                if not tool_available:
                    return f"❌ 工具依赖检查失败: {check_message}"
                print(f"✅ 工具可用: {LINTER_CONFIG[language]['description']}")

            # 确定执行目录
            execution_dir = self._find_execution_directory(safe_path, language)

            # 构建命令
            command = self._build_command(language, safe_path)
            print(f"🚀 执行命令: {' '.join(command)}")
            print(f"📁 执行目录: {execution_dir}")

            # 执行linter（安全版本，不使用shell=True）
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=30,
                cwd=execution_dir
            )

            # 解析结果
            raw_output = result.stdout.strip() or result.stderr.strip()

            if result.returncode == 0 and not raw_output:
                return f"✅ Code review completed for '{path}': No issues found!"
            elif result.returncode == 0 and raw_output:
                # 某些linter即使没有错误也可能有输出（如统计信息）
                return f"✅ Code review completed for '{path}': No issues found!\n📋 Output: \n{raw_output}"
            else:
                # 有问题或错误
                issue_count, formatted_output = self._parse_linter_output(raw_output, language)

                if issue_count > 0:
                    return f"❌ Code review found {issue_count} issues in '{path}': \n\n{formatted_output}"
                else:
                    return f"❌ Code review failed for '{path}': \n{formatted_output}"

        except subprocess.TimeoutExpired:
            return f"⏰ Error: Code review timed out (30 seconds) - '{path}'"
        except subprocess.CalledProcessError as e:
            return f"❌ Error: Code review failed with exit code {e.returncode}: {e}"
        except Exception as e:
            return f"❌ Error: Code review encountered an unexpected error: {str(e)}"

    def _get_language_from_path(self, path: str) -> Optional[str]:
        """根据文件扩展名检测编程语言"""
        extension_map = {
            ".py": "python",
            ".js": "javascript",
            ".jsx": "javascript",  # React with JavaScript
            ".mjs": "javascript",  # ES modules
            ".ts": "typescript",
            ".tsx": "typescript",  # React with TypeScript
        }
        _, ext = os.path.splitext(path)
        return extension_map.get(ext.lower())

    def _check_tool_availability(self, language: str) -> Tuple[bool, str]:
        """检查linter工具是否可用"""
        config = LINTER_CONFIG[language]
        try:
            result = subprocess.run(
                config["install_check"],
                capture_output=True,
                text=True,
                timeout=10,
                cwd=self._work_dir
            )
            if result.returncode == 0:
                return True, "Tool available"
            else:
                return False, f"Tool not available. Install with: {config['install_command']}"
        except FileNotFoundError:
            return False, f"Tool not found. Install with: {config['install_command']}"
        except subprocess.TimeoutExpired:
            return False, "Tool check timed out"
        except Exception as e:
            return False, f"Tool check failed: {str(e)}"

    def _find_project_root(self, file_path: str, strategy: ProjectRootStrategy) -> Optional[str]:
        """通用的项目根目录查找方法"""
        current_dir = os.path.dirname(file_path)
        depth = 0

        while depth < strategy.max_depth and current_dir.startswith(self._work_dir):
            found_markers = []

            # 检查当前目录是否包含任何标识文件
            for marker in strategy.markers:
                marker_path = os.path.join(current_dir, marker)
                if os.path.exists(marker_path):
                    found_markers.append(marker)
                    # 如果只需要找到任一标识文件就返回
                    if strategy.require_any:
                        return current_dir

            # 如果需要所有标识文件都存在，检查是否满足条件
            if not strategy.require_any and len(found_markers) == len(strategy.markers):
                return current_dir

            # 向上一级目录继续查找
            parent_dir = os.path.dirname(current_dir)
            if parent_dir == current_dir:  # 到达根目录
                break
            current_dir = parent_dir
            depth += 1

        return None

    def _find_execution_directory(self, file_path: str, language: str) -> str:
        """为指定语言找到合适的执行目录"""
        config = LINTER_CONFIG[language]

        # 如果没有配置项目根查找策略，使用工作目录
        if "project_root_strategy" not in config:
            return self._work_dir

        strategy = config["project_root_strategy"]

        # 尝试查找项目根目录
        project_root = self._find_project_root(file_path, strategy)

        if project_root:
            print(f"🎯 找到项目根目录: {project_root}")
            return project_root
        else:
            print(f"⚠️ 未找到项目根目录标识文件 {strategy.markers}，使用工作目录")
            return self._work_dir

    def _parse_linter_output(self, output: str, language: str) -> Tuple[int, str]:
        """解析linter输出，提取问题数量和格式化信息"""
        if not output.strip():
            return 0, "No output from linter"

        lines = output.strip().split('\n')
        issue_count = 0

        # 简单的问题计数逻辑（不同linter格式不同）
        if language == "python":
            # flake8: file.py:line:col: code message
            issue_count = len([line for line in lines if ':' in line and any(c.isdigit() for c in line)])
        elif language in ["javascript", "typescript"]:
            # eslint通常会在最后一行显示总结
            for line in reversed(lines):
                if "problem" in line.lower() or "error" in line.lower() or "warning" in line.lower():
                    # 尝试提取数字
                    words = line.split()
                    for word in words:
                        if word.isdigit():
                            issue_count = int(word)
                            break
                    break

            # 如果没有找到总结，计算非空行
            if issue_count == 0:
                issue_count = len([line for line in lines if line.strip() and not line.startswith('✖')])

        return issue_count, output

    def _build_command(self, language: str, file_path: str) -> List[str]:
        """构建linter命令，支持项目配置覆盖"""
        base_config = LINTER_CONFIG[language]
        project_override = self._project_config.get(language, {})

        # 使用项目配置覆盖默认配置
        command_template = project_override.get("command", base_config["command"])

        # 替换文件路径占位符
        command = []
        for part in command_template:
            if "{file_path}" in part:
                command.append(part.format(file_path=file_path))
            else:
                command.append(part)

        return command

    def get_supported_languages(self) -> Dict[str, str]:
        """获取支持的语言列表和描述"""
        return {lang: config["description"] for lang, config in LINTER_CONFIG.items()}

    def get_project_root_info(self, language: str) -> Dict[str, any]:
        """获取指定语言的项目根查找策略信息"""
        config = LINTER_CONFIG.get(language, {})
        if "project_root_strategy" not in config:
            return {"strategy": "使用工作目录", "markers": [], "max_depth": 0}

        strategy = config["project_root_strategy"]
        return {
            "strategy": "查找项目根目录",
            "markers": strategy.markers,
            "max_depth": strategy.max_depth,
            "require_any": strategy.require_any
        }

    def analyze_project_structure(self, file_path: str) -> Dict[str, any]:
        """分析文件所在位置的项目结构信息"""
        safe_path = os.path.abspath(os.path.join(self._work_dir, file_path))
        language = self._get_language_from_path(file_path)

        result = {
            "file_path": file_path,
            "language": language,
            "analysis": {}
        }

        if not language:
            result["analysis"]["error"] = "不支持的文件类型"
            return result

        config = LINTER_CONFIG[language]
        if "project_root_strategy" not in config:
            result["analysis"]["execution_dir"] = self._work_dir
            result["analysis"]["strategy"] = "使用默认工作目录"
            return result

        strategy = config["project_root_strategy"]
        project_root = self._find_project_root(safe_path, strategy)

        result["analysis"] = {
            "strategy_markers": strategy.markers,
            "max_search_depth": strategy.max_depth,
            "project_root_found": project_root is not None,
            "project_root_path": project_root,
            "execution_directory": project_root or self._work_dir,
            "found_markers": self._get_found_markers(safe_path, strategy) if project_root else []
        }

        return result

    def _get_found_markers(self, file_path: str, strategy: ProjectRootStrategy) -> List[str]:
        """获取在项目根目录中找到的标识文件列表"""
        project_root = self._find_project_root(file_path, strategy)
        if not project_root:
            return []

        found_markers = []
        for marker in strategy.markers:
            marker_path = os.path.join(project_root, marker)
            if os.path.exists(marker_path):
                found_markers.append(marker)

        return found_markers
