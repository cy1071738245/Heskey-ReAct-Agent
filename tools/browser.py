from playwright.async_api import async_playwright

from core.types import BaseTool


class BrowserTool(BaseTool):
    name: str = "browser"
    description: str = (
        "Interacts with a web page in a real browser (like a user). "
        "Use this for end-to-end testing after starting the frontend server. "
        "It can navigate to a URL, take a screenshot, and check for text content."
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
                "description": "The path to save the screenshot. Used with 'screenshot'."
            }
        },
        "required": ["url", "action"],
    }

    async def run(self, url: str, action: str, expected_text: str = None, screenshot_path: str = None) -> str:
        """
        Uses Playwright to perform browser-based actions.
        """
        print(f"\n--- BROWSER TOOL: Performing '{action}' on {url} ---")
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch()
                page = await browser.new_page()
                await page.goto(url, wait_until="networkidle")

                if action == "screenshot":
                    if not screenshot_path: return "Error: screenshot_path is required for screenshot action."
                    await page.screenshot(path=screenshot_path)
                    await browser.close()
                    return f"Screenshot saved to {screenshot_path}."

                if action == "check_content":
                    if not expected_text: return "Error: expected_text is required for check_content action."

                    # 获取页面上的所有文本内容
                    content = await page.content()

                    # 检查控制台是否有错误
                    console_errors = []
                    page.on("console", lambda msg: console_errors.append(msg.text()) if msg.type == "error" else None)

                    # 重新加载一次以捕获初始化错误
                    await page.reload(wait_until="networkidle")

                    if console_errors:
                        await browser.close()
                        return f"❌ Verification Failed! Browser console errors detected: \n" + "\n".join(console_errors)

                    if expected_text in content:
                        await browser.close()
                        return f"✅ Verification Succeeded! Found expected text '{expected_text}' on the page."
                    else:
                        await browser.close()
                        return (
                            f"❌ Verification Failed! Did not find expected text '{expected_text}' on the page. "
                            "The page might be blank or showing an error."
                        )

                await browser.close()
                return "Error: Unknown browser action."
        except Exception as e:
            return f"An error occurred while using the browser tool: {e}"
