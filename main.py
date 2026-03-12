"""
Skill 主入口 - 编排完整工作流
"""

import os
import sys
import json
from typing import Dict, Any, List

# 添加 scripts 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "scripts"))

from sql_executor import execute_keyword_query, get_yesterday_data
from apify_scraper import batch_scrape_keywords
from data_processor import process_products, calculate_trends
from database_ops import upsert_snapshot, ensure_table_exists
from feishu_notifier import send_feishu_card, get_feishu_token, write_to_bitable
from datetime import datetime


def run_competitor_monitor(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    执行完整的竞品监控流程

    Args:
        config: 包含所有配置参数的字典

    Returns:
        执行结果报告
    """
    report = {
        "start_time": datetime.now().isoformat(),
        "tasks_total": 0,
        "tasks_success": 0,
        "tasks_failed": 0,
        "notifications_sent": 0,
        "trends_detected": [],
        "errors": []
    }

    try:
        # 1. 执行 SQL 查询获取关键词（N8N: Webhook -> Code -> Postgres）
        print(f"📝 执行 SQL 查询...")
        keywords = execute_keyword_query(
            config["db_connection_string"],
            config["sql_query"]
        )
        report["tasks_total"] = len(keywords)
        print(f"   找到 {len(keywords)} 个待监控关键词")

        # 2. 批量抓取 Apify 数据（N8N: Apify Actor）
        print(f"🌐 调用 Apify 抓取数据...")
        scrape_results = batch_scrape_keywords(
            token=config["apify_token"],
            actor_id=config.get("apify_actor", "axesso_data/amazon-search-scraper"),
            keywords=keywords,
            max_pages=config.get("max_pages", 1)
        )

        # 3. 处理每个关键词的数据（N8N: Code 清洗 -> Postgres Upsert -> 查询昨日数据 -> If 判断）
        for task_key, result in scrape_results.items():
            if result["status"] != "success":
                report["tasks_failed"] += 1
                report["errors"].append(f"{task_key}: {result.get('error')}")
                continue

            keyword = result["keyword"]
            domain = result["domain"]
            raw_data = result["data"]

            print(f"🔍 处理 {keyword} ({domain})...")

            # 3.1 数据清洗（N8N: 清洗数据 Code 节点）
            processed = process_products(
                raw_data,
                review_threshold=config.get("review_threshold", 10)
            )

            if "error" in processed:
                report["errors"].append(f"{task_key}: {processed['error']}")
                report["tasks_failed"] += 1
                continue

            # 3.2 查询昨日数据计算趋势（N8N: 查询昨日情况对比）
            yesterday_data = get_yesterday_data(
                config["db_connection_string"],
                keyword,
                domain
            )

            trends = calculate_trends(
                processed,
                yesterday_data,
                price_change_threshold=config.get("price_change_threshold", 10)
            )

            # 记录趋势变化
            if trends["market_status"] != "🟢 稳定":
                report["trends_detected"].append({
                    "keyword": keyword,
                    "domain": domain,
                    "status": trends["market_status"],
                    "change_pct": trends.get("price_change_pct")
                })

            # 3.3 写入数据库（N8N: 更新数据库）
            upsert_success = upsert_snapshot(
                config["db_connection_string"],
                processed
            )

            if not upsert_success:
                report["errors"].append(f"{task_key}: 数据库写入失败")

            # 3.4 飞书通知（N8N: If 节点判断 -> 发送消息）
            if config.get("notify_feishu", True) and trends["should_notify"]:
                if config.get("feishu_webhook"):
                    notify_success = send_feishu_card(
                        config["feishu_webhook"],
                        processed,
                        trends
                    )
                    if notify_success:
                        report["notifications_sent"] += 1
                        print(f"   ✅ 已发送飞书通知（{trends['market_status']}）")

            # 3.5 写入飞书多维表格（N8N: 飞书 -> 飞书表格）
            if config.get("feishu_bitable_token") and config.get("feishu_bitable_url"):
                token = config["feishu_bitable_token"]
                if token.startswith("cli_"):  # 是 app_id，需要换取 token
                    pass  # 实际应该调用 get_feishu_token

                write_to_bitable(
                    config["feishu_bitable_url"],
                    token,
                    processed,
                    trends
                )

            report["tasks_success"] += 1

        report["end_time"] = datetime.now().isoformat()
        return report

    except Exception as e:
        report["errors"].append(f"全局错误: {str(e)}")
        return report


if __name__ == "__main__":
    # 从环境变量或配置文件读取参数
    config = {
        "sql_query": os.getenv("COMPETITOR_SQL", "SELECT keyword, domain FROM monitor_tasks"),
        "db_connection_string": os.getenv("DATABASE_URL"),
        "apify_token": os.getenv("APIFY_TOKEN"),
        "apify_actor": os.getenv("APIFY_ACTOR", "axesso_data/amazon-search-scraper"),
        "max_pages": int(os.getenv("MAX_PAGES", "1")),
        "review_threshold": int(os.getenv("REVIEW_THRESHOLD", "10")),
        "price_change_threshold": float(os.getenv("PRICE_CHANGE_THRESHOLD", "10")),
        "notify_feishu": os.getenv("NOTIFY_FEISHU", "true").lower() == "true",
        "feishu_webhook": os.getenv("FEISHU_WEBHOOK"),
        "feishu_bitable_token": os.getenv("FEISHU_BITABLE_TOKEN"),
        "feishu_bitable_url": os.getenv("FEISHU_BITABLE_URL")
    }

    if not config["db_connection_string"] or not config["apify_token"]:
        print("❌ 错误: 缺少必要的环境变量 DATABASE_URL 或 APIFY_TOKEN")
        sys.exit(1)

    # 确保数据库表存在
    ensure_table_exists(config["db_connection_string"])

    # 执行监控
    result = run_competitor_monitor(config)
    print(json.dumps(result, indent=2, ensure_ascii=False))
