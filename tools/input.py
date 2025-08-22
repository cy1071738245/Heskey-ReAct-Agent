import os
import sys

from core.types import BaseTool


class HumanInputTool(BaseTool):
    name: str = "human_input"
    description: str = "Asks a human for input or confirmation. Use this when you need help or authorization."
    parameters: dict = {
        "type": "object",
        "properties": {
            "question": {
                "type": "string",
                "description": "The question or instruction to ask the human."
            }
        },
        "required": ["question"]
    }

    async def run(self, question: str) -> str:
        print("\n\n" + "=" * 50)
        print("🤖 Agent requires human intervention...")
        print(f"Question/Instruction: {question}")
        print("=" * 50)

        # 检查是否在交互式环境中
        if not HumanInputTool._is_interactive_environment():
            print("⚠️ Non-interactive environment detected.")
            print("💡 Since direct input is not available, defaulting to DENY for security.")
            print("   To authorize dangerous commands, please run in an interactive terminal.")
            return "Human input not available in non-interactive environment - defaulting to denial."

        try:
            # 尝试直接使用input()而不是asyncio.to_thread
            # 这样可以更好地处理IDE环境
            print("Waiting for your input... (you can type 'y', 'n', or provide other information)")
            human_response = input("Your response: ").strip()

            if human_response:
                return f"Human responded: '{human_response}'"
            else:
                return "Human provided empty response."

        except (EOFError, KeyboardInterrupt):
            # 用户可能通过 Ctrl+D (EOF) 或 Ctrl+C (KeyboardInterrupt) 中断了输入
            print("\nHuman input interrupted.")
            return "Human input was cancelled."
        except Exception as e:
            # 捕获其他潜在错误
            print(f"An error occurred during human input: {e}")
            return f"Error during human input: {e}"

    @staticmethod
    def _is_interactive_environment() -> bool:
        """检测当前是否运行在交互式环境中"""
        # 检查标准输入是否连接到终端
        if not sys.stdin.isatty():
            return False

        # 检查标准输出是否连接到终端
        if not sys.stdout.isatty():
            return False

        # 检查是否有DISPLAY环境变量（Linux/Mac GUI环境）
        if os.name != 'nt' and not os.environ.get('DISPLAY') and not os.environ.get('TERM'):
            return False

        return True
