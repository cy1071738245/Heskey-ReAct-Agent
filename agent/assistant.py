from agent.planning_agent import PlanningAgent
from prompts.templates import PlanningSystemPromptConfig


class Assistant(PlanningAgent):

    def __init__(
            self,
            llm,
            additional_tools=None,
            plan_output_file: str = None
    ):
        super().__init__(
            llm,
            PlanningSystemPromptConfig(role_definition="你是一个智能问答助手"),
            additional_tools,
            plan_output_file
        )
