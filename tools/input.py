import asyncio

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
        try:
            human_response = await asyncio.to_thread(input, "Your response (y/n, or provide information): ")
            return f"Human responded: '{human_response}'"
        except (EOFError, KeyboardInterrupt):
            # 用户可能通过 Ctrl+D (EOF) 或 Ctrl+C (KeyboardInterrupt) 中断了输入
            print("\nHuman input interrupted.")
            return "Human input was cancelled."
        except Exception as e:
            # 捕获其他潜在错误
            print(f"An error occurred during human input: {e}")
            return f"Error during human input: {e}"
