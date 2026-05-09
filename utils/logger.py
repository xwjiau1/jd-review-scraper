#!/usr/bin/env python3
"""
utils/logger.py - 日志配置
同时输出到控制台和文件 jd_crawler.log。
"""
import logging
import sys


def setup_logging(level: str = "INFO") -> None:
    fmt = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))

    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(logging.Formatter(fmt))
    root.addHandler(ch)

    fh = logging.FileHandler("jd_crawler.log", encoding="utf-8")
    fh.setFormatter(logging.Formatter(fmt))
    root.addHandler(fh)
