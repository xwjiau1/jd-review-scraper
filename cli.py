#!/usr/bin/env python3
"""
cli.py - 命令行入口
"""
import argparse
import sys
import os

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core.pipeline import run_pipeline
from storage.database import get_conn, get_comments_by_date, list_logs
from utils.logger import setup_logging


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="京东商品评论抓取工具")
    p.add_argument("--product-ids", nargs="+", required=False, help="商品 ID 列表，空格分隔")
    p.add_argument("--start-date", default=None, help="起始日期 YYYY-MM-DD")
    p.add_argument("--end-date", default=None, help="结束日期 YYYY-MM-DD")
    p.add_argument("--cookies", default=None, help="Cookie 字符串（key=value;...）")
    p.add_argument("--proxy", default=None, help="代理地址，如 http://127.0.0.1:7890")
    p.add_argument("--max-pages", type=int, default=None, help="单商品最大抓取页数")
    p.add_argument("--no-resume", action="store_true", help="不复用已有断点，强制从头抓")
    p.add_argument("--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"])
    p.add_argument("--report-bad", action="store_true", help="仅输出差评报表（需已有数据）")
    p.add_argument("--report-logs", action="store_true", help="输出最近抓取日志")
    return p


def print_bad_comments(product_id: str = None, limit: int = 50) -> None:
    conn = get_conn()
    rows = get_comments_by_date(conn, product_id=product_id, is_bad=1, limit=limit)
    if not rows:
        print("暂无差评数据。")
        conn.close()
        return
    print(f"{'产品ID':<18} {'时间':<20} {'星级':>4} {'原因':<12} {'内容'}")
    for r in rows:
        print(
            f"{r['product_id']:<18} {r['comment_time'][:19]:<20} "
            f"{r['score']:>4} {str(r['bad_reason']):<12} {r['content'][:80]}"
        )
    conn.close()


def print_logs(batch_id: str = None) -> None:
    conn = get_conn()
    rows = list_logs(conn, batch_id=batch_id)
    if not rows:
        print("暂无日志。")
        conn.close()
        return
    print(f"{'批次':<22} {'商品ID':<16} {'状态':<10} {'页数':>5} {'评论数':>6} {'开始时间':<20}")
    for r in rows:
        print(
            f"{r['batch_id']:<22} {r['product_id']:<16} {r['status']:<10} "
            f"{r['pages_done']:>5} {r['comments_count']:>6} {r['start_time'] or '':<20}"
        )
    conn.close()


def main(argv: list = None) -> int:
    if sys.platform == "win32":
        try:
            import io
            sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
            sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")
        except Exception:
            pass

    args = build_parser().parse_args(argv)
    setup_logging(args.log_level)

    if args.report_bad:
        pid = args.product_ids[0] if args.product_ids else None
        print_bad_comments(product_id=pid)
        return 0

    if args.report_logs:
        print_logs()
        return 0

    if not args.product_ids:
        print("错误: --product-ids 是抓取任务的必需参数。使用 --help 查看用法。")
        return 1

    results = run_pipeline(
        product_ids=args.product_ids,
        start_date_str=args.start_date,
        end_date_str=args.end_date,
        cookies=args.cookies,
        proxy=args.proxy,
        max_pages=args.max_pages,
        resume=not args.no_resume,
    )

    print("\n===== 抓取结果 =====")
    for r in results:
        print(
            f"商品 {r['product_id']}: 页数={r['pages_done']} 评论数={r['comments_count']} "
            f"状态={r['status']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
