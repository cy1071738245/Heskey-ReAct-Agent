from core.types import BaseTool


class TerminateTool(BaseTool):
    name = "terminate"
    description = "Call this to signal that the user's request has been fully completed. Use it as the very last step."
    parameters = {
        "type": "object",
        "properties": {
            "final_message": {
                "type": "string",
                "description": "The final summary message for the user."
            }
        },
        "required": ["final_message"]
    }

    async def run(self, final_message: str = "Task completed successfully.") -> str:
        # 它只返回最终消息。状态变更的职责完全交给了ActionNode。
        print(f"Termination signal received. Final output: {final_message}")
        return final_message
