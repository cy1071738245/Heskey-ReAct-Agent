import asyncio
import os

from agent.programming_agent import ProgrammingAgent
from core.llm_adapters import OpenAIAdapter
from prompts.templates import BACKEND_SPECIFICATION_PYTHON, FRONTEND_SPECIFICATION_REACT

if __name__ == '__main__':
    os.environ["OPENAI_API_KEY"] = "ms-8897375b-d911-4e1d-8816-2b2aa6d7fcd8"
    os.environ["OPENAI_API_BASE"] = "https://api-inference.modelscope.cn/v1"
    os.environ["OPENAI_MODEL"] = "ZhipuAI/GLM-4.5"

    os.environ["TAVILY_API_KEY"] = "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"

    llm = OpenAIAdapter(
        model=os.getenv("OPENAI_MODEL"),
        temperature=0.1,
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=os.getenv("OPENAI_API_BASE")
    )

    agent = ProgrammingAgent(llm=llm,
                             plan_output_file="/Users/cy/Downloads/project/plan.md",
                             workspace="/Users/cy/Downloads/project")
    user_request = "写一个简单的hello world前后端项目\n\n" + BACKEND_SPECIFICATION_PYTHON + "\n\n" + \
                   FRONTEND_SPECIFICATION_REACT
    result = asyncio.run(agent.invoke(user_request=user_request, max_iterations=500))
    print(result)
