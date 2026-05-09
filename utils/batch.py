#!/usr/bin/env python3
"""
utils/batch.py - 批次号生成器
"""
import random
from datetime import datetime


def generate_batch_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S") + f"_{random.randint(1000, 9999)}"
