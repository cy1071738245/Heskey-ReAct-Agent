#!/usr/bin/env python3
"""
知识库初始化脚本
将技术规范、最佳实践等黄金知识预装到向量存储中
"""
import asyncio
import os
import sys

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.vector_store import VectorStoreFactory, VectorDocument
from prompts.templates import BACKEND_SPECIFICATION_PYTHON, FRONTEND_SPECIFICATION_REACT


async def init_golden_knowledge():
    """初始化黄金知识库"""

    # 创建向量存储
    vector_store = VectorStoreFactory.create_store("simple_file", store_file="knowledge_base.json")

    print("🚀 开始初始化知识库...")

    # 完整的技术规范知识（从templates迁移过来）
    tech_specifications = [
        {
            "id": "python_fastapi_complete_spec",
            "text": BACKEND_SPECIFICATION_PYTHON,
            "category": "tech_specifications",
            "metadata": {
                "type": "framework_specification",
                "language": "python",
                "framework": "fastapi",
                "domain": "backend",
                "complexity": "complete"
            }
        },
        {
            "id": "react_complete_spec",
            "text": FRONTEND_SPECIFICATION_REACT,
            "category": "tech_specifications",
            "metadata": {
                "type": "framework_specification",
                "language": "javascript",
                "framework": "react",
                "domain": "frontend",
                "complexity": "complete"
            }
        }
    ]

    # 技术栈快速模式（简化版本）
    tech_quick_patterns = [
        {
            "id": "fastapi_quick_pattern",
            "text": """FastAPI 快速开发模式：
1. 安装: pip install fastapi uvicorn
2. 基础结构: 
   - main.py: app = FastAPI(); @app.get("/"); def root(): return {"message": "Hello World"}
   - 启动: uvicorn main:app --reload
3. API设计: 使用Pydantic模型定义请求/响应体
4. 数据库: SQLAlchemy ORM + 依赖注入
5. 认证: JWT + OAuth2PasswordBearer  
6. 测试: pytest + TestClient""",
            "category": "quick_patterns",
            "metadata": {"type": "quick_start", "language": "python", "framework": "fastapi"}
        },
        {
            "id": "react_quick_pattern",
            "text": """React 快速开发模式：
1. 创建项目: npm create vite@latest my-app --template react
2. 组件模式: function Component() { const [state, setState] = useState(); return <div>{state}</div>; }
3. 状态管理: useState(本地) + useContext(全局)
4. 路由: npm install react-router-dom
5. API调用: fetch() + useEffect()
6. 样式: CSS modules 或 Tailwind CSS
7. 构建: npm run build""",
            "category": "quick_patterns",
            "metadata": {"type": "quick_start", "language": "javascript", "framework": "react"}
        },
        {
            "id": "django_quick_pattern",
            "text": """Django 快速开发模式：
1. 安装: pip install django
2. 创建项目: django-admin startproject mysite; cd mysite; python manage.py startapp myapp
3. 模型设计: models.py定义数据模型, makemigrations, migrate
4. 视图设计: views.py处理请求逻辑
5. URL配置: urls.py路由映射
6. 模板: templates/目录HTML模板
7. 静态文件: static/目录CSS/JS
8. 启动: python manage.py runserver""",
            "category": "quick_patterns",
            "metadata": {"type": "quick_start", "language": "python", "framework": "django"}
        },
        {
            "id": "vue_quick_pattern",
            "text": """Vue.js 快速开发模式：
1. 创建项目: npm create vue@latest my-app
2. 组件模式: <template><div>{{ message }}</div></template> <script setup>const message = ref('Hello')</script>
3. 状态管理: ref/reactive(本地) + Pinia(全局)
4. 路由: Vue Router配置
5. API调用: axios + composables
6. 样式: <style scoped>或CSS预处理器
7. 构建: npm run build""",
            "category": "quick_patterns",
            "metadata": {"type": "quick_start", "language": "javascript", "framework": "vue"}
        }
    ]

    # 技术栈最佳实践
    tech_best_practices = [
        {
            "id": "python_fastapi_best_practices",
            "text": """FastAPI 最佳实践：
1. 项目结构: app/main.py, app/routers/, app/models/, app/schemas/, app/core/
2. 数据验证: Pydantic模型严格验证输入输出
3. 依赖注入: 使用Depends()管理数据库会话、认证等
4. 异常处理: HTTPException + 全局异常处理器  
5. API文档: 自动生成OpenAPI/Swagger文档
6. 测试: pytest + TestClient完整测试覆盖
7. 安全: CORS、速率限制、输入验证
8. 性能: async/await异步编程、连接池""",
            "category": "best_practices",
            "metadata": {"type": "best_practices", "framework": "fastapi", "domain": "backend"}
        },
        {
            "id": "react_best_practices",
            "text": """React 最佳实践：
1. 组件设计: 单一职责、prop类型验证、默认props
2. 状态管理: 最小状态原则、状态提升、Context适度使用
3. 性能优化: React.memo、useMemo、useCallback避免不必要渲染
4. 错误处理: Error Boundaries捕获组件错误
5. 代码组织: 按功能分组而非文件类型
6. 样式管理: CSS-in-JS或CSS模块避免样式冲突  
7. 测试: Jest + React Testing Library
8. 可访问性: ARIA属性、语义化HTML""",
            "category": "best_practices",
            "metadata": {"type": "best_practices", "framework": "react", "domain": "frontend"}
        }
    ]

    # 调试技巧知识
    debugging_tips = [
        {
            "id": "systematic_debugging",
            "text": """系统化调试方法论：
1. 复现问题: 确保能稳定重现，记录具体步骤
2. 隔离范围: 二分法定位问题范围，排除无关因素
3. 日志分析: 查看应用日志、错误日志、访问日志
4. 工具使用: 浏览器开发工具、调试器、性能分析器
5. 假设验证: 基于日志和现象提出假设，逐一验证
6. 版本控制: git bisect找到引入问题的提交
7. 环境对比: 开发/测试/生产环境差异分析""",
            "category": "debugging_tips",
            "metadata": {"type": "methodology", "skill": "debugging"}
        },
        {
            "id": "web_debugging_checklist",
            "text": """Web应用调试清单：
前端问题:
- 浏览器控制台JavaScript错误
- Network面板检查API请求/响应
- Elements面板检查DOM结构和CSS
- 组件state/props调试工具

后端问题:
- 服务器日志错误信息
- API请求参数和响应格式
- 数据库连接和查询语句
- 环境变量和配置文件

性能问题:
- Network面板检查资源加载时间
- Performance面板分析运行时性能
- 数据库查询优化和索引检查""",
            "category": "debugging_tips",
            "metadata": {"type": "checklist", "domain": "web", "skill": "debugging"}
        }
    ]

    # API设计最佳实践
    api_design_practices = [
        {
            "id": "restful_api_design",
            "text": """RESTful API设计原则：
1. 资源化URL: /api/users, /api/users/123, 使用名词而非动词
2. HTTP方法: GET(查询), POST(创建), PUT(更新), DELETE(删除)  
3. 状态码: 200成功, 201创建, 400客户端错误, 401未授权, 404未找到, 500服务器错误
4. 统一响应格式: {"data": {...}, "message": "", "status": "success"}
5. 分页设计: ?page=1&limit=20 或 ?offset=0&limit=20
6. 版本控制: /api/v1/ 或 Accept: application/vnd.api+json;version=1
7. 错误处理: 详细错误码和用户友好的错误信息
8. 文档: OpenAPI/Swagger自动生成API文档""",
            "category": "api_design",
            "metadata": {"type": "design_principles", "domain": "api"}
        }
    ]

    # 数据库设计模式
    database_patterns = [
        {
            "id": "sql_database_patterns",
            "text": """SQL数据库设计模式：
1. 表设计: 主键、外键、索引、约束
2. 规范化: 第一范式(1NF)到第三范式(3NF)，避免数据冗余
3. 索引策略: 主键索引、唯一索引、复合索引、查询优化
4. 事务处理: ACID原则、事务隔离级别
5. ORM模式: SQLAlchemy(Python), Sequelize(Node.js)
6. 查询优化: EXPLAIN分析、避免N+1问题
7. 数据迁移: 版本控制、向前向后兼容""",
            "category": "database_patterns",
            "metadata": {"type": "design_patterns", "domain": "database"}
        }
    ]

    # 合并所有知识
    all_knowledge = (tech_specifications + tech_quick_patterns + tech_best_practices +
                     debugging_tips + api_design_practices + database_patterns)

    # 转换为VectorDocument并添加到向量存储
    docs = []
    for knowledge in all_knowledge:
        doc = VectorDocument(
            id=knowledge["id"],
            text=knowledge["text"],
            metadata={
                "category": knowledge["category"],
                **knowledge["metadata"]
            }
        )
        docs.append(doc)

    # 批量添加知识
    success = await vector_store.add_documents(docs)

    if success:
        print(f"✅ 成功初始化 {len(docs)} 条黄金知识")
        print("知识类别包括:")
        categories = {}
        for doc in docs:
            category = doc.metadata.get("category", "unknown")
            categories[category] = categories.get(category, 0) + 1

        for category, count in sorted(categories.items()):
            print(f"  - {category}: {count} 条")
    else:
        print("❌ 知识初始化失败")

    # 测试技术栈相关搜索
    print("\n🔍 测试技术栈知识搜索:")
    test_queries = [
        ("FastAPI", "python_fastapi"),
        ("React components", "react"),
        ("Django patterns", "django"),
        ("API design", "api_design"),
        ("debugging", "debugging_tips")
    ]

    for query, expected_domain in test_queries:
        results = await vector_store.search(query, k=1)
        if results:
            result = results[0]
            domain = result.metadata.get("framework", result.metadata.get("domain", "unknown"))
            preview = result.text[:100] + "..." if len(result.text) > 100 else result.text
            print(f"  '{query}' → [{domain}] {preview}")
        else:
            print(f"  '{query}' → No results")

    print("\n🎉 技术栈知识库初始化完成！")


if __name__ == "__main__":
    asyncio.run(init_golden_knowledge())
