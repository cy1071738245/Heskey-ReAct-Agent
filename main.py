import asyncio
import os

from langchain_openai import ChatOpenAI

from agent.assistant import Assistant
from tools.search import SearchTool

if __name__ == '__main__':
    os.environ["OPENAI_API_KEY"] = "sk-kQKMTKyEQA7X6eZ_AR72Cqvb2o7NgskyrKG9UdPqUPD8zu-_HeVs5Nie0_M"
    os.environ["OPENAI_API_BASE"] = "http://223.106.234.3:18273/v1"
    os.environ["OPENAI_MODEL"] = "gpt-4.1"

    os.environ["TAVILY_API_KEY"] = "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"

    llm = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL"),
        temperature=0.1,
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=os.getenv("OPENAI_API_BASE")
    )
    available_tools = [SearchTool(api_key=os.getenv("TAVILY_API_KEY"))]
    agent = Assistant(llm=llm, additional_tools=available_tools)
    result = asyncio.run(agent.invoke(user_request="在最近的一届奥运会上，100米自由泳的冠军是谁？"))
    print(result)
