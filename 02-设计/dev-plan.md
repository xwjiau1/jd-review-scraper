# JD Review Scraper — 开发方案

**版本：** V1.0
**日期：** 2026-05-08
**项目：** 京东店铺商品评论定向抓取 Skill

---

## 一、技术选型

| 维度 | 选择 | 理由 |
|------|------|------|
| 语言 | Python 3.9+ | 生态丰富，requests/pandas成熟 |
| HTTP库 | requests + urllib3 | 连接池复用、Session保持Cookie |
| 解析 | 内置json模块 | 京东API直接返回JSON |
| 输出 | pandas (CSV) + 内置json | 标准数据处理 |
| 反爬 | 自定义UA池 + random延迟 | 轻量、可控 |

---

## 二、项目结构

```
jd-review-scraper/
├── jd_review_scraper/
│   ├── __init__.py          # 对外接口：scrape_shop_reviews, scrape_product_reviews
│   ├── __main__.py          # CLI入口
│   ├── scraper.py           # 核心抓取逻辑
│   ├── shop_api.py          # 店铺商品列表获取
│   ├── parser.py            # 评论JSON解析
│   ├── anti_spider.py       # 反爬策略（UA轮换、延迟、重试）
│   ├── output.py            # 输出格式化（JSON/CSV/统计）
│   └── constants.py         # 常量（API地址、UA池、默认配置）
├── tests/
│   ├── test_scraper.py
│   ├── test_parser.py
│   └── test_anti_spider.py
├── requirements.txt
├── setup.py                 # 包安装配置
├── README.md                # 使用文档
└── SKILL.md                 # Agent调用说明
```

---

## 三、核心模块设计

### 3.1 scraper.py — 抓取引擎

```python
class ReviewScraper:
    def __init__(self, config=None):
        self.session = requests.Session()
        self.config = config or DEFAULT_CONFIG
        self.anti_spider = AntiSpider(self.session)
    
    def scrape_product(self, product_id, max_pages=50, review_type="all"):
        """单商品评论抓取"""
        reviews = []
        for page in range(max_pages):
            url = build_comment_url(product_id, page, review_type)
            response = self.anti_spider.request(url)
            data = response.json()
            page_reviews = parse_comments(data)
            if not page_reviews:
                break
            reviews.extend(page_reviews)
        return reviews
    
    def scrape_shop(self, shop_id, max_pages_per_product=50):
        """店铺全量抓取：先获取商品列表，再逐个抓取评论"""
        product_ids = get_shop_products(shop_id)
        all_reviews = []
        for pid in product_ids:
            reviews = self.scrape_product(pid, max_pages_per_product)
            all_reviews.extend(reviews)
        return all_reviews
```

### 3.2 anti_spider.py — 反爬策略

```python
class AntiSpider:
    def __init__(self, session):
        self.session = session
        self.ua_pool = USER_AGENT_POOL
        self.last_request_time = 0
    
    def request(self, url, retries=3):
        for attempt in range(retries):
            try:
                self._wait_if_needed()
                headers = self._build_headers()
                response = self.session.get(url, headers=headers, timeout=15)
                
                if response.status_code == 429:
                    time.sleep(random.uniform(5, 10))
                    continue
                
                response.raise_for_status()
                return response
            except requests.exceptions.RequestException as e:
                if attempt == retries - 1:
                    raise
                time.sleep(2 ** attempt)
    
    def _build_headers(self):
        return {
            "User-Agent": random.choice(self.ua_pool),
            "Referer": "https://item.jd.com/",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }
    
    def _wait_if_needed(self):
        elapsed = time.time() - self.last_request_time
        min_interval = random.uniform(1.0, 3.0)
        if elapsed < min_interval:
            time.sleep(min_interval - elapsed)
        self.last_request_time = time.time()
```

### 3.3 parser.py — 解析器

```python
def parse_comments(api_response):
    """解析京东评论API响应"""
    comments = api_response.get("comments", [])
    result = []
    for c in comments:
        result.append({
            "review_id": c.get("id"),
            "user_nickname": c.get("nickname"),
            "content": c.get("content", "").strip(),
            "score": c.get("score"),
            "creation_time": c.get("creationTime"),
            "product_color": c.get("productColor"),
            "product_size": c.get("productSize"),
            "useful_count": c.get("usefulVoteCount", 0),
            "image_count": c.get("imageCount", 0),
            "image_urls": [img.get("imgUrl") for img in c.get("images", [])],
            "reply_count": len(c.get("replies", [])),
        })
    return result
```

### 3.4 shop_api.py — 店铺商品列表

```python
def get_shop_products(shop_id):
    """通过店铺ID获取在售商品ID列表"""
    # 方案1：通过京东店铺页面HTML解析商品列表
    # 方案2：通过搜索API：search.jd.com/Search?shop=xxx
    # MVP阶段先支持手动输入商品ID列表，shop_api作为扩展
    pass
```

### 3.5 output.py — 输出格式化

```python
def to_json(reviews, filepath):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(reviews, f, ensure_ascii=False, indent=2)

def to_csv(reviews, filepath):
    df = pd.DataFrame(reviews)
    df.to_csv(filepath, index=False, encoding="utf-8-sig")

def generate_summary(reviews):
    """生成统计摘要"""
    scores = [r["score"] for r in reviews if r.get("score")]
    return {
        "total": len(reviews),
        "avg_score": sum(scores) / len(scores) if scores else 0,
        "score_distribution": {s: scores.count(s) for s in range(1, 6)},
        "with_image": sum(1 for r in reviews if r.get("image_count", 0) > 0),
    }
```

---

## 四、CLI接口

```bash
# 店铺模式
python -m jd_review_scraper --shop-id 1000004123 --pages 50 --output ./reviews.json

# 商品列表模式
python -m jd_review_scraper --product-ids 100008054085,100016647456 --format csv

# 指定评论类型
python -m jd_review_scraper --product-ids 100008054085 --review-type bad --pages 10
```

---

## 五、Agent Skill 调用规范

```python
# 方式1：直接导入
from jd_review_scraper import scrape_shop_reviews, scrape_product_reviews

reviews = scrape_product_reviews(
    product_ids=["100008054085"],
    max_pages=50,
    output_format="json"
)

# 方式2：subprocess调用
import subprocess
result = subprocess.run(
    ["python", "-m", "jd_review_scraper", "--product-ids", "100008054085"],
    capture_output=True,
    text=True
)
```

---

## 六、开发排期

| 阶段 | 内容 | 文件 | 工期 |
|------|------|------|------|
| 1 | 常量 + 反爬模块 | constants.py, anti_spider.py | 2h |
| 2 | 评论抓取引擎 | scraper.py | 2h |
| 3 | 解析器 | parser.py | 1h |
| 4 | 输出格式化 | output.py | 1h |
| 5 | 对外接口 + CLI | __init__.py, __main__.py | 1h |
| 6 | 店铺商品列表 | shop_api.py | 1h |
| 7 | 测试 + 文档 | tests/, README.md, SKILL.md | 2h |
| **合计** | | | **约10h（1天）** |

---

## 七、风险与应对

| 风险 | 应对 |
|------|------|
| 京东API返回加密数据 | 预留Selenium/Playwright降级方案 |
| IP被封 | 支持代理配置（环境变量或参数） |
| 验证码拦截 | 检测到验证码时抛出异常，提示手动处理 |
| 店铺商品列表获取困难 | MVP阶段优先支持直接输入商品ID列表 |

---

*方案制定：wenner（启明科技主脑）*
*制定日期：2026-05-08*
