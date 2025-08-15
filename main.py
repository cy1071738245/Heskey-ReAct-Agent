import asyncio
import os
import time

from agent.programming_agent import ProgrammingAgent
from core.llm_adapters import OpenAIAdapter


async def main():
    # 初始化LLM
    llm = OpenAIAdapter(
        model=os.getenv("OPENAI_MODEL"),
        temperature=0.1,
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=os.getenv("OPENAI_API_BASE")
    )

    # 创建编程Agent
    agent = ProgrammingAgent(llm=llm,
                             plan_output_file="/Users/cy/Downloads/project/plan.md",
                             workspace="/Users/cy/Downloads/project")

    user_request = """写一个商品搜索的功能组件，支持商品增删改查。
后端需要带数据层，前端风格为ins风格，组件居中显示，要兼容整个页面，页面的背景色为浅色系，与前端组件风格保持一致，字体颜色要与组件或背景颜色有对比，避免趋同。
"""

    print("\n" + "=" * 60)
    start = time.time()
    # 执行任务
    result = await agent.invoke(user_request, max_iterations=500, verbose=True)
    elapsed = time.time() - start
    print(f"\n⏱️  任务总耗时：{elapsed: .2f} 秒")
    print("\n" + "=" * 60)

    return result


if __name__ == "__main__":
    os.environ["TAVILY_API_KEY"] = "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"
    os.environ["OPENAI_API_KEY"] = "sk-kQKMTKyEQA7X6eZ_AR72Cqvb2o7NgskyrKG9UdPqUPD8zu-_HeVs5Nie0_M"
    os.environ["OPENAI_API_BASE"] = "http://223.106.234.3:18273/v1"
    os.environ["OPENAI_MODEL"] = "gpt-4.1"
    asyncio.run(main())
