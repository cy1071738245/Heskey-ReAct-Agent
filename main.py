import asyncio
import os
import time

import aiosqlite
from dotenv import load_dotenv
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from agent.programming_agent import ProgrammingAgent
from core.llm_adapters import OpenAIAdapter

request = """
请为我设计一个支持多卖家、商品定制、平台分账、设计师故事与社区互动的电商平台后端系统。该系统需具备完整的业务逻辑和数据结构，重点实现以下功能模块：

---

## 一、多卖家系统（商家管理）

1. **商家注册与开店**
   - 普通用户可申请成为商家，填写店铺名称、联系方式、经营类目等信息
   - 商家需提交资质材料（如营业执照），由平台管理员审核通过后正式开店
   - 每个商家拥有独立的店铺空间，可管理自己的商品与订单

2. **商家后台数据管理**
   - 提供商家专属接口，用于：
     - 管理商品（增删改查）
     - 查看订单列表及状态（待发货、已发货、已完成、已退款等）
     - 查看销售统计与结算记录
   - 商家只能访问和操作自己店铺的数据，系统需进行权限隔离

---

## 二、商品与定制功能

1. **商品信息模型**
   - 字段包括：商品ID、名称、描述、价格、库存、分类、所属商家、创建时间、更新时间
   - 支持设置商品是否开启“定制模式”

2. **商品定制配置**
   - 对于支持定制的商品，可配置以下可选组件：
     - 雕刻文字输入框
     - 颜色选择（多选一）
     - 材质选项（多选一）
     - 尺寸规格（下拉选择）
   - 每个定制组件应有名称、类型、是否必填、默认值等元数据定义
   - 用户下单时需提交定制内容，系统需保存该订单的定制参数

---

## 三、订单与支付流程（简化版）

1. **订单创建**
   - 用户选择商品（含定制商品）后生成订单
   - 订单包含：商品信息、数量、定制内容、总价、收货信息、订单状态（待支付）

2. **支付流程（Mock 实现）**
   - 不需要集成真实支付网关
   - 提供一个模拟支付接口，调用后直接将订单状态更新为“已支付”
   - 可返回固定成功响应，无需处理支付回调验证
   - 支持查询订单支付状态

---

## 四、平台分账机制

1. **分账规则**
   - 平台对每笔订单收取固定比例的服务费（如 10%）
   - 剩余金额归属对应商家（设计师）

2. **结算逻辑**
   - 订单支付完成后，系统自动计算平台抽成与商家应得金额
   - 记录分账明细，包含：
     - 订单ID、商家ID、总金额、平台抽成、商家实收金额、结算时间
   - 商家可在后台查看自己的收入明细与累计收益
   - 结算资金暂不涉及真实转账，仅做账面记录（mock 账户余额）

---

## 五、设计师故事管理

1. **设计师个人页面内容**
   - 每位商家（设计师）可编辑自己的“故事页”
   - 内容字段包括：
     - 标题、简介、个人头像
     - 图文混排的正文内容（支持段落、图片插入）
     - 经典作品展示（关联本店商品）
     - 社交媒体链接（如微博、Instagram）

2. **模板化展示**
   - 提供多种内容布局模板（如“简约风”、“画廊式”、“时间轴式”），设计师可选择一种进行展示
   - 模板仅影响前端渲染方式，后端统一以结构化数据存储（如 JSON 格式）

---

## 六、社区互动功能

1. **评论系统**
   - 用户购买商品后可发表评论
   - 评论内容包含：评分（1-5星）、文字评价、图片上传（可选）
   - 支持商家回复评论
   - 评论状态需审核（可默认自动通过）

2. **收藏功能**
   - 用户可收藏任意商品，便于后续查看
   - 收藏关系为“用户 ↔ 商品”多对多映射
   - 支持查询某用户的所有收藏商品

3. **关注功能**
   - 用户可关注感兴趣的设计师（商家）
   - 关注后可在个人中心查看其新品动态（未来可扩展通知）
   - 支持查询某用户被多少人关注（粉丝数）

---

## 七、API 设计与数据结构要求

请提供以下内容：
1. **清晰的实体关系图（ERD）或模型说明**，包括：
   - 用户、商家、商品、订单、定制配置、评论、收藏、关注、分账记录、设计师故事 等模型
2. **RESTful API 接口清单**，每个接口包含：
   - 路径与 HTTP 方法
   - 请求参数
   - 返回结构
   - 权限说明（如用户、商家、管理员）
3. **关键业务流程说明**：
   - 用户下单 → 模拟支付 → 自动分账 的完整流程
   - 商家发布定制商品的流程
4. **错误处理机制**：
   - 统一错误码设计（如商品不存在、库存不足、权限不足等）

---

## 八、其他要求

- 系统需支持多商家数据隔离，确保商家只能操作自己店铺的数据
- 所有金额相关字段使用 decimal 类型，避免浮点误差
- 时间字段统一使用 UTC 时间存储
- 使用 UUID 作为主要 ID 生成策略（可选）
- 不需要实现前端页面，仅输出后端逻辑与接口设计
- 最后需要生成swagger文档，用于接口调试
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
        agent = await ProgrammingAgent.create(
            llm=llm,
            plan_output_file="/Users/cy/Downloads/project/plan.md",
            workspace="/Users/cy/Downloads/project",
            mcp_servers_config={
                "context7": {
                    "command": "npx",
                    "args": [
                        "-y",
                        "@upstash/context7-mcp@latest"
                    ],
                    "transport": "stdio"
                },
                "shadcn-ui-server": {
                    "command": "npx",
                    "args": [
                        "-y",
                        "shadcn-ui-mcp-server"
                    ],
                    "transport": "stdio"
                }
            },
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
    # Load environment variables from .env file
    load_dotenv()

    # Validate required environment variables
    required_env_vars = [
        "TAVILY_API_KEY",
        "OPENAI_API_KEY",
        "OPENAI_API_BASE",
        "OPENAI_MODEL"
    ]
    missing_vars = [var for var in required_env_vars if not os.getenv(var)]

    if missing_vars:
        print(f"❌ Missing required environment variables: {', '.join(missing_vars)}")
        exit(1)

    asyncio.run(main(user_request=request, session_id="xxx"))
