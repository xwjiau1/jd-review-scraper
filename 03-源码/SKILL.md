# JD Review Scraper — Agent Skill 调用规范

**Skill ID:** `jd-review-scraper`
**类型:** Python Library / CLI Tool
**用途:** 抓取京东商品评论，输出结构化数据（JSON/CSV）

**版本:** v2.0 (JD-002)
**更新:** 新增 Playwright 浏览器自动化方案 + Cookie 注入，解决云服务器 IP 被风控问题。

---

## 快速开始

### 方式 1：新版统一接口 `scrape_reviews`（推荐）

```python
from jd_review_scraper import scrape_reviews

result = scrape_reviews(
    product_ids=["100008054085", "100132064949"],
    cookies="pt_key=xxx; pt_pin=xxx",   # 从浏览器复制
    max_total=500,
    date_range=("2026-01-01", "2026-05-08"),
    score_ratio={"good": 0.7, "bad": 0.3},
    strategy="playwright",                # playwright | api | auto
    output_format="json",
    output_path="./jd_reviews.json",
)

# result 结构：
# {
#   "reviews": [...],      # 评论列表
#   "summary": {...},      # 统计摘要
#   "meta": {...},         # 元信息（策略、收集数量等）
# }
```

### 方式 2：旧版接口（兼容）

```python
from jd_review_scraper import scrape_product_reviews

reviews = scrape_product_reviews(
    product_ids=["100008054085"],
    max_pages=50,
    review_type="all",
    output_format="json",
    output_path="./reviews.json",
)
```

### 方式 3：subprocess 调用 CLI

```python
import subprocess

result = subprocess.run(
    [
        "python", "-m", "jd_review_scraper",
        "--product-ids", "100008054085,100016647456",
        "--pages", "50",
        "--format", "json",
        "--output", "./reviews.json",
    ],
    capture_output=True,
    text=True,
)
```

---

## Cookie 获取指南（关键步骤）

**云服务器 IP 已被京东风控。** 无 Cookie 时，京东会返回"系统繁忙"或重定向到登录页。

### 如何获取 Cookie：

1. 在本地电脑上用浏览器（Chrome/Edge）打开 `https://www.jd.com`
2. 登录京东账号
3. 按 `F12` 打开开发者工具 → 切换到 **Application/应用** 标签
4. 左侧选择 **Cookies → https://www.jd.com**
5. 找到以下关键字段，复制其值：
   - `pt_key`（最重要）
   - `pt_pin`
   - `thor`
   - `3AB9D23F7A4B3C9B`（或其他类似名称的会话 Cookie）
6. 拼接成字符串格式：
   ```
   pt_key=AAJxxxxxxxxx; pt_pin=jd_xxxxx; thor=xxxxxxxxx
   ```

### Cookie 注入支持：

- **Playwright 方案**：Cookie 注入浏览器上下文，访问商品页时以登录态打开
- **API 方案**：Cookie 注入 `requests.Session`，直接请求评论 API

---

## API 参考

### `scrape_reviews(product_ids, ...)` — 新版统一接口

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `product_ids` | `list[str]` | — | 商品 SKU 列表 |
| `cookies` | `str \| None` | `None` | 浏览器 Cookie 字符串（强烈建议提供） |
| `max_total` | `int` | `500` | 总评论数上限 |
| `date_range` | `tuple[str, str] \| None` | `None` | 日期筛选 `(start, end)`，格式 `YYYY-MM-DD` |
| `score_ratio` | `dict \| None` | `None` | 评分比例，如 `{"good": 0.7, "bad": 0.3}` |
| `strategy` | `str` | `"playwright"` | `playwright` / `api` / `auto` |
| `output_format` | `str` | `"json"` | `json` 或 `csv` |
| `output_path` | `str \| None` | `None` | 输出文件路径 |
| `use_h5` | `bool` | `False` | 使用移动端 H5 页面 |
| `config` | `dict \| None` | `None` | 自定义配置（仅 api 策略生效） |

**返回值:** `dict` — 包含 `reviews`、`summary`、`meta` 三个键。

**策略说明：**

- **`playwright`**（推荐）：浏览器自动化，最稳定，支持 Cookie 注入。资源消耗较高。
- **`api`**：直接 HTTP 请求，速度更快。但如果 IP 被风控且无有效 Cookie，会失败。
- **`auto`**：先尝试 API，失败自动降级到 Playwright。

---

### `scrape_product_reviews(product_ids, ...)` — 旧版接口

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `product_ids` | `list[str]` | — | 商品 SKU 列表 |
| `max_pages` | `int` | `50` | 每商品最多抓多少页 |
| `review_type` | `str` | `"all"` | `all` / `good` / `medium` / `bad` / `picture` |
| `output_format` | `str` | `"json"` | `json` 或 `csv` |
| `output_path` | `str \| None` | `None` | 输出文件路径 |
| `config` | `dict \| None` | `None` | 自定义反爬/超时配置 |

