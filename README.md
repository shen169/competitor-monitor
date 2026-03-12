# 🕵️ Competitor Monitor Skill

基于 N8N 工作流架构的 Amazon 行业竞品监控工具，支持 SQL 关键词管理、Apify 数据抓取、价格趋势分析和飞书自动化通知。

## 核心功能

- 📊 **多维度价格监控**：均价、中位数、最低价、内卷指数、活力指数
- 🔄 **智能去重清洗**：ASIN 维度 Map 去重，评论数<10 识别新品
- 📈 **趋势对比分析**：自动对比昨日数据，计算价格波动率（🟢稳定/🟡微波动/🔴正在卷）
- 🚀 **飞书自动化**：卡片通知 + 多维表格双通道记录

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置环境变量
export DATABASE_URL="postgresql://..."
export APIFY_TOKEN="your-token"
export FEISHU_WEBHOOK="https://open.feishu.cn/..."

# 3. 执行监控
python main.py
```

## 项目结构

```
competitor-monitor/
├── skill.yaml              # Skill 元数据定义
├── main.py                 # 主工作流编排
├── scripts/
│   ├── sql_executor.py     # SQL 查询执行
│   ├── apify_scraper.py    # Apify 数据抓取
│   ├── data_processor.py   # 数据清洗与统计计算
│   ├── database_ops.py     # 数据库 Upsert 操作
│   └── feishu_notifier.py  # 飞书通知与表格写入
```

## N8N 工作流对照

| N8N 节点 | 本 Skill 实现 |
|---------|-------------|
| Postgres 查询 | `sql_executor.py` |
| Apify Actor | `apify_scraper.py` |
| 清洗数据 Code | `data_processor.py` |
| 更新数据库 | `database_ops.py` |
| 发送消息/飞书表格 | `feishu_notifier.py` |

## License
MIT
