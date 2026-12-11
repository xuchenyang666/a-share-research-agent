# A股上市公司智能研究助手

输入一家 A 股公司名或代码，智能体现场检索公开数据，通过**多智能体协同**（Supervisor 调度 4 个专家）+ **RAG 知识库** + **MCP 工具调用**，一分钟内生成券商级七段式研究简报。

## 功能特性

- **多智能体协同**：DataAgent（ReAct 工具调用取数）→ Supervisor 动态调度 FinancialAnalyst / CompsAnalyst → ReportWriter 流式出报告
- **MCP 工具调用**：通过 MCP 协议调用 akshare 数据工具（get_financials 等），大模型 function calling 自主规划
- **RAG 知识库**：财务分析框架 + 企业级 skills 方法论（jieba + BM25 检索）
- **数据质量**：勾稽校验（资产负债表平衡/现金流勾稽）+ 异常自动检测
- **同业对比**：自动识别行业、拉同业公司做估值/盈利对比

## 本地运行

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 设置 DeepSeek API key（环境变量）
setx DEEPSEEK_API_KEY "sk-你的key"   # Windows，设完重开终端

# 3. 启动
cd D:\cxdownload\chatbi
streamlit run app.py
```

浏览器打开 http://localhost:8501，输入公司名（如"宁德时代"）即可。

## 部署到 Streamlit Community Cloud（获得 demo 链接）

1. **建 GitHub 仓库**：把本项目 push 到一个 GitHub 仓库
2. **注册** [streamlit.io](https://streamlit.io)（用 GitHub 账号登录）
3. **创建 App**：New App → 选择仓库 → Main file path 填 `app.py`
4. **配置密钥**：Settings → Secrets，添加：
   ```toml
   DEEPSEEK_API_KEY = "sk-你的key"
   ```
5. **Deploy**，获得公网链接

> 注意：`data/` 下的缓存和 `stock_list.pkl` 无需提交（首次运行会自动生成）。

## 目录结构

```
chatbi/
├── app.py                # Streamlit 界面
├── agent/
│   ├── graph.py          # 多智能体编排（Supervisor + 专家）
│   ├── data_agent.py     # ReAct 工具调用取数
│   ├── mcp_tools.py      # MCP 客户端
│   ├── rag.py            # RAG 知识库（BM25 检索）
│   ├── skills.py         # 加载企业级 skills
│   ├── llm.py            # DeepSeek 调用（含流式/工具调用）
│   └── tools.py          # 数据工具（缓存/重试/异常检测/勾稽校验）
├── mcp_server/           # 打包的 akshare MCP 服务器
├── knowledge/            # 知识库（分析框架 + skills + 同业池）
├── data/                 # 缓存（自动生成）
└── docs/                 # PPT大纲、视频稿、测试案例
```

## 技术栈

DeepSeek · LangGraph · akshare · MCP · Streamlit · plotly · BM25(jieba)

## 参考

- 方法论参考 [Anthropic claude-for-financial-services](https://github.com/anthropics/claude-for-financial-services) 的 A 股适配版
- 数据来自公开接口：同花顺 / 百度 / 新浪

> 免责声明：本系统仅供学习研究参考，不构成投资建议。
