# 京东商品评论抓取工具

[![Python](https://img.shields.io/badge/Python-3.8%2B-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

基于 requests 的京东商品评论定向抓取工具，支持按日期范围 + 商品 ID 列表筛选，自动标记差评，SQLite 持久化存储。

---

## 功能特性

- **定向抓取**：按 `日期范围` + `商品 ID 列表` 精准抓取评论
- **差评判定**：星级为主（1-2 星 = 差评），语义为辅（关键词库二次判定）
- **SQLite 入库**：3 张表结构（products / comments / crawl_logs），索引齐全
- **断点续传**：异常中断后重新运行自动从断点继续
- **反爬策略**：随机 UA 轮换、Referer 伪装、Cookie 复用、403/429 指数退避
- **批次追踪**：每次抓取生成唯一 batch_id，crawl_logs 记录完整进度

---

## 项目结构

```
jd_review_scraper/
├── cli.py              # 命令行入口
├── core/
│   ├── config.py       # 配置常量（API 地址、分页、间隔、退避等）
│   ├── fetcher.py      # HTTP 请求层 + 反爬策略
│   ├── parser.py       # JSON 解析 + 字段映射
│   ├── classifier.py   # 差评判定
│   └── pipeline.py     # 完整流程编排（批次号、断点续传、日期过滤）
├── storage/
│   └── database.py     # SQLite 3 张表 + CRUD
├── utils/
│   ├── time_parser.py  # 时间解析与格式化
│   ├── batch.py        # 批次号生成器
│   └── logger.py       # 日志配置（控制台 + 文件）
└── tests/
    └── test_runner.py  # 单元测试
```

---

## 安装

```bash
pip install requests
```

---

## 快速开始

### 1. 抓取评论

```bash
python cli.py --product-ids 100012043978 100012043979 \
              --start-date 2024-01-01 --end-date 2024-06-30 \
              --cookies "你的Cookie字符串"
```

**参数说明**

| 参数 | 说明 |
|------|------|
| `--product-ids` | 商品 ID 列表，空格分隔 |
| `--start-date` | 起始日期，格式 `YYYY-MM-DD` |
| `--end-date` | 结束日期，格式 `YYYY-MM-DD` |
| `--cookies` | 浏览器登录后的 Cookie 字符串（`key=value;...`） |
| `--proxy` | 代理地址，如 `http://127.0.0.1:7890` |
| `--max-pages` | 单商品最大翻页数（默认不限） |
| `--no-resume` | 强制从头抓取，不复用断点 |
| `--log-level` | 日志级别：`DEBUG` / `INFO` / `WARNING` / `ERROR` |

### 2. 查看差评报表

```bash
python cli.py --product-ids 100012043978 --report-bad
```

### 3. 查看抓取日志

```bash
python cli.py --report-logs
```

---

## 数据库说明

默认数据库文件 `jd_reviews.db`，可通过环境变量修改：

```bash
export JD_CRAWLER_DB=/path/to/your.db
```

### 表结构

| 表名 | 说明 |
|------|------|
| `products` | 商品维度表，记录商品基本信息和抓取统计 |
| `comments` | 评论事实表，含评分、是否差评、评论内容、时间等 |
| `crawl_logs` | 抓取任务日志，支持断点续传和批次追踪 |

### 核心字段

- `is_bad`：是否差评（`1`=差评，`0`=非差评）
- `bad_reason`：差评原因（"低星差评" / "中星+关键词命中" / "关键词命中"）
- `score`：星级（1-5）
- `comment_time` / `comment_date`：评论时间
- `crawl_batch`：批次号，用于追踪一次抓取任务

---

## 差评判定规则

1. **星级为主**：1-2 星 → 差评；3 星 → 中评；4-5 星 → 好评
2. **语义为辅**（默认关闭）：3 星且评论命中负面关键词库，可二次标记为差评
3. 关键词库在 `core/classifier.py` 中维护，支持动态扩展

---

## 反爬策略

- 随机 UA 轮换 + Referer 指向具体商品页
- Cookie 复用（建议传入登录态 Cookie）
- 页间间隔 2-5 秒，商品间间隔 5-10 秒
- 遇到 403/429 指数退避 30-60 秒，最多重试 3 次
- 建议每小时请求量控制在 300 以下

---

## 注意事项

1. **Cookie 建议**：京东接口对未登录请求较敏感，建议从浏览器复制登录后的 Cookie 传入，否则容易被限流或返回空数据
2. **日期过滤**：`sortType=6` 按时间倒序抓取，遇到早于 `start_date` 的评论立即终止，避免无效请求
3. **断点续传**：默认开启，异常中断后重新运行会自动从断点继续
4. **法律合规**：仅限个人/内部分析使用，不得商业转售抓取数据
5. **接口变动**：京东内部 API 无官方文档，如遇返回格式变化需灵活调整 `parser.py`

---

## 技术方案

详细技术方案见 [京东评论抓取方案.md](京东评论抓取方案.md)，包含：
- 抓取策略对比（公开接口 vs 页面解析）
- SQLite 表结构 DDL
- 差评判定逻辑设计
- 日期范围过滤实现思路
- 批量抓取流程设计
- 反爬应对方案
- 代码模块划分

---

## License

[MIT License](LICENSE)
