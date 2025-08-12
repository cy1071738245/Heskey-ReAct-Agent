import asyncio
import os

from agent.programming_agent import ProgrammingAgent
from core.llm_adapters import OpenAIAdapter
from prompts.templates import BACKEND_SPECIFICATION_PYTHON, FRONTEND_SPECIFICATION_REACT


async def main():
    # 初始化LLM
    llm = OpenAIAdapter(
        model=os.getenv("OPENAI_MODEL"),
        temperature=0.1,
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=os.getenv("OPENAI_API_BASE")
    )

    # 创建编程Agent，配备文件系统上下文管理
    agent = ProgrammingAgent(llm=llm,
                             plan_output_file="/Users/cy/Downloads/project/plan.md",
                             workspace="/Users/cy/Downloads/project")

    user_request = f"""写一个简单的hello world前后端项目。

项目要求：
{BACKEND_SPECIFICATION_PYTHON}
{FRONTEND_SPECIFICATION_REACT}
"""

    print("\n" + "=" * 60)
    # 执行任务
    result = await agent.invoke(user_request, max_iterations=500, verbose=True)
    print("\n" + "=" * 60)

    return result


if __name__ == "__main__":
    os.environ["OPENAI_API_KEY"] = "ms-8897375b-d911-4e1d-8816-2b2aa6d7fcd8"
    os.environ["OPENAI_API_BASE"] = "https://api-inference.modelscope.cn/v1"
    os.environ["OPENAI_MODEL"] = "ZhipuAI/GLM-4.5"
    asyncio.run(main())
