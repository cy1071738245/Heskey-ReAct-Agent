import asyncio
import os
import time

import aiosqlite
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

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

    db_file = "data/memory.db"
    db_directory = os.path.dirname(db_file)
    if db_directory:
        os.makedirs(db_directory, exist_ok=True)
        print(f"--- Ensured directory '{db_directory}' exists ---")

    conn = None
    try:
        conn = await aiosqlite.connect(db_file, check_same_thread=False)
        memory = AsyncSqliteSaver(conn)

        # 创建编程Agent
        agent = ProgrammingAgent(
            llm=llm,
            plan_output_file="/Users/cy/Downloads/project/plan.md",
            workspace="/Users/cy/Downloads/project",
            memory=memory
        )

        user_request = """写一个商品搜索的功能组件，支持商品增删改查。
后端需要带数据层，前端风格为游戏商城风格，组件居中显示，要兼容整个页面，页面的背景色为浅色系，与前端组件风格保持一致，字体颜色要与组件或背景颜色有对比，避免趋同。
"""
        session_id = "1"

        print("\n" + "=" * 60)
        start = time.time()
        # 执行任务
        result = await agent.invoke(user_request, session_id=session_id, max_iterations=999, verbose=True)
        elapsed = time.time() - start
        print(f"\n⏱️  任务总耗时：{elapsed: .2f} 秒")
        print("\n" + "=" * 60)

        return result
    finally:
        if conn:
            await conn.close()


if __name__ == "__main__":
    os.environ["TAVILY_API_KEY"] = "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"
    os.environ["OPENAI_API_KEY"] = "sk-kQKMTKyEQA7X6eZ_AR72Cqvb2o7NgskyrKG9UdPqUPD8zu-_HeVs5Nie0_M"
    os.environ["OPENAI_API_BASE"] = "http://223.106.234.3:18273/v1"
    os.environ["OPENAI_MODEL"] = "gpt-4.1"
    asyncio.run(main())
