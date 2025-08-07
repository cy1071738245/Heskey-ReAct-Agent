import asyncio
import os

from agent.programming_agent import ProgrammingAgent
from core.llm_adapters import OpenAIAdapter
from prompts.templates import BACKEND_SPECIFICATION_PYTHON, FRONTEND_SPECIFICATION_REACT

if __name__ == '__main__':
    os.environ["OPENAI_API_KEY"] = "sk-kQKMTKyEQA7X6eZ_AR72Cqvb2o7NgskyrKG9UdPqUPD8zu-_HeVs5Nie0_M"
    os.environ["OPENAI_API_BASE"] = "http://223.106.234.3:18273/v1"
    os.environ["OPENAI_MODEL"] = "gpt-4.1"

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
