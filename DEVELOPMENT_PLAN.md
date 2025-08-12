---

### **上下文工程优化计划**

#### **第一层：基础优化 - “上下文瘦身” (Context Slimming)**

**目标：** 在不显著影响决策质量的前提下，最大化地减少每次API调用中不必要的Token，直接降低成本和延迟。

**1. 【任务 L1.1】工具返回信息的极简主义**
    *   **现状:** 我们的工具（如`PlanningTool`, `FileSystemTool`）可能会返回一些对人类友好但对AI冗余的确认信息，例如 `"Plan 'My App' created with ID plan_123 and 9 steps."`
    *   **优化策略:** 审查所有工具的`.run()`方法，将其成功时的返回值修改为**最简化的、信息量足够**的形式。
    *   **示例:**
        *   `PlanningTool.create` -> 返回 `"OK"` 或 `"Plan created."`
        *   `CodeEditorTool.write` -> 返回 `"OK"` 或 `"File written."`
        *   `ShellTool.run` (成功时) -> **只返回关键的`STDOUT`**，去掉“Exit Code: 0”等多余的文字。
    *   **理由:** Agent在`NEXT_STEP_PROMPT`的引导下，已经知道自己上一步做了什么。它不需要工具再用自然语言重复一遍。一个简单的“OK”就足以让它知道操作成功，可以继续下一步了。

**2. 【任务 L1.2】Prompt的“指令化”和精简**
    *   **现状:** 我们的Prompt虽然结构化，但仍包含较多解释性文字。
    *   **优化策略:** 全面采纳我们之前讨论过的**“性价比最高”版本的Prompt**。将大段的描述性文字，替换为直接的、命令式的指令列表。
    *   **示例 (NEXT_STEP_PROMPT):**
        ```
        ## Current Plan Status:
        {plan_status}
        ---
        ## Next Action Guide:
        - No Plan? -> Call `planning.create`.
        - Step Failed? -> Analyze error, call `planning.update` or `insert`.
        - Step Succeeded? -> Call `planning.mark_step`.
        ...
        ```
    *   **理由:** 旗舰级LLM已经内化了ReAct等概念，它们更需要的是**清晰的指令**，而不是冗长的解释。

**3. 【任务 L1.3】在`AgentState`中引入“短期记忆” (Scratchpad)**
    *   **现状:** 我们的`messages`历史记录了所有信息。
    *   **优化策略:** 将`AgentState`拆分为`messages`（长期对话历史）和`scratchpad`（本次任务的`Thought-Action-Observation`链）。在构建发送给LLM的上下文时，我们可以对较旧的`messages`进行摘要，但保留`scratchpad`的全部细节。
    *   **理由:** 这为下一层次的“记忆管理”奠定了基础。

#### **第二层：中级优化 - “智能记忆管理” (Intelligent Memory Management)**

**目标：** 解决在超长任务中，上下文窗口被撑爆的问题，让Agent具备处理需要几十上百步的复杂任务的能力。

**1. 【任务 L2.1】实现对话历史摘要机制**
    *   **现状:** `messages`历史会无限增长。
    *   **优化策略:** 在`AgentNode`的`think`方法中，当检测到`messages`历史的Token数超过一个阈值（例如4000 tokens）时，触发一个“摘要”逻辑。
    *   **实现方式:**
        1.  取出最早的N条消息（例如，最早的10条`Human-AI`对话）。
        2.  单独调用一次LLM（甚至可以是更便宜的模型），让它将这N条消息总结成一句话，例如：“Summary of early conversation: User asked for a Flask app, and we created an initial plan.”
        3.  用这条摘要信息，替换掉原来的N条消息。
    *   **理由:** 保持上下文窗口可控，同时保留了早期对话的核心意图。

**2. 【任务 L2.2】引入“向量化长期记忆” (Vectorized Long-Term Memory) - RAG**
    *   **现状:** Agent无法“学习”或“回忆”之前的项目经验。
    *   **优化策略:**
        1.  **新增一个`MemoryTool`:** 这个工具负责与一个向量数据库（如ChromaDB, FAISS）交互。它提供`save_memory(text)`和`search_memories(query)`两个命令。
        2.  **建立知识库:** 我们可以将一些“黄金知识”预先存入向量数据库，例如：
            *   我们之前讨论过的`BACKEND_SPECIFICATION_PYTHON_FASTAPI`等技术规范。
            *   常见错误的解决方案。
            *   成功的项目计划模板。
        3.  **赋予Agent“查资料”的能力:** 在`SYSTEM_PROMPT`中引导Agent：“当你遇到不确定的技术问题或需要回忆最佳实践时，请使用`MemoryTool`进行搜索。”
    *   **理由:** 这是Agent能力的一次质变。它从一个只能处理当前任务的“临时工”，变成了一个能够**沉淀经验、查询知识库**的“专家”。

#### **第三层：高级优化 - “上下文动态构建” (Dynamic Context Assembly)**

**目标：** 让Agent在每次思考时，看到的上下文都是**动态地、按需地**为当前特定子任务“量身定制”的，而不是一个千篇一律的完整历史。

**1. 【任务 L3.1】实现“焦点上下文” (Focused Context)**
    *   **现状:** Agent总是看到从开始到现在的全部（或摘要后的）历史。
    *   **优化策略:** 改造`AgentNode`的`think`方法。在调用LLM前，它不仅仅是传递历史，而是**构建**上下文。
    *   **实现方式:**
        1.  **识别当前焦点:** Agent通过`planning.get_next_step`知道当前任务是“编写API测试”。
        2.  **按需检索:**
            *   它会自动调用`MemoryTool.search(query="API testing best practices for FastAPI")`。
            *   它会调用`FileSystemTool.read(path="app/main.py")`来读取需要被测试的代码。
        3.  **动态组装:** 它将**只**把以下最相关的信息组装成一个临时的上下文，发送给LLM：
            *   System Prompt
            *   用户原始请求（摘要）
            *   当前计划步骤：“编写API测试”
            *   **检索到的知识:** “FastAPI测试应使用TestClient...”
            *   **相关文件内容:** `app/main.py`的源码
    *   **理由:** 这极大地模拟了人类专家的工作方式。当一个程序员要写测试时，他会把需求文档、被测代码和测试库的文档放在眼前，而不是把他所有的历史邮件都翻出来看一遍。这能带来**最高的决策精度**和**最低的Token成本**。

**实施路线图:**

*   **近期 (Now):** 立即实施**第一层**的“上下文瘦身”。这是低成本、高回报的优化，能立刻提升现有框架的效率。
*   **中期 (Next):** 规划并实施**第二层**的“智能记忆管理”。引入RAG将是项目的一个重要里程碑。
*   **远期 (Future):** 将**第三层**的“上下文动态构建”作为我们Agent框架的“圣杯”和最终目标。实现这一点，将使我们的Agent在智能程度上达到业界顶尖水平。