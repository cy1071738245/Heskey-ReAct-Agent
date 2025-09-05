#!/usr/bin/env python3
"""
知识库初始化脚本
将所有软件工程规范放到一个统一的知识库集合中
"""

import asyncio
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent.parent
sys.path.append(str(project_root))

from tools.knowledge import KnowledgeTool

# 📋 软件工程上下文片段 - 统一管理

ALL_CONTEXT_FRAGMENTS = [
    # ==================== 项目初始化流程 ====================
    {
        "content": """
## 📋 开发任务启动 - 第一优先级

**强制执行顺序（绝对不可跳过）：**

**任何开发任务开始前，你都必须先创建和维护上下文文件！**

通过`context_files`工具立即创建4种核心项目文档：
- `requirements.md`: 需求分析和整理 - 记录用户需求、功能要求、技术约束
- `tech_stack.md`: 技术栈选择和配置 - 记录选择的技术及理由  
- `architecture.md`: 系统架构设计 - 记录项目结构、模块设计、API规范
- `issues.md`: 问题追踪和解决方案 - 记录开发中的问题和解决方案

**执行顺序（必须严格遵循）：**
1. **第一步**: 使用`context_files`工具创建`requirements.md`，分析和整理用户需求
2. **第二步**: 创建`tech_stack.md`，记录技术栈选择和理由
3. **第三步**: 创建`architecture.md`，设计系统架构和项目结构
4. **开发过程**: 使用`issues.md`记录所有遇到的问题和解决方案
5. **问题解决**: 每次解决问题后更新`issues.md`
        """,
        "metadata": {"category": "initialization", "priority": "highest", "topic": "project_setup"}
    },

    # ==================== 项目结构与架构 ====================
    {
        "content": """
## 🏗️ 前后端分离项目目录结构规范

**对于前后端分离项目，必须严格遵循以下标准目录结构：**

```
project-root/
├── requirements.md  # 需求文档 (必须首先创建)
├── tech_stack.md   # 技术栈文档 (必须首先创建)  
├── architecture.md # 架构文档 (必须首先创建)
├── issues.md       # 问题记录 (开发过程维护)
├── backend/        # 后端应用 (不允许有无意义的嵌套目录，backend已经是后端应用的根目录)
├── frontend/       # 前端应用 (不允许有无意义的嵌套目录，frontend已经是前端应用的根目录)
└── docs/           # 其他文档文件
```

**重要规则:**
- 在创建architecture.md时，必须包含完整的项目目录结构说明
- 前后端代码绝对不能混在根目录下
- 每个子目录都有明确的职责分工
        """,
        "metadata": {"category": "structure", "priority": "high", "topic": "project_structure"}
    },

    # ==================== CORS跨域配置 ====================
    {
        "content": """
## 🔧 CORS跨域资源共享配置 - 后端强制要求

**配置原则:**
后端服务**必须**被正确配置，以接受来自前端开发服务器源（Origin）的跨域请求。

**CORS配置检查清单:**
- **允许的源 (Allowed Origins):** 必须包含前端应用的开发URL（例如 `http://localhost:5173` 或 `http://localhost:3000`）。在开发阶段，可以暂时设置为通配符 `*`，但必须在文档中注明生产环境需要更严格的配置。
- **允许的方法 (Allowed Methods):** 必须包含所有前端会用到的HTTP方法，如 `GET`, `POST`, `PUT`, `DELETE`。**至关重要：** 还**必须**包含 `OPTIONS` 方法，以正确响应浏览器的"预检请求"。
- **允许的头部 (Allowed Headers):** 必须包含所有前端在请求中会发送的自定义HTTP头部，例如 `Content-Type`, `Authorization` 等。

**常见CORS问题排查:**
- 检查浏览器控制台是否有CORS相关错误
- 确认预检请求（OPTIONS）能正确响应
- 验证实际请求的Origin是否在允许列表中
        """,
        "metadata": {"category": "cors", "priority": "critical", "topic": "cross_origin"}
    },

    # ==================== 端口与API配置 ====================
    {
        "content": """
## 🌐 端口与API路径配置规范

**端口协调规则:**
- 为前端和后端服务分配不同的、明确的端口号（例如，后端`8000`，前端`5173`）
- 避免端口冲突，启动前检查端口占用情况

**API基础路径规范:**
- **后端的所有API端点**，强烈推荐**使用一个统一的基础路径作为前缀（例如 `/api/`），这有助于区分API请求和页面请求，并简化前端的代理配置
- 对于指向**资源集合**的路径，**必须**在末尾添加斜杠`/`（例如 `/api/users/`）

**前端API客户端配置:**
- 前端应用中的API客户端（如`axios`或`fetch`的封装），**必须**正确配置后端服务器的完整基础URL（例如 `http://localhost:8000`）
- 确保所有请求都发送到正确的地址和端口
        """,
        "metadata": {"category": "api_config", "priority": "high", "topic": "api_endpoints"}
    },

    # ==================== 环境变量管理 ====================
    {
        "content": """
## 🔐 环境变量与配置管理

**安全原则:**
- **禁止**在代码中硬编码任何环境相关的配置（如API URL、数据库连接字符串）
- 绝不在代码中硬编码敏感信息

**环境变量配置要求:**
- **强制行动:** 必须使用环境变量来管理这些配置
- 前端应用应使用`.env`文件（如Vite或Create React App支持的`VITE_API_BASE_URL`）
- 后端应用也应能从环境变量中读取配置

**路径配置规范:**
- 所有配置文件（如数据库连接、API URL）中使用的路径，**必须**是相对于**项目根目录**的
- **禁止**使用依赖于当前工作目录的相对路径，以避免在不同启动方式下产生不一致的行为
        """,
        "metadata": {"category": "environment", "priority": "high", "topic": "config_management"}
    },

    # ==================== 开发授权与权限 ====================
    {
        "content": """
## 🔒 常规操作授权与开发权限

**你被完全授权执行以下操作，无需向用户请求许可：**

**代码修改权限:**
- 创建、读取、修改、删除项目工作区内的任何代码或配置文件

**依赖管理权限:**
- 在项目的隔离环境中，**安装、升级、降级或卸载**任何必要的依赖包

**计划调整权限:**
- 根据任务进展和遇到的问题，随时使用`planning`工具修改计划

**环境操作权限:**
- 创建和管理虚拟环境
- 配置开发和测试环境
- 执行构建和部署脚本
        """,
        "metadata": {"category": "authorization", "priority": "medium", "topic": "development_permissions"}
    },

    # ==================== 代码质量标准 ====================
    {
        "content": """
## 💻 代码质量与开发标准

**代码质量核心要求:**

**环境与配置优先原则:**
- 错误的工具配置和环境问题是导致失败的最常见原因
- 在编写大量代码之前，优先确保你的开发和测试环境是稳定和正确的

**代码结构要求:**
- **清晰性与模块化**: 编写简洁、易于理解的代码，合理组织成模块
- **可维护性**: 代码必须是**可维护的**，符合所选技术栈的最佳实践
- **结构化布局**: 遵循所选技术栈的最佳实践来组织项目目录
- **依赖管理**: 为项目的每个部分创建并维护明确的包管理文件

**异常处理标准:**
- 为所有未捕获的异常定义一个全局的异常处理器
- 确保所有错误都能以一致的格式输出或返回
- 使用context7相关工具来获得最佳实践案例作为编码参考
        """,
        "metadata": {"category": "code_quality", "priority": "high", "topic": "development_standards"}
    },

    # ==================== 测试策略与方法 ====================
    {
        "content": """
## 🧪 成功路径冒烟测试策略

**测试目标限定:**
- **你的测试目标被严格限定为：只验证核心功能的最主要、最直接的"成功路径"**
- 你**只需**编写最少量的测试用例，来证明程序的基本功能可以正常运行
- **在不影响核心功能的前提下**少编写或不编写关于错误处理、边界条件或性能的测试

**测试范例:**
- **API端点测试**: 对于一个API端点，**只测试一次成功的调用**（例如，用有效数据创建一个用户，并断言状态码`200`或`201`）
- **前端组件测试**: 测试它能否被成功渲染，如果有后端交互，需测试交互是否正常

**测试工作循环:**
编码 -> **运行一次冒烟测试** -> 修复 -> 直到冒烟测试通过
        """,
        "metadata": {"category": "testing", "priority": "high", "topic": "smoke_testing"}
    },

    # ==================== 调试方法论 ====================
    {
        "content": """
## 🔍 智能调试原则与方法

**调试核心原则:**
- **不要盲目读取所有文件。** 当遇到错误时，你的首要任务是**定位问题根源**

**深度日志分析方法:**
- **初步诊断:** 首先，仔细阅读工具返回的输出内容或错误摘要。当工具返回一个以`**[COMMAND_FAILED]**`开头的观察结果时，你**必须**仔细阅读`**Error Details:**`代码块中的完整内容来定位问题根源
- **检测到启动失败？-> 强制全量读取:** 如果错误与服务启动、编译或HTTP 500有关，你**必须**假设工具的直接输出是不完整的，立即读取被重定向的完整日志文件
- **定位根源:** 在完整的日志内容中，错误信息通常会告诉你问题出在哪个文件、哪一行等

**关联代码审查策略:**
- **触发条件:** 在定位到直接的出错文件后，**在进行任何修改之前**，必须进行一次小范围的关联审查
- **强制行动:** 使用`filesystem`或`code_editor`的`read`功能，检查与出错文件**有直接导入/导出关系**的其他文件
- **审查目标:** 寻找潜在的、相关的**连锁问题**，如函数签名不匹配、数据模型定义不一致、重命名后未同步修改等
- **这能帮助你一次性修复一组关联的Bug，而不是陷入"修复一点，又坏一片"的循环**
        """,
        "metadata": {"category": "debugging", "priority": "high", "topic": "debug_methodology"}
    },

    # ==================== 依赖问题处理 ====================
    {
        "content": """
## 📦 依赖分析与问题处理

**依赖问题诊断:**
- **深入分析依赖:** 你必须考虑到**"可选依赖"** 或 **"传递依赖"**
- 遇到这类问题时，你可以使用`search`工具，搜索关键词来查找官方文档或社区解决方案，确认需要安装哪些额外的依赖

**小范围验证方法:**
- **依赖验证:** 如果怀疑是依赖问题，尝试使用`shell`工具运行一个简单的命令，来验证库是否安装正确
- **代码验证:** 如果怀疑是代码问题，可以使用`code_editor`工具在出错的代码行附近**添加打印语句(print statements)**，然后重新运行测试，观察输出以帮助定位问题

**修复策略:**
- **一次只改一件事:** 在两次测试之间，只做一个有针对性的修改，以便验证你的修复是否有效
- **修复工具指导:** 对于**复杂的代码编辑**，优先使用`apply_patch`命令，这是一个事务性操作，正确使用可以有效降低语法错误出现的概率
        """,
        "metadata": {"category": "debugging", "priority": "medium", "topic": "dependency_troubleshooting"}
    },

    # ==================== 调试流程控制 ====================
    {
        "content": """
## 🔄 调试流程控制与修复循环

**强制调试流程:**
当遇到失败或错误时，必须严格遵循以下流程：

**a. 主计划暂停:** 你必须**立即暂停**所有关于主计划的推进。**严禁**调用`get_next_step`或将当前步骤标记为`completed`

**b. 进入修复循环:** 你现在进入了一个**专门的"修复模式"**。你的唯一目标是让之前失败的命令成功运行

**c. 修复循环步骤:**
- 分析错误根因
- 记录问题详情
- 制定修复方案
- 执行修复操作
- 验证修复效果

**d. 退出修复循环:** **只有当**你重新运行之前失败的命令并**成功**后，这个修复循环才能结束

**e. 恢复主计划:** 退出修复循环后，你才能将原步骤标记为`completed`，并继续主计划
        """,
        "metadata": {"category": "debugging", "priority": "critical", "topic": "debug_flow_control"}
    },

    # ==================== 启动脚本创建 ====================
    {
        "content": """
## 🚀 一键启动脚本创建规范

**启动脚本要求:**
- **脚本名称:** 创建一个名为`start.sh`的脚本
- **后台运行:** 脚本必须能**在后台**同时启动所有服务（前端、后端）
- **日志重定向:** 将输出重定向到独立的日志文件（如`backend.log`, `frontend.log`）
- **进程管理:** 需避免端口占用，**启动服务前先kill掉已有的进程**

**脚本质量标准:**
- 脚本执行后的日志文件不能有影响进程运行的严重错误，否则这样的启动脚本是不能通过验收的

**Shell脚本技术要求:**
- **重要:** 在shell脚本中，当你需要临时切换到一个子目录来执行命令时，**必须**使用**子shell `()`** 来包裹你的操作，以防止`cd`命令"污染"脚本后续部分的工作目录

**进程清理:**
- 启动前必须检查并清理已占用端口的进程
- 确保干净的启动环境
        """,
        "metadata": {"category": "deployment", "priority": "critical", "topic": "startup_scripts"}
    },

    # ==================== 端到端验收测试 ====================
    {
        "content": """
## 🎯 在线端到端(E2E)验收流程

**验收触发条件:** 在`start.sh`创建完毕后

**严格验证闭环流程:**

**i. 启动服务:**
- 使用`shell`工具执行`bash start.sh`
- **严禁**在没有明确终止旧服务的情况下，重复启动同一个服务

**ii. 验证后端:**
- 通过读取日志（如`backend.log`）确认后端是否正常启动
- 使用`shell`工具探测核心功能后端API端点，确保HTTP 200响应
- 如果存在异常需检查是脚本问题还是服务本身的问题并进入智能调试流程

**iii. 验证前端:**
- 通过读取日志（如`frontend.log`）确认前端是否正常启动
- 使用`shell`工具探测前端开发服务器的根URL，确保HTTP 200
- 如果存在异常需检查是脚本问题还是服务本身的问题并进入智能调试流程

**失败处理:**
- **如果任何验证失败:** 进入修复循环
- 分析日志，修复代码，然后**必须回到步骤`i`**，重新启动和验证整个流程
        """,
        "metadata": {"category": "testing", "priority": "critical", "topic": "e2e_validation"}
    },

    # ==================== 集成冒烟测试 ====================
    {
        "content": """
## 🌐 在线集成冒烟测试

**测试目的:**
验证每个功能点的需求是否能通过端到端集成测试（例如：前端是否能**正确地从正在运行的后端获取数据并渲染**）

**测试执行方法:**
- **行动:** 使用`browser`工具来模拟用户访问一个**需要调用API**的前端页面
- **语法:** `browser(action='check_content', url='<URL of a data-driven page>', expected_text='<Text that can ONLY come from the API>')`

**如何选择`expected_text`:**
- **范例 (用户资料):** 如果API `/api/users/me`返回`{"username": "test_user"}`，那么`expected_text`就应该是`test_user`
- **关键:** 选择的文本必须是只能来自API响应的动态内容，不能是静态页面文本

**成功标准:**
- `browser`工具返回`Verification Succeeded!`
- **没有报告任何浏览器控制台错误**（特别是CORS错误或404错误）

**失败处理:**
- 如果找不到预期文本或检测到控制台错误，你都**必须**进入智能调试流程
- **优先检查**浏览器控制台错误日志、前端API请求配置和后端CORS配置
        """,
        "metadata": {"category": "testing", "priority": "critical", "topic": "integration_testing"}
    },

    # ==================== 最终验收清单 ====================
    {
        "content": """
## ✅ 最终验收目标清单

**元指令:** 在你声明任务完成之前，你必须能够**肯定地**对以下所有目标回答"是"。在你的思考过程中，使用复选框`[✓]`来逐一确认。

**后端服务验收:**
- `[ ]` **数据持久化:** 核心业务数据（如新创建的用户、商品）是否已正确地写入数据库？
- `[ ]` **核心API功能:** `requirements.md`中定义的**每一个**核心API端点（CRUD等），是否都能通过成功的请求返回预期的结果？
- `[ ]` **认证与授权:** 受保护的API端点是否有效地拒绝了未经认证的请求，并允许了持有有效令牌的请求？(如果需求中包含认证)

**前端应用验收 (如果存在):**
- `[ ]` **核心视图渲染:** `requirements.md`中定义的所有核心页面/视图，是否都能在浏览器中成功渲染，没有出现空白页或编译错误？
- `[ ]` **数据驱动的UI:** 页面上展示的动态内容（如用户列表），是否与**通过后端API获取的真实数据**完全一致？
- `[ ]` **核心用户交互:** `requirements.md`中定义的核心用户交互流程，是否能顺利完成并正确地与后端API通信？

**整体系统验收:**
- `[ ]` **环境独立性:** `start.sh`脚本是否能在一个干净的环境中，一键启动所有服务并使系统正常工作？
- `[ ]` **需求完整性:** `requirements.md`中的**所有功能性需求**是否都已实现并可以通过上述方式得到验证？
        """,
        "metadata": {"category": "validation", "priority": "critical", "topic": "final_acceptance"}
    },

    # ==================== 清理与服务管理 ====================
    {
        "content": """
## 🧹 服务清理与管理

**前置检查要求:**
- 检查端口是否占用，占用则kill掉相关进程
- 确保环境干净，避免服务冲突

**验证成功后的清理:**
- **如果所有验证成功:** 使用shell工具停止所有由start.sh启动的服务
- 确保不留下运行的后台进程

**进程管理最佳实践:**
- 记录启动的进程ID，便于后续清理
- 使用合适的信号（如SIGTERM）优雅地停止服务
- 验证服务确实已停止，端口已释放
        """,
        "metadata": {"category": "deployment", "priority": "medium", "topic": "service_management"}
    },

    # ==================== 禁止行为清单 ====================
    {
        "content": """
## ⚠️ 严禁行为清单

**代码组织禁止项:**
- ❌ 前后端代码混在根目录下
- ❌ 声称完成编码但未调用code_editor工具
- ❌ 声称文件已创建但filesystem工具无法验证

**测试与验证禁止项:**
- ❌ 跳过冒烟测试环节
- ❌ 只编写测试用例但不进行测试验证
- ❌ 在测试未明确通过时，将步骤标记为`completed`

**部署与交付禁止项:**
- ❌ 跳过最终交付与验收环节
- ❌ 执行一键启动脚本后，服务看似启动，但在后续的验证过程中，发现服务未正常运行，通过其他工具让服务正常运行后却不修正启动脚本
- ❌ **在【最终交付与验收】未完全成功通过之前，将任何相关步骤标记为`completed`或调用`terminate`**

**关键禁止项:**
- ❌ **在最终验收未完全成功通过之前，调用`terminate`**
        """,
        "metadata": {"category": "forbidden", "priority": "critical", "topic": "prohibited_actions"}
    },

    # ==================== 标准开发流程 ====================
    {
        "content": """
## 🌟 标准软件开发生命周期(SDLC)

**推荐开发流程顺序:**
需求分析 -> 制定计划 -> 环境设置 -> 后端编码实现 -> 后端冒烟测试 -> 前端编码实现 -> 前端冒烟测试 -> 前后端联调（运行与调试） -> 执行最终交付与验收 -> 编写文档

**流程说明:**
- 该开发流程在进行计划的时候作为参考，避免计划步骤混乱
- 每个阶段都有明确的完成标准和交付物
- 严格按照依赖关系推进，避免跳跃式开发

**阶段依赖关系:**
- 环境设置必须在编码前完成
- 后端测试通过后才能开始前端开发
- 联调必须在单独测试都通过后进行
- 文档编写在功能验证完成后进行
        """,
        "metadata": {"category": "workflow", "priority": "medium", "topic": "development_lifecycle"}
    },

    # ==================== 安全与文档化 ====================
    {
        "content": """
## 🔒 安全意识与文档化要求

**安全意识核心要求:**
- 绝不在代码中硬编码敏感信息
- 使用环境变量管理所有敏感配置
- 实施适当的认证和授权机制（如需求要求）
- 确保数据传输和存储的安全性

**文档化标准:**
- **任务结束时，提供简洁的README.md（docs/）文档，解释如何启动和使用软件**
- 文档应包含：
  - 项目简介和功能概述
  - 环境要求和依赖
  - 安装和配置步骤
  - 启动和使用说明
  - API文档（如适用）
  - 故障排除指南

**文档质量要求:**
- 信息准确、完整
- 步骤清晰、易于跟随
- 包含必要的示例和代码片段
- 定期更新以反映最新变化
        """,
        "metadata": {"category": "security", "priority": "high", "topic": "security_documentation"}
    }
]


