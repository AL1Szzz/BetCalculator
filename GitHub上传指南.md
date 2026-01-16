# 🎯 BetCalculator 项目 - GitHub 上传指南

亲爱的 Master，这是一份详细的指南，帮助您将优化后的 BetCalculator 项目上传到 GitHub。

## 📋 准备工作

1. **注册 GitHub 账号**：如果您还没有 GitHub 账号，请先访问 [GitHub](https://github.com/) 注册一个。

2. **安装 Git**：
   - 访问 [Git 官网](https://git-scm.com/) 下载并安装 Git
   - 安装完成后，打开命令行输入 `git --version` 确认安装成功

3. **配置 Git**：
   ```bash
   git config --global user.name "您的 GitHub 用户名"
   git config --global user.email "您的 GitHub 邮箱"
   ```

## 🚀 上传步骤

### 步骤 1：创建本地 Git 仓库

在项目根目录下打开命令行，执行以下命令：

```bash
# 初始化 Git 仓库
git init

# 将所有文件添加到暂存区（.gitignore 会自动忽略不需要的文件）
git add .

# 提交代码到本地仓库
git commit -m "🎉 首次提交：优化后的 BetCalculator 项目"
```

### 步骤 2：在 GitHub 上创建新仓库

1. 登录 GitHub
2. 点击右上角的 "+" 图标，选择 "New repository"
3. 填写仓库信息：
   - **Repository name**：建议使用 "BetCalculator"
   - **Description**：可以填写 "一个功能强大的博彩计算器，支持多笔交易分析、套利计算等功能"
   - **Visibility**：选择 "Public"（公开）或 "Private"（私有）
4. 点击 "Create repository"

### 步骤 3：关联远程仓库并推送

在 GitHub 仓库页面复制仓库的 HTTPS 或 SSH 地址，然后在命令行执行：

```bash
# 关联远程仓库
git remote add origin https://github.com/您的用户名/BetCalculator.git

# 推送代码到远程仓库（首次推送需要 -u 参数）
git push -u origin main
```

## 📁 项目文件说明

上传到 GitHub 的项目包含以下核心文件和目录：

- **main.py**：主程序入口文件
- **core/**：核心计算模块
- **ui/**：用户界面组件
- **config/**：配置文件
- **utils/**：工具函数
- **build_exe_with_random_auth.bat**：EXE 打包工具
- **requirements.txt**：项目依赖清单
- **.gitignore**：Git 忽略文件配置
- **GitHub上传指南.md**：本指南文件

## 🎨 项目特点

- ✅ 支持白天/夜间模式切换
- ✅ 多笔交易分析功能
- ✅ 套利计算与风险对冲
- ✅ 历史记录管理（左右布局）
- ✅ 用户认证系统
- ✅ 一键打包成 EXE 功能

## 🔧 常用 Git 命令

```bash
# 查看当前状态
git status

# 查看提交历史
git log

# 拉取最新代码
git pull

# 推送修改
git push

# 创建新分支
git branch 新分支名

# 切换分支
git checkout 分支名
```

## 💡 注意事项

1. **不要上传敏感信息**：项目中的认证信息（UID 和密码）是动态生成的，不会被上传到 GitHub

2. **定期更新**：建议定期提交代码更新，保持 GitHub 仓库与本地代码同步

3. **版本管理**：可以使用 Git 标签来标记重要版本：
   ```bash
   git tag v1.0.0
   git push --tags
   ```

4. **协作开发**：如果有其他开发者参与，可以使用 Pull Request 机制进行代码审核

## 🎉 完成

恭喜您，项目已经成功上传到 GitHub！现在您可以在 GitHub 上查看、管理和分享您的项目了。

如果您在上传过程中遇到任何问题，欢迎随时向我询问，我会耐心为您解答的 😊

---

💖 祝您使用愉快！