**返回值:** `list[dict]` — 所有评论的扁平列表。

---

### `scrape_shop_reviews(shop_id, ...)`

> ⚠️ **MVP Stub**: 当前版本不自动获取店铺商品列表，返回空列表并打印提示。请使用 `scrape_reviews` + 手动商品 ID。

---

## 评论字段结构

每条评论 dict 包含以下字段：

```json
{
  "product_id": "100008054085",
  "review_id": 123456789,
  "nickname": "jd_user42",
  "content": "商品很好，物流快",
  "score": 5,
  "creation_time": "2026-05-01 10:30:15",
  "product_color": "黑色",
  "product_size": "XL",
  "useful_count": 12,
  "image_count": 2,
  "image_urls": ["https://img.jd.com/1.jpg", "https://img.jd.com/2.jpg"],
  "reply_count": 1,
  "is_anonymous": false
}
```

---

## 技术架构

```
抓取策略层
├── scrape_reviews()              # 统一入口
│   ├── strategy="playwright"   → PlaywrightScraper（浏览器自动化）
│   ├── strategy="api"          → AntiSpider + requests（直接请求）
│   └── strategy="auto"         → API 优先，失败降级 Playwright
│
Playwright 层
├── _launch_browser()             # 启动 Chromium（支持系统浏览器回退）
├── _inject_cookies()             # Cookie 注入
├── _click_comment_tab()          # 点击"商品评价"标签
├── _extract_reviews_from_dom()   # DOM 解析评论
└── _intercept_comment_api()      # 网络请求拦截（JSONP 解析）
│
API 层
├── AntiSpider                    # 反爬：UA 轮换、延迟、重试
│   └── cookies 注入支持（JD-002 新增）
├── _build_comment_url()          # 构造 club.jd.com API URL
└── parse_comments()              # JSON/JSONP → dict 列表
```

---

## 反爬配置（config 字典）

如需自定义，传入 `config` 参数：

```python
config = {
    "min_interval": 2.0,       # 最小请求间隔（秒）
    "max_interval": 4.0,       # 最大请求间隔（秒）
    "max_retries": 5,          # 失败重试次数
    "timeout": 20,             # 请求超时（秒）
    "rate_limit_interval_min": 10.0,
    "rate_limit_interval_max": 20.0,
}

reviews = scrape_reviews(
    product_ids=["100008054085"],
    config=config,
    strategy="api",
)
```

---

## 安装与环境准备

```bash
# 1. 安装 Python 依赖
pip install -r requirements.txt

# 2. 安装 Playwright 浏览器（如果网络不好，可跳过；代码会自动检测系统 Chrome）
playwright install chromium

# 3. 验证导入
python -c "from jd_review_scraper import scrape_reviews; print('OK')"
```

**常见问题：**

| 问题 | 原因 | 解决方案 |
|------|------|----------|
| "系统繁忙" | IP 被风控 | 提供 Cookie |
| 重定向到登录页 | 无 Cookie / IP 风险 | 提供 Cookie |
| Playwright 找不到浏览器 | 未安装 chromium | `playwright install chromium` 或安装系统 Chrome |
| Cookie 获取后仍失败 | Cookie 过期 | 重新从浏览器复制最新 Cookie |

---

## 文件位置

```
/root/.openclaw/workspace/projects/jd-review-scraper/03-源码/
├── jd_review_scraper/
│   ├── __init__.py              # 对外接口（新版 scrape_reviews + 旧版兼容）
│   ├── __main__.py              # CLI
│   ├── scraper.py               # 旧版抓取引擎（API 直调）
│   ├── playwright_scraper.py   # 新版浏览器自动化引擎（JD-002 新增）
│   ├── anti_spider.py           # 反爬模块（Cookie 注入支持，JD-002 新增）
│   ├── parser.py                # 解析器（JSON/JSONP/DOM）
│   ├── output.py                # 输出格式化（JSON/CSV/统计摘要）
│   ├── shop_api.py              # 店铺 API（stub）
│   └── constants.py             # 常量与默认配置
├── tests/                       # 单元测试
├── README.md                      # 使用文档
├── SKILL.md                       # 本文件（Agent 调用规范）
├── requirements.txt               # 依赖清单（新增 playwright）
└── setup.py                       # 包安装配置
```

---

## 适用场景

- 竞品评论监控
- 产品痛点分析
- 情感分析数据源准备
- 电商运营数据收集

---

*Skill 版本: v2.0 (JD-002)*
*维护方: 启明科技（Metanoia）技术部*