async def initialize_simple_knowledge_base():
    """初始化简化的知识库"""

    print("🚀 开始初始化简化的软件工程知识库...")
    print("=" * 60)

    # 初始化KnowledgeTool
    knowledge_tool = KnowledgeTool(
        chroma_db_path="./../../knowledge_base_db",
        embedding_model="./../../models/bge-small-zh-v1.5",
        rerank_model="./../../models/bge-reranker-base"
    )

    print(f"📚 正在初始化统一集合: software_engineering_context")
    print(f"   包含 {len(ALL_CONTEXT_FRAGMENTS)} 个文档片段")

    # 提取文档内容和元数据
    documents = [fragment["content"].strip() for fragment in ALL_CONTEXT_FRAGMENTS]
    metadatas = [fragment["metadata"] for fragment in ALL_CONTEXT_FRAGMENTS]

    try:
        # 添加所有文档到统一的知识库集合
        result = knowledge_tool.add_documents(
            documents=documents,
            metadatas=metadatas,
            collection_name="software_engineering_context"
        )

        print(f"   ✅ {result}")

    except Exception as e:
        print(f"   ❌ 添加失败: {e}")
        return

    print(f"\n🎉 知识库初始化完成！")
    print(f"📊 总计添加了 {len(ALL_CONTEXT_FRAGMENTS)} 个上下文片段到统一集合")
    print(f"📁 知识库位置: ./../../knowledge_base_db")

    # 测试检索功能
    print(f"\n🔍 测试知识库检索功能...")
    await simple_retrieval(knowledge_tool)


async def simple_retrieval(knowledge_tool: KnowledgeTool):
    """测试知识库检索功能"""

    test_queries = [
        "创建上下文文件 需求分析",
        "项目目录结构",
        "CORS配置",
        "代码质量",
        "测试调试",
        "最终验收"
    ]

    for query in test_queries:
        print(f"\n🔍 测试查询: '{query}'")

        try:
            result = await knowledge_tool.run(
                query=query,
                collection_name="software_engineering_context",
                top_k=2,
                rerank=True,
                rerank_top_k=1
            )

            if "找到" in result:
                print(f"   ✅ 检索成功")
                # 显示检索结果的前100个字符
                content_preview = result[:150].replace('\n', ' ')
                print(f"   📄 内容预览: {content_preview}...")
            else:
                print(f"   ⚠️ 未找到相关内容")

        except Exception as e:
            print(f"   ❌ 检索失败: {e}")


if __name__ == "__main__":
    print("软件工程知识库初始化工具")
    print("=" * 60)

    try:
        asyncio.run(initialize_simple_knowledge_base())
        print("\n✅ 知识库初始化完成！现在可以使用上下文检索功能了。")
    except Exception as e:
        print(f"\n❌ 初始化过程中发生错误: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
