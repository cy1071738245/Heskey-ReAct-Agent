import os
import time
from typing import Optional, List, Dict, Any

from playwright.async_api import async_playwright, ConsoleMessage

from core.types import BaseTool


class BrowserTool(BaseTool):
    name: str = "browser"
    description: str = (
        "Interacts with a web page in a real browser (like a user). "
        "Use this for final end-to-end verification. It can check for page content, "
        "detect critical JavaScript errors in the developer console, get console logs, "
        "and take screenshots for debugging."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "description": "The URL to navigate to, e.g., 'http://localhost:5173'."
            },
            "action": {
                "type": "string",
                "enum": [
                    "check_content",
                    "screenshot",
                    "get_console_logs"
                ],
                "description": "The action to perform on the page."
            },
            "expected_text": {
                "type": "string",
                "description": "The text content to check for on the page. Used with 'check_content'."
            },
            "screenshot_path": {
                "type": "string",
                "description": "The relative path within the workspace to save the screenshot. Used with 'screenshot'."
            },
            "wait_time": {
                "type": "integer",
                "description": "Time in milliseconds to wait before capturing console logs. Default is 3000ms. Used with 'get_console_logs'."
            }
        },
        "required": ["url", "action"],
    }

    _work_dir: str

    def __init__(self, work_dir: str = "workspace"):
        """Initializes the BrowserTool, ensuring the workspace exists."""
        self._work_dir = os.path.abspath(work_dir)
        os.makedirs(self._work_dir, exist_ok=True)

    def _get_safe_path(self, path: str) -> str:
        """Ensures the screenshot path is within the sandboxed workspace."""
        absolute_path = os.path.abspath(os.path.join(self._work_dir, path))
        if not absolute_path.startswith(self._work_dir):
            raise PermissionError(f"Path '{path}' is outside the allowed workspace.")
        return absolute_path

    async def run(
            self,
            url: str,
            action: str,
            expected_text: Optional[str] = None,
            screenshot_path: Optional[str] = None,
            wait_time: Optional[int] = None
    ) -> str:
        """
        Uses Playwright to perform browser-based actions with enhanced error detection and console logging.
        """
        print(f"\n--- BROWSER TOOL: Performing '{action}' on {url} ---")

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch()
                page = await browser.new_page()

                # pageerror事件能捕获到未处理的JS异常，比console.error更底层、更可靠
                page_errors: List[str] = []
                page.on("pageerror", lambda exc: page_errors.append(str(exc)))

                console_messages: List[Dict[str, Any]] = []

                def handle_console_message(msg: ConsoleMessage):
                    # 捕获所有类型的控制台消息
                    message_info = {
                        "type": msg.type,
                        "text": msg.text,
                        "timestamp": time.strftime("%H:%M:%S", time.localtime())
                    }
                    console_messages.append(message_info)

                    # 根据消息类型使用不同的前缀显示
                    prefix = {
                        "log": "📝",
                        "info": "ℹ️",
                        "warn": "⚠️",
                        "error": "❌",
                        "debug": "🐛"
                    }.get(msg.type, "📄")

                    print(f" - [{prefix} Console {msg.type.upper()}]: {msg.text}")

                page.on("console", handle_console_message)

                try:
                    # 'domcontentloaded' 更快，如果页面有持续的网络请求，'networkidle'可能会超时
                    await page.goto(url, wait_until="domcontentloaded", timeout=20000)  # 20秒超时
                    await page.wait_for_timeout(1000)

                    if page_errors:
                        error_summary = "\n".join(page_errors)
                        return (f"❌ Critical Page Error! A JavaScript exception occurred during page load.\n\n"
                                f"Exception Details: \n{error_summary}")
                except Exception as e:
                    # 返回清晰的导航失败信息
                    return (
                        f"❌ Verification Failed! Could not navigate to the URL '{url}'. "
                        f"The server might not be running or is unresponsive. Error: {e}"
                    )

                # --- 执行具体动作 ---
                if action == "screenshot":
                    if not screenshot_path:
                        return "Error: screenshot_path is required for screenshot action."

                    safe_path = self._get_safe_path(screenshot_path)
                    os.makedirs(os.path.dirname(safe_path), exist_ok=True)
                    await page.screenshot(path=safe_path)
                    return f"Screenshot of '{url}' saved to '{screenshot_path}'."

                elif action == "get_console_logs":
                    # 等待指定时间以捕获所有控制台输出
                    wait_duration = wait_time if wait_time is not None else 3000
                    await page.wait_for_timeout(wait_duration)

                    if not console_messages:
                        return f"📋 Console Logs: No console messages found after waiting {wait_duration}ms."

                    # 格式化控制台消息输出
                    formatted_logs = []
                    for msg in console_messages:
                        icon = {
                            "log": "📝",
                            "info": "ℹ️",
                            "warn": "⚠️",
                            "error": "❌",
                            "debug": "🐛"
                        }.get(msg["type"], "📄")

                        formatted_logs.append(f"[{msg['timestamp']}] {icon} {msg['type'].upper()}: {msg['text']}")

                    logs_output = "\n".join(formatted_logs)
                    return f"📋 Console Logs from '{url}' (waited {wait_duration}ms):\n\n{logs_output}"

                elif action == "check_content":
                    if not expected_text:
                        return "Error: expected_text is required for check_content action."

                    # 在页面加载后，给一点时间让异步错误浮现
                    await page.wait_for_timeout(1000)  # 等待1秒

                    # 分离错误和其他消息
                    error_messages = [msg for msg in console_messages if msg["type"] == "error"]

                    if error_messages:
                        error_summary = "\n".join([f"[{msg['timestamp']}] {msg['text']}" for msg in error_messages[:5]])
                        return (f"❌ Verification Failed! Found critical errors in the browser's developer console.\n\n"
                                f"Console Errors: \n{error_summary}")

                    # 只有在没有console错误后，才检查页面内容
                    page_content = await page.content()
                    if expected_text in page_content:
                        # 如果有非错误的控制台消息，也显示出来
                        non_error_messages = [msg for msg in console_messages if msg["type"] != "error"]
                        console_info = ""
                        if non_error_messages:
                            formatted_msgs = []
                            for msg in non_error_messages[-5:]:  # 显示最后5条
                                icon = {"log": "📝", "info": "ℹ️", "warn": "⚠️", "debug": "🐛"}.get(msg["type"], "📄")
                                formatted_msgs.append(
                                    f"[{msg['timestamp']}] {icon} {msg['type'].upper()}: {msg['text']}")
                            console_info = f"\n\n📋 Recent Console Output: \n" + "\n".join(formatted_msgs)

                        return f"✅ Verification Succeeded! Found expected text '{expected_text}' on the page.{console_info}"
                    else:
                        # 如果文本未找到，截图以帮助Agent调试
                        debug_screenshot_path = os.path.join("docs", f"debug_screenshot_{int(time.time())}.png")
                        await page.screenshot(path=self._get_safe_path(debug_screenshot_path))
                        return (
                            f"❌ Verification Failed! Did not find expected text '{expected_text}'. "
                            f"The page might be blank or showing an error. "
                            f"A debug screenshot has been saved to '{debug_screenshot_path}' for analysis."
                        )

                # 如果动作未知
                return f"Error: Unknown browser action '{action}'."

        except PermissionError as e:
            return f"Error: {e}"
        except Exception as e:
            return f"An unexpected error occurred in the browser tool: {e}"
        finally:
            if browser and browser.is_connected():
                await browser.close()
