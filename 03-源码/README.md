jd-review-scraper
=================

一键抓取京东店铺商品评论，结构化输出 JSON / CSV。

.. image:: https://img.shields.io/badge/python-3.9+-blue.svg
   :alt: Python 3.9+

功能
----

- **单商品评论抓取**：提供商品 SKU，逐页抓取全部评论。
- **反爬策略**：随机 UA、请求间隔 1–3 秒、指数退避重试、429 自动降速。
- **评论解析**：提取评分、内容、图片、商家回复等字段。
- **多格式导出**：JSON（缩进美化）或 CSV（带 BOM，Excel 兼容）。
- **统计摘要**：总条数、均分、评分分布、带图评论数。
- **Agent 友好**：可作为 Python 库直接导入，也支持命令行调用。

安装
----

.. code-block:: bash

   cd /root/.openclaw/workspace/projects/jd-review-scraper/03-源码/
   pip install -r requirements.txt

或者安装为可导入的包：

.. code-block:: bash

   pip install -e .

使用
----

### 作为 Python 库

.. code-block:: python

   from jd_review_scraper import scrape_product_reviews

   reviews = scrape_product_reviews(
       product_ids=["100008054085", "100016647456"],
       max_pages=20,
       review_type="all",
       output_format="json",
       output_path="./reviews.json",
   )
   print(f"共抓取 {len(reviews)} 条评论")

### 命令行

.. code-block:: bash

   # 抓取单个商品，保存 JSON
   python -m jd_review_scraper --product-ids 100008054085 --output ./reviews.json

   # 抓取多个商品，CSV 格式
   python -m jd_review_scraper --product-ids 100008054085,100016647456 --format csv --output ./reviews.csv

   # 只抓差评，最多 10 页
   python -m jd_review_scraper --product-ids 100008054085 --review-type bad --pages 10 --output ./bad_reviews.json

   # 查看帮助
   python -m jd_review_scraper --help

CLI 参数说明
------------

=================  =========================================================
参数               说明
=================  =========================================================
``--product-ids``   逗号分隔的商品 SKU 列表（与 ``--shop-id`` 二选一）
``--shop-id``       店铺 ID（MVP 阶段为 stub，需手动提供商品 ID）
``--pages``         每个商品最多抓取页数（默认 50）
``--review-type``   评论类型：all / good / medium / bad / picture
``--format``        输出格式：json（默认）或 csv
``--output``        输出文件路径（不指定则只打印统计摘要到 stdout）
``--quiet``         抑制非错误日志输出
=================  =========================================================

输出字段
--------

======================  ======================================
字段                    说明
======================  ======================================
``product_id``           商品 SKU
``review_id``            评论 ID
``nickname``             用户昵称（匿名显示为"匿名用户"）
``content``              评论内容（已 strip）
``score``                评分（1–5）
``creation_time``        评论创建时间
``product_color``        购买颜色
``product_size``         购买尺码
``useful_count``         有用点赞数
``image_count``          图片数量
``image_urls``           图片 URL 列表
``reply_count``          商家回复数
``is_anonymous``          是否匿名
======================  ======================================

测试
----

.. code-block:: bash

   python -m pytest tests/ -v

注意事项
--------

1. **请求频率**：默认 1–3 秒随机间隔，单线程，避免触发反爬。
2. **京东 API 变更**：京东可能随时调整接口格式，如遇解析失败请检查日志中的原始响应。
3. **合规**：仅用于个人分析或研究用途，遵守京东 robots.txt 及用户协议。
4. **MVP 限制**：店铺商品列表自动获取（shop mode）暂未实现，需手动提供商品 ID 列表。

作者
----

启明科技（Metanoia）— wenner 主脑
