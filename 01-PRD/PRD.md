# JD Review Scraper — 产品需求文档 (PRD)

**版本：** V1.0
**日期：** 2026-05-08
**项目：** 京东店铺商品评论定向抓取 Skill
**目标产出：** 可供任意 Agent 调用的通用 Python Skill（封装为函数/CLI/服务）

---

## 一、产品定位

**名称：** `jd-review-scraper`
**Slogan：** 一键抓取京东店铺全量评论，结构化输出
**核心价值：** 让任意 Agent 只需提供店铺ID或商品ID列表，即可获得结构化的用户评论数据

---

## 二、目标用户

| 用户 | 场景 |
|------|------|
| 电商运营 Agent | 监控竞品店铺评论，分析用户痛点 |
| 产品调研 Agent | 收集用户对某类商品的真实反馈 |
| 数据分析 Agent | 批量获取评论数据进行情感分析 |
| 个人用户 | 手动查看某店铺所有商品的评价汇总 |

---

## 三、功能架构

```
输入层 → 抓取引擎 → 反爬策略 → 解析层 → 输出层

输入层：
  - 店铺ID（如 jd.com/shop/xxx）→ 自动获取在售商品列表
  - 商品ID列表（直接指定）
  - 抓取配置（评论类型、页数上限、输出格式）

抓取引擎：
  - 商品列表获取（店铺→商品ID）
  - 评论分页抓取（单商品多页评论）
  - 并发控制（避免触发反爬）

反爬策略：
  - User-Agent 轮换池
  - 随机请求间隔（1-3秒）
  - 请求重试机制（指数退避）
  - Cookie 会话保持
  - 限流检测与自动降速

解析层：
  - 京东评论 API 响应解析（JSON）
  - 字段映射与清洗
  - 去重（同一用户同商品）

输出层：
  - JSON 结构化数据
  - CSV 表格导出
  - 统计摘要（评分分布、关键词）
```

---

## 四、核心功能详细设计

### 4.1 模块一：输入解析

**输入方式 A：店铺ID模式**
```python
from jd_review_scraper import scrape_shop_reviews

reviews = scrape_shop_reviews(
    shop_id="1000004123",      # 京东店铺ID
    max_pages_per_product=50,  # 每个商品最多抓50页
    review_type="all",         # all | good | medium | bad | picture
    output_format="json",      # json | csv
    output_path="./reviews/"   # 输出目录
)
```

**输入方式 B：商品ID列表模式**
```python
from jd_review_scraper import scrape_product_reviews

reviews = scrape_product_reviews(
    product_ids=["100008054085", "100016647456"],
    max_pages=50,
    review_type="all",
    output_format="csv"
)
```

**输入方式 C：CLI 命令行**
```bash
python -m jd_review_scraper --shop-id 1000004123 --pages 50 --output ./reviews.json
python -m jd_review_scraper --product-ids 100008054085,100016647456 --format csv
```

### 4.2 模块二：评论抓取引擎

**京东评论 API 分析：**
```
GET https://club.jd.com/comment/productPageComments.action?
  productId=100008054085
  &score=0          # 0=全部, 1=差评, 2=中评, 3=好评, 5=带图
  &sortType=5        # 5=默认排序, 6=时间排序
  &page=0            # 页码（0-based）
  &pageSize=10       # 每页条数（最大10）
  &isShadowSku=0
  &fold=1
```

**响应结构：**
```json
{
  "comments": [
    {
      "id": 123456789,
      "nickname": "jd_xxx",
      "content": "商品很好，物流快",
      "creationTime": "2026-05-01 10:30:15",
      "score": 5,
      "productColor": "黑色",
      "productSize": "XL",
      "usefulVoteCount": 12,
      "imageCount": 2,
      "images": [{"id": "xxx", "imgUrl": "..."}]
    }
  ],
  "productCommentSummary": {
    "goodRateShow": 98,
    "commentCount": 12345,
    "goodCount": 12000,
    "generalCount": 300,
    "poorCount": 45
  }
}
```

