import json
import os
from typing import Optional

from core.types import BaseTool
from tools.shell import ShellTool


class TestingTool(BaseTool):
    name: str = "testing"
    description: str = (
        "Runs tests using pytest and provides a structured summary of the results. "
        "Use this after writing or modifying code to verify its correctness. "
        "It automatically discovers and runs tests in the workspace."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "target": {
                "type": "string",
                "description": "Optional. A specific test file or directory to run. E.g., 'backend/tests'. "
                               "If not provided, runs all tests.",
            },
            "python_path": {
                "type": "string",
                "description": "Optional. The path to the Python executable in the virtual environment to use. "
                               "E.g., 'backend/venv/bin/python3'. Defaults to auto-detected virtual environment."
            },
            "pytest_args": {
                "type": "string",
                "description": "Optional. "
                               "A string of additional arguments to pass to pytest, e.g., '-k my_test_function -v'.",
            },
            "raw_output": {
                "type": "boolean",
                "description": "Optional. If True (recommended), return complete raw shell output without formatting, "
                               "truncation, or filtering. This preserves all error details, tracebacks, and context "
                               "needed for effective problem diagnosis and resolution. If False, return a formatted "
                               "summary that may omit important debugging information. Defaults to True.",
                "default": True
            }
        },
        "required": [],  # All parameters are optional
    }

    _work_dir: str
    _shell_tool: ShellTool

    def __init__(self, work_dir: str = "workspace"):
        """
        Initializes the TestingTool.

        Args:
            work_dir: The root directory where tests will be run.
        """
        self._work_dir = os.path.abspath(work_dir)
        if not os.path.isdir(self._work_dir):
            os.makedirs(self._work_dir, exist_ok=True)

        # 创建ShellTool实例用于执行命令
        self._shell_tool = ShellTool(work_dir=work_dir)

    def _build_pytest_command(
            self,
            target: Optional[str] = None,
            python_path: Optional[str] = None,
            pytest_args: Optional[str] = None
    ) -> str:
        """
        构建pytest命令字符串。

        Args:
            target: 测试目标
            python_path: Python可执行文件路径
            pytest_args: 额外的pytest参数

        Returns:
            str: 完整的pytest命令
        """
        # 构建基础命令
        if python_path:
            # 验证python_path是否安全和有效
            safe_python_path = os.path.abspath(os.path.join(self._work_dir, python_path))
            if not safe_python_path.startswith(self._work_dir) or not os.path.isfile(safe_python_path):
                raise ValueError(f"Invalid python_path '{python_path}': not found or outside workspace")
            command_parts = [python_path, "-m", "pytest"]
        else:
            # 让ShellTool自动处理虚拟环境检测
            command_parts = ["python", "-m", "pytest"]

        # 添加目标
        if target:
            target_path = os.path.join(self._work_dir, target)
            if not os.path.exists(target_path):
                raise ValueError(f"Target '{target}' does not exist")
            command_parts.append(target)

        # 添加额外参数
        if pytest_args:
            command_parts.extend(pytest_args.split())

        return " ".join(command_parts)

    async def run(
            self,
            target: Optional[str] = None,
            python_path: Optional[str] = None,
            pytest_args: Optional[str] = None,
            raw_output: bool = True
    ) -> str:
        """
        Executes tests using pytest and returns a summary.
        Now delegates to ShellTool for proper virtual environment handling.

        Args:
            target: Optional test target
            python_path: Optional python executable path
            pytest_args: Optional additional pytest arguments
            raw_output: If True, return raw output; if False, return formatted summary
        """
        print(f"\n--- TESTING TOOL: Running tests ---")

        try:
            # 构建pytest命令
            base_pytest_command = self._build_pytest_command(target, python_path, pytest_args)
            if base_pytest_command.startswith("PYTHONPATH="):
                pytest_command = base_pytest_command
            else:
                pytest_command = f"PYTHONPATH=. {base_pytest_command}"

            print(f" - Constructed pytest command: {pytest_command}")

            # 如果要原始输出，不使用JSON报告
            if raw_output:
                print(f" - Raw output mode: returning complete shell output for better error analysis")
                # 直接执行命令并返回原始输出
                result_output = await self._shell_tool.run(command=pytest_command, timeout=120)
                return self._prepare_raw_output(result_output)
            else:
                # 使用格式化输出模式
                print(f" - Formatted output mode: processing test results")

                # 检查是否可以使用JSON报告
                json_report_available = await self._check_json_report_plugin()

                if json_report_available:
                    report_file = ".pytest_report.json"
                    pytest_command += f" --json-report --json-report-file={report_file}"
                    print(f" - JSON reporting enabled, output file: {report_file}")

                # 使用ShellTool执行命令（它会自动处理虚拟环境）
                print(f" - Delegating execution to ShellTool...")
                result_output = await self._shell_tool.run(command=pytest_command, timeout=120)

                # 处理结果
                if json_report_available:
                    return await self._parse_json_report_from_shell_output(result_output)
                else:
                    return self._parse_shell_output(result_output)

        except ValueError as e:
            return f"Error: {e}"
        except Exception as e:
            return f"An unexpected error occurred during testing: {e}"

    async def _check_json_report_plugin(self) -> bool:
        """检查是否安装了pytest-json-report插件"""
        try:
            # 使用ShellTool来检查插件
            help_output = await self._shell_tool.run("python -m pytest --help", timeout=10)
            return "--json-report" in help_output
        except Exception:
            return False

    async def _parse_json_report_from_shell_output(self, shell_output: str) -> str:
        """
        从ShellTool的输出中解析JSON报告。

        Args:
            shell_output: ShellTool返回的输出

        Returns:
            str: 格式化的测试报告
        """
        report_file = ".pytest_report.json"
        report_path = os.path.join(self._work_dir, report_file)

        try:
            if not os.path.exists(report_path):
                return (f"Test execution completed but no JSON report was generated.\n\n"
                        f"Shell output: \n{shell_output}")

            with open(report_path, 'r') as f:
                report = json.load(f)

            return self._summarize_json_report(report)
        except json.JSONDecodeError as e:
            return (f"Error parsing JSON report: {e}\n\n"
                    f"Shell output: \n{shell_output}")
        except Exception as e:
            return (f"Error reading JSON report: {e}\n\n"
                    f"Shell output: \n{shell_output}")
        finally:
            # 清理报告文件
            if os.path.exists(report_path):
                try:
                    os.remove(report_path)
                except Exception:
                    pass  # 忽略清理错误

    def _parse_shell_output(self, shell_output: str) -> str:
        """
        解析ShellTool返回的标准pytest输出。

        Args:
            shell_output: ShellTool返回的输出

        Returns:
            str: 格式化的测试摘要
        """
        # 检查是否是错误输出（以"Command execution error"开头）
        if shell_output.startswith("Command execution error"):
            return f"Test execution failed: \n{shell_output}"

        # 处理正常的pytest输出
        lines = shell_output.split('\n')

        # 查找测试结果行
        test_result_line = ""
        failed_tests = []
        error_details = []
        collecting_failure = False

        for line in lines:
            if "failed" in line and "passed" in line:
                test_result_line = line
            elif line.startswith("FAILED "):
                failed_tests.append(line.replace("FAILED ", ""))
            elif line.startswith("ERROR "):
                failed_tests.append(line.replace("ERROR ", ""))
            elif "FAILURES" in line or "ERRORS" in line:
                collecting_failure = True
            elif collecting_failure and line.startswith("E   "):
                error_details.append(line.replace("E   ", ""))

        # 构建摘要
        if "failed" in test_result_line:
            summary = f"Test Run Summary: \n{test_result_line}\n"

            if failed_tests:
                summary += f"\n--- Failed Tests ---\n"
                for test in failed_tests[:3]:  # 只显示前3个失败测试
                    summary += f"- {test}\n"

            if error_details:
                summary += f"\n--- Key Error Messages ---\n"
                for error in error_details[:5]:  # 只显示前5个错误消息
                    summary += f"- {error}\n"

        elif "passed" in test_result_line:
            summary = f"✅ All tests passed!\n{test_result_line}"
        elif "collected 0 items" in shell_output:
            if "error" in shell_output.lower():
                summary = f"Test Result: No tests found due to collection errors.\n\nError details: \n{shell_output[:500]}"
            else:
                summary = "Test Result: No tests were found."
        else:
            summary = f"Test execution completed with unknown status: \n{shell_output[:500]}"

        return summary

    def _summarize_json_report(self, report: dict) -> str:
        """解析JSON报告并创建摘要"""
        summary = report.get("summary", {})
        total_tests = summary.get("total", 0)

        if total_tests == 0:
            # 检查是否有收集错误
            collectors = report.get("collectors", [])
            for collector in collectors:
                if collector.get("outcome") == "failed":
                    error_msg = collector.get("longrepr", "")
                    if error_msg:
                        return (f"Test Result: Collection Error\n\n"
                                f"Failed to collect tests due to errors in the code.\n\n"
                                f"Error details: \n{error_msg}")
            return "Test Result: No tests were found."

        passed_count = len(summary.get("passed", []))
        failed_count = len(summary.get("failed", []))
        error_count = len(summary.get("error", []))

        # 构建摘要头部
        summary_str = (
            f"Test Run Summary:\n"
            f"- Total Tests: {total_tests}\n"
            f"- ✅ Passed: {passed_count}\n"
            f"- ❌ Failed: {failed_count}\n"
            f"- 💥 Errored: {error_count}\n"
        )

        # 如果有失败或错误，提取详细信息
        if failed_count > 0 or error_count > 0:
            summary_str += "\n--- Failure & Error Details ---\n"

            # 提取测试中的失败详情
            for test in report.get("tests", []):
                if test.get("outcome") == "failed":
                    test_name = test.get("nodeid")
                    error_message = test.get("call", {}).get("longrepr")
                    summary_str += (
                        f"\nFAILED TEST: {test_name}\n"
                        f"Error Message: \n"
                        f"```\n{error_message}\n```\n"
                    )
                elif test.get("outcome") == "error" and test.get("when") != "teardown":
                    test_name = test.get("nodeid")
                    error_message = test.get("call", {}).get("longrepr")
                    summary_str += (
                        f"\nERRORED TEST: {test_name}\n"
                        f"Error Message: \n"
                        f"```\n{error_message}\n```\n"
                    )

        else:
            summary_str += "\nConclusion: All tests passed successfully! The code is likely correct."

        return summary_str

    def _prepare_raw_output(self, shell_output: str) -> str:
        """
        准备原始输出，只进行最基本的清理，保留所有重要信息

        Args:
            shell_output: ShellTool返回的原始输出

        Returns:
            str: 清理但保持完整的输出
        """
        if shell_output.startswith("**[COMMAND_FAILED]**"):
            # 如果是，我们知道pytest命令本身就没能正常产生测试结果
            # 这通常意味着环境问题、依赖问题或命令语法错误
            # 我们将ShellTool的通用错误报告，包装成一个更具体的“测试执行失败”报告
            return (
                f"**[TEST_EXECUTION_FAILED]**\n\n"
                f"The `pytest` command failed to execute properly. This is likely due to an environment issue "
                f"The test run did not complete, so there are no test results to analyze.\n\n"
                f"**Root Cause Analysis (from ShellTool):**\n"
                f"{shell_output}"
            )
        return shell_output
