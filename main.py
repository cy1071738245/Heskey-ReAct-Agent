import asyncio
import os
import time

import aiosqlite
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from agent.programming_agent import ProgrammingAgent
from core.llm_adapters import OpenAIAdapter

request = """
请为我设计并实现一个完整的商品搜索系统，包含后端 API 和前端用户界面，实现以下功能：

---

## 一、后端功能要求

1. **商品信息模型**
   - 字段包括：商品 ID、名称（name）、价格（price）、库存数量（stock）、描述（description）、分类（category）、创建时间、更新时间
   - 使用 Python 定义数据模型（例如 Pydantic 或 SQLAlchemy ORM 风格）

2. **数据库存储**
   - 使用 Elasticsearch 作为唯一数据存储和搜索引擎
   - 提供索引 mappings 设计，合理设置字段类型：
     - `name` 和 `description` 支持全文检索（text）
     - `name` 同时设置 keyword 类型用于精确匹配
     - `price` 为 float，`stock` 为 integer
   - 自动创建索引（若不存在）

3. **RESTful API 接口（使用 FastAPI）**
   - `POST /products`：添加商品
   - `GET /products/{id}`：获取商品详情
   - `PUT /products/{id}`：更新商品
   - `DELETE /products/{id}`：删除商品
   - `GET /products/search?q=xxx&page=1&size=10`：搜索商品，支持分页和高亮

4. **搜索功能**
   - 支持模糊匹配商品名称和描述
   - 返回结果包含高亮片段（highlight）
   - 按相关性排序，名称完全匹配优先
   - 分页返回（默认 page=1, size=10）

5. **技术实现**
   - 使用 Python 3.10+ 和 FastAPI
   - 异步操作：`async/await`
   - Elasticsearch 客户端：官方 `elasticsearch` 包
   - Elasticsearch 服务已运行在 `http://223.106.234.3:33605`，用户名为 `elastic`，密码为``。
   - 提供启动说明（如 `uvicorn main:app --reload`）

---

## 二、前端页面要求

请生成一个**美观、现代、响应式**的前端用户界面，满足以下要求：

1. **页面结构**
   - 首页 / 搜索页：
     - 顶部导航栏：网站标题（如“商品搜索平台”）、Logo（可用占位符）、链接“管理后台”
     - 中央搜索区域：
       - 大号搜索框，带 placeholder：“请输入商品名称...”
       - 搜索按钮（带放大镜图标）
       - 支持回车触发搜索
     - 搜索结果区域：
       - 网格或列表布局展示商品卡片
       - 每个商品卡片包含：商品名称（高亮匹配词）、价格、库存状态（如“有货”/“缺货”）、简要描述、分类标签
       - 点击卡片可查看商品详情弹窗或跳转详情页

2. **管理后台页面**
   - 导航入口：从首页点击“管理后台”进入
   - 功能：
     - 商品列表（表格形式）：显示所有商品，支持“编辑”和“删除”按钮
     - “添加商品”按钮：点击弹出表单，输入名称、价格、库存、描述、分类
     - 编辑和删除操作通过 API 调用完成
   - 操作反馈：成功/失败提示（toast 或 alert）

3. **视觉与交互要求**
   - 设计风格：现代、简洁、专业，使用柔和配色（如蓝色主色调 + 白色背景 + 灰色边框）
   - 响应式布局：在手机、平板、桌面均能良好显示
   - 交互动效：按钮 hover、加载动画、搜索时显示“加载中...”
   - 错误处理：网络失败、搜索无结果时有友好提示
   - 无结果状态：显示“未找到相关商品”插图或图标

4. **用户体验**
   - 搜索框自动聚焦
   - 支持分页控件（上一页 / 下一页）
   - 商品价格用红色或加粗突出显示

---

## 三、整体交付要求

请输出以下内容：
1. 后端完整代码（FastAPI + Elasticsearch 集成）
   - main.py
   - models.py
   - es_client.py（Elasticsearch 连接与操作）
   - 路由文件
2. 前端完整代码
   - 按默认技术栈来
3. - 启动脚本示例

确保：
- 代码结构清晰，注释充分
- 前端页面**视觉美观、交互流畅**，无需额外框架也能呈现良好效果
- 可直接运行演示（Elasticsearch 服务已启动）
"""


async def main(user_request: str, session_id: str = None):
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
    asyncio.run(main(user_request=request, session_id="1"))
