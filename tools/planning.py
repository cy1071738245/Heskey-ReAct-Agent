from typing import Any

from core.plan_manager import PlanManager
from core.types import BaseTool

PLANNING_TOOL_PARAMETERS = {
    "type": "object",
    "properties": {
        "command": {
            "description": "The specific planning command to execute. This is the primary action selector.",
            "type": "string",
            "enum": [
                "create",  # Creates a new plan from scratch.
                "get",  # Retrieves the full details of the current active plan.
                "get_next_step",  # Gets the next single step that is pending execution.
                "mark_step",  # Updates the status and result of a specific step.
                "insert",  # Inserts a new step after a given step_id and renumbers subsequent steps.
                "update",  # Modifies the overall plan or a specific step's description.
                "list",  # (Future use) Lists all available plans.
                "delete",  # (Future use) Deletes a plan.
            ],
        },

        # --- Parameters for 'create' command ---
        "title": {
            "type": "string",
            "description": "The overall title for a new plan. Required for 'create'."
        },
        "user_request": {
            "type": "string",
            "description": "The original user request for context. Required for 'create'."
        },
        "steps": {
            "type": "array",
            "items": {"type": "string"},
            "description": "A list of concise, imperative strings describing the plan steps. Required for 'create'."
        },

        # --- Parameters for step-specific commands ('mark_step', 'update', 'delete', 'insert') ---
        "step_id": {
            "type": "integer",
            "description": "The numerical ID of the step to operate on. "
                           "Used with 'mark_step', 'update', 'delete', 'insert'."
        },
        "status": {
            "type": "string",
            "description": "The new status for a step, typically used with 'mark_step'.",
            "enum": [
                "not_started",  # Corresponds to '[ ]' in the prompt
                "in_progress",  # Corresponds to '[->]' in the prompt
                "completed",  # Corresponds to '[✓]' in the prompt
                "failed"  # Corresponds to when a tool execution fails
            ]
        },
        "result": {
            "type": "string",
            "description": "The observation or output from executing a step, recorded with 'mark_step'."
        },

        "detailed_result": {
            "type": "string",
            "description": "Detailed execution information or logs for a step, "
                           "recorded with 'mark_step' for debugging or analysis."
        },

        # --- Parameters for 'update' command ---
        "plan_title": {
            "type": "string",
            "description": "A new title for the entire plan. Used with 'update'."
        },
        "step_description": {
            "type": "string",
            "description": "A new description for a specific step. Used with 'update'、'insert'."
        }
    },
    "required": ["command"],
}


# 2. 实现工具类
class PlanningTool(BaseTool):
    name: str = "planning"
    description: str = "Manages the entire lifecycle of a task plan, including creation, " \
                       "status tracking, and step-by-step progression."
    parameters: dict = PLANNING_TOOL_PARAMETERS

    def __init__(self, plan_manager: PlanManager):
        self.plan_manager = plan_manager

    async def run(self, command: str, **kwargs: Any) -> str:
        """
        Dynamically dispatches the command to the corresponding method in PlanManager.
        """
        print(f"\n--- PLANNING TOOL: Executing command '{command}' ---")
        try:
            # 使用getattr动态调用PlanManager中与command同名的方法
            method_to_call = getattr(self.plan_manager, command)
            return method_to_call(**kwargs)
        except AttributeError:
            return f"Error: The command '{command}' is not a valid method of PlanManager."
        except Exception as e:
            return f"An error occurred while executing command '{command}': {e}"
