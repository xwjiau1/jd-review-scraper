from setuptools import setup, find_packages

setup(
    name="jd-review-scraper",
    version="1.0.0",
    description="Scrape JD product reviews and export structured data (JSON/CSV).",
    author="Metanoia Tech",
    packages=find_packages(),
    python_requires=">=3.9",
    install_requires=[
        "requests>=2.31.0",
        "pandas>=2.0.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.4.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "jd-review-scraper=jd_review_scraper.__main__:main",
        ],
    },
)