**抓取策略：**
1. 单商品分页抓取：从page=0开始，逐页递增，直到无数据或达到max_pages
2. 每页间隔：1-3秒随机延迟
3. 失败重试：最多3次，指数退避（1s → 2s → 4s）
4. 限流检测：HTTP 403/429时自动延长间隔至5-10秒

### 4.3 模块三：反爬策略

| 策略 | 实现方式 |
|------|----------|
| User-Agent轮换 | 预置10个主流浏览器UA，随机选择 |
| 请求间隔 | random.uniform(1.0, 3.0) |
| Cookie保持 | requests.Session() 复用连接 |
| Referer设置 | 模拟从商品详情页跳转 |
| 重试机制 | urllib3.util.retry，最多3次 |
| 限流退避 | 检测到429时sleep(5-10s)再重试 |
| 单IP限速 | 默认每秒最多1个请求 |

### 4.4 模块四：数据输出

**输出字段：**
```
- product_id        # 商品ID
- product_name      # 商品名称（如可获取）
- review_id         # 评论ID
- user_nickname     # 用户昵称
- content           # 评论内容
- score             # 评分（1-5）
- creation_time     # 评论时间
- product_color     # 购买颜色
- product_size      # 购买尺码
- useful_count      # 有用点赞数
- image_count       # 图片数量
- image_urls        # 图片URL列表
- reply_count       # 商家回复数
- is_anonymous      # 是否匿名
```

**输出格式：**
- JSON：列表格式，每商品一个文件或全部合并
- CSV：标准表格，含表头
- 统计摘要：评分分布、时间分布、关键词频率

---

## 五、技术约束

### 5.1 技术栈
- Python 3.9+
- requests（HTTP请求）
- pandas（CSV导出）
- urllib3（连接池管理）
- 可选：fake-useragent（UA轮换）

### 5.2 反爬合规
- 请求频率不超过每秒1次
- 单IP每日请求总量不超过10000次
- 遇到验证码时停止并提示用户
- 不抓取个人隐私信息（手机号、地址等）

### 5.3 性能约束
- 单商品100页评论抓取时间：约3-5分钟
- 内存占用：流式处理，不一次性加载全部数据
- 并发：默认单线程（避免触发反爬），可选多线程（带限速）

---

## 六、异常处理

| 异常场景 | 处理方案 |
|----------|----------|
| 商品不存在或已下架 | 跳过，记录日志 |
| 评论为空（无评论商品） | 正常返回空列表 |
| HTTP 403/429（限流） | 延长间隔至5-10s，重试3次后跳过 |
| HTTP 500+ | 标记失败，重试3次后跳过 |
| JSON解析失败 | 记录原始响应，跳过该页 |
| 网络超时 | 重试，超时时间15s |

---

## 七、Skill 接口规范

作为通用 Skill，需满足以下调用标准：

```python
# 方式1：函数式调用
from jd_review_scraper import scrape_shop_reviews, scrape_product_reviews

# 方式2：Agent 通过 subprocess 调用 CLI
import subprocess
result = subprocess.run([
    "python", "-m", "jd_review_scraper",
    "--shop-id", "1000004123",
    "--output", "./reviews.json"
], capture_output=True, text=True)

# 方式3：HTTP 服务（可选扩展）
# python -m jd_review_scraper.server --port 8080
```

---

## 八、里程碑

| 阶段 | 内容 | 工期 |
|------|------|------|
| MVP | 单商品评论抓取 + JSON输出 | 1天 |
| V1.1 | 店铺商品列表获取 + 批量抓取 | +1天 |
| V1.2 | 反爬优化 + CSV导出 + 统计摘要 | +1天 |

---

## 九、风险

1. **京东API变更：** 京东可能随时修改评论API接口，需预留接口适配层
2. **反爬升级：** 京东可能增加验证码、IP封禁，需持续更新反爬策略
3. **法律合规：** 需遵守京东robots.txt和用户协议，仅用于个人/研究用途
4. **数据时效：** 评论数据实时变化，抓取结果仅代表当时快照

---

*文档生成：2026-05-08*
*制定人：wenner（启明科技主脑）*
