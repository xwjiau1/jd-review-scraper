#!/usr/bin/env python3
"""
utils/time_parser.py - 时间解析与格式化
"""
import re
from datetime import datetime, date
from typing import Union, Optional


def parse_time(val: Union[str, int, float, None]) -> str:
    if not val:
        return datetime.now().isoformat()
    if isinstance(val, (int, float)):
        if val > 1e11:
            val = val / 1000
        return datetime.fromtimestamp(val).isoformat()
    if isinstance(val, str):
        val = val.strip()
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(val, fmt).isoformat()
            except ValueError:
                pass
        try:
            return datetime.fromisoformat(val.replace("Z", "+00:00")).isoformat()
        except ValueError:
            pass
    return str(val)


def extract_date_parts(dt_str: str) -> dict:
    try:
        dt = datetime.fromisoformat(dt_str)
    except Exception:
        dt = datetime.now()
    d = dt.date()
    _, week, _ = d.isocalendar()
    return {
        "comment_date": d.isoformat(),
        "comment_year": d.year,
        "comment_month": d.month,
        "comment_week": week,
    }
