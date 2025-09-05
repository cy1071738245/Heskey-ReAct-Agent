# Heskey

一个 **ReAct Agent** 项目。

## 环境配置

### 环境变量设置

项目使用环境变量来管理敏感配置信息。请按以下步骤设置：

1. **复制环境变量模板**：
   ```bash
   cp .env.example .env
   ```

2. **编辑 `.env` 文件**，填入你的实际配置：
   ```bash
   # API Keys and Configuration
   TAVILY_API_KEY=your_tavily_api_key_here
   OPENAI_API_KEY=your_openai_api_key_here
   OPENAI_API_BASE=http://your_openai_endpoint/v1
   OPENAI_MODEL=gpt-4o
   ```

3. **验证配置**：
   ```bash
   python3 -c "from dotenv import load_dotenv; import os; load_dotenv(); print('✅ 环境变量加载成功')"
   ```

### 必需的环境变量

- `TAVILY_API_KEY`: Tavily搜索服务的API密钥
- `OPENAI_API_KEY`: OpenAI API密钥
- `OPENAI_API_BASE`: OpenAI API服务地址
- `OPENAI_MODEL`: 使用的模型名称

## 运行项目

```bash
python3 main.py
```
