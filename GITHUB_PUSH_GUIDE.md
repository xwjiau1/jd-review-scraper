# GitHub 仓库推送指南

## 方式一：使用 GitHub 网页创建仓库（推荐）

### 步骤 1：在 GitHub 创建新仓库

1. 打开 https://github.com/new
2. 填写仓库信息：
   - **Repository name**：`jd-review-scraper`（或你喜欢的名字）
   - **Description**：京东商品评论定向抓取工具
   - **Visibility**：Public（或 Private）
   - **不要勾选** "Initialize this repository with a README"
3. 点击 **Create repository**

### 步骤 2：本地推送

```bash
# 1. 进入项目目录
cd jd-review-scraper-github-final

# 2. 初始化 git 仓库
git init

# 3. 添加所有文件
git add .

# 4. 提交初始版本
git commit -m "Initial commit: JD review scraper with SQLite storage, date filtering, and bad review classification"

# 5. 添加远程仓库（把 YOUR_USERNAME 换成你的 GitHub 用户名）
git remote add origin https://github.com/YOUR_USERNAME/jd-review-scraper.git

# 6. 推送到 main 分支
git branch -M main
git push -u origin main
```

---

## 方式二：使用 GitHub CLI（gh）创建仓库

如果你已经安装了 [GitHub CLI](https://cli.github.com/)：

```bash
# 1. 进入项目目录
cd jd-review-scraper-github-final

# 2. 初始化并提交
git init
git add .
git commit -m "Initial commit"

# 3. 创建 GitHub 仓库并推送
git branch -M main
gh repo create jd-review-scraper --public --source=. --push
```

创建 Private 仓库：
```bash
gh repo create jd-review-scraper --private --source=. --push
```

---

## 方式三：已有仓库追加推送

如果你已经在 GitHub 创建了空仓库：

```bash
cd jd-review-scraper-github-final
git init
git add .
git commit -m "Initial commit"

# 用你的仓库地址替换下面这行
git remote add origin https://github.com/你的用户名/jd-review-scraper.git

git branch -M main
git push -u origin main
```

---

## 验证推送成功

推送完成后，打开你的 GitHub 仓库页面（如 `https://github.com/YOUR_USERNAME/jd-review-scraper`），确认以下文件都在：

```
├── cli.py
├── core/
├── storage/
├── utils/
├── tests/
├── README.md
├── LICENSE
├── .gitignore
├── 京东评论抓取方案.md
└── GITHUB_PUSH_GUIDE.md
```

---

## 常见问题

**Q：推送时提示权限 denied？**
- 检查是否已配置 GitHub SSH 密钥，或使用 HTTPS 并输入 Personal Access Token
- 参考：https://docs.github.com/en/authentication

**Q：仓库已经存在 README，推送冲突？**
- 如果创建仓库时勾选了 "Add a README"，先执行 `git pull origin main --rebase` 再 push

**Q：想改仓库名？**
- GitHub 仓库 Settings -> Repository name 直接修改
- 本地执行 `git remote set-url origin https://github.com/用户名/新仓库名.git`
