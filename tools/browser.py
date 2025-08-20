import os
import time
from typing import Optional, List

from playwright.async_api import async_playwright, ConsoleMessage

from core.types import BaseTool


class BrowserTool(BaseTool):
    name: str = "browser"
    description: str = (
        "Interacts with a web page in a real browser (like a user). "
        "Use this for final end-to-end verification. It can check for page content, "
        "detect critical JavaScript errors in the developer console, and take screenshots for debugging."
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
                "enum": ["check_content", "screenshot"],
                "description": "The action to perform on the page."
            },
            "expected_text": {
                "type": "string",
                "description": "The text content to check for on the page. Used with 'check_content'."
            },
            "screenshot_path": {
                "type": "string",
                "description": "The relative path within the workspace to save the screenshot. Used with 'screenshot'."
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
            screenshot_path: Optional[str] = None
    ) -> str:
        """
        Uses Playwright to perform browser-based actions with enhanced error detection.
        """
        print(f"\n--- BROWSER TOOL: Performing '{action}' on {url} ---")

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch()
                page = await browser.new_page()

                console_errors: List[str] = []

                def handle_console_message(msg: ConsoleMessage):
                    # 只关心 'error' 类型的日志
                    if msg.type == "error":
                        print(f" - [Browser Console Error]: {msg.text}")
                        console_errors.append(msg.text)

                page.on("console", handle_console_message)

                try:
                    # 'domcontentloaded' 更快，如果页面有持续的网络请求，'networkidle'可能会超时
                    await page.goto(url, wait_until="domcontentloaded", timeout=20000)  # 20秒超时
                except Exception as e:
                    await browser.close()
                    # 返回清晰的导航失败信息
                    return (
                        f"❌ Verification Failed! Could not navigate to the URL '{url}'. "
                        f"The server might not be running or is unresponsive. Error: {e}"
                    )

                # --- 执行具体动作 ---
                if action == "screenshot":
                    if not screenshot_path:
                        await browser.close()
                        return "Error: screenshot_path is required for screenshot action."

                    safe_path = self._get_safe_path(screenshot_path)
                    os.makedirs(os.path.dirname(safe_path), exist_ok=True)
                    await page.screenshot(path=safe_path)
                    await browser.close()
                    return f"Screenshot of '{url}' saved to '{screenshot_path}'."

                elif action == "check_content":
                    if not expected_text:
                        await browser.close()
                        return "Error: expected_text is required for check_content action."

                    # 在页面加载后，给一点时间让异步错误浮现
                    await page.wait_for_timeout(1000)  # 等待1秒

                    if console_errors:
                        error_summary = "\n".join(console_errors[:5])  # 只显示前5条
                        await browser.close()
                        return (f"❌ Verification Failed! Found critical errors in the browser's developer console.\n\n"
                                f"Console Errors: \n{error_summary}")

                    # 只有在没有console错误后，才检查页面内容
                    page_content = await page.content()
                    if expected_text in page_content:
                        await browser.close()
                        return f"✅ Verification Succeeded! Found expected text '{expected_text}' on the page."
                    else:
                        # 如果文本未找到，截图以帮助Agent调试
                        debug_screenshot_path = os.path.join("docs", f"debug_screenshot_{int(time.time())}.png")
                        await page.screenshot(path=self._get_safe_path(debug_screenshot_path))
                        await browser.close()
                        return (
                            f"❌ Verification Failed! Did not find expected text '{expected_text}'. "
                            f"The page might be blank or showing an error. "
                            f"A debug screenshot has been saved to '{debug_screenshot_path}' for analysis."
                        )

                # 如果动作未知
                await browser.close()
                return f"Error: Unknown browser action '{action}'."

        except PermissionError as e:
            return f"Error: {e}"
        except Exception as e:
            return f"An unexpected error occurred in the browser tool: {e}"
