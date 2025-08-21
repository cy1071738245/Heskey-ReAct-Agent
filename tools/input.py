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
        human_response = input("Your response (y/n, or provide information): ")
        return f"Human responded: '{human_response}'"
