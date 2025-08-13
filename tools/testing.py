import json
import os
import subprocess
from typing import Optional

from core.types import BaseTool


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
                "description": "Optional. A specific test file or directory to run. E.g., 'tests/test_api.py'. "
                               "If not provided, runs all tests.",
            },
            "pytest_args": {
                "type": "string",
                "description": "Optional. "
                               "A string of additional arguments to pass to pytest, e.g., '-k my_test_function -v'.",
            }
        },
        "required": [],  # All parameters are optional
    }

    _work_dir: str

    def __init__(self, work_dir: str = "workspace"):
        """
        Initializes the TestingTool.

        Args:
            work_dir: The root directory where tests will be run.
        """
        self._work_dir = os.path.abspath(work_dir)
        if not os.path.isdir(self._work_dir):
            os.makedirs(self._work_dir, exist_ok=True)

    async def run(self, target: Optional[str] = None, pytest_args: Optional[str] = None) -> str:
        """
        Executes tests using pytest and returns a summary.
        """
        print(f"\n--- TESTING TOOL: Running tests ---")

        execution_dir = self._work_dir
        command_target = target

        if target:
            # 如果提供了target，我们将尝试在包含该文件的目录中运行测试
            target_path = os.path.join(self._work_dir, target)
            if os.path.isfile(target_path):
                # 如果target是一个文件，执行目录就是它所在的文件夹
                execution_dir = os.path.dirname(target_path)
                # 此时，命令中的target应该只是文件名
                command_target = os.path.basename(target_path)
            elif os.path.isdir(target_path):
                # 如果target是一个目录，执行目录就是它本身
                execution_dir = target_path
                command_target = None  # pytest会自动发现目录下的测试
            else:
                return f"Error: The specified target '{target}' does not exist."

        # 构建pytest命令，增加--json-report参数来获取结构化输出，先确保 pytest-json-report 这个插件被安装
        command = ["pytest"]
        if command_target:
            command.append(command_target)
        if pytest_args:
            command.extend(pytest_args.split())

        # 增加关键参数以生成JSON报告
        report_file = ".pytest_report.json"
        command.extend(["--json-report", f"--json-report-file={report_file}"])

        command_str = " ".join(command)
        print(f" - Executing command: {command_str} in '{execution_dir}'")

        try:
            # 执行测试命令
            result = subprocess.run(
                command_str,
                shell=True,
                capture_output=True,
                text=True,
                cwd=execution_dir,
                timeout=60
            )

            # 读取JSON报告文件
            report_path = os.path.join(execution_dir, report_file)
            if not os.path.exists(report_path):
                return f"Test execution failed. No report was generated. Stderr: \n{result.stderr}"

            with open(report_path, 'r') as f:
                report = json.load(f)

            # 解析报告并生成摘要
            return self._summarize_report(report)

        except subprocess.TimeoutExpired:
            return f"Error: Test run timed out after 120 seconds."
        except Exception as e:
            return f"An unexpected error occurred during testing: {e}"
        finally:
            # 清理报告文件
            report_path = os.path.join(execution_dir, report_file)
            if os.path.exists(report_path):
                os.remove(report_path)

    def _summarize_report(self, report: dict) -> str:
        """
        Parses the JSON report from pytest and creates a concise summary for the AI.
        """
        summary = report.get("summary", {})
        total_tests = summary.get("total", 0)

        if total_tests == 0:
            return "Test Result: No tests were found."

        passed_count = len(summary.get("passed", []))
        failed_count = len(summary.get("failed", []))
        error_count = len(summary.get("error", []))

        # 构建摘要头部
        summary_str = (
            f"Test Run Summary: \n"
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
                elif test.get("outcome") == "error" and test.get("when") != "teardown":  # 忽略清理阶段的错误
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
