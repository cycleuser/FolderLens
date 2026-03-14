# FolderLens 说明文档

## 软件名称：FolderLens
## 版本号：1.0.0

## 1. 基本介绍

FolderLens 是一款基于 PySide6 (Qt for Python) 构建的现代化文件和文件夹导航、管理和搜索工具。它提供直观的文件系统浏览体验，支持异步计算文件夹大小、实时搜索以及基本的文件操作。

![](./images/01_Start.png)

主要功能包括：
- **文件浏览**：以树状结构显示文件系统，包含名称、类型、修改时间和大小等详细信息。
- **异步大小计算**：文件夹大小在后台异步计算，不会阻塞主界面。
- **搜索与过滤**：支持按名称实时搜索和过滤文件/文件夹。
- **多语言支持**：内置中文和英文界面支持。
- **右键菜单**：提供打开、删除、复制路径等常用文件操作。
- **跨平台支持**：支持 Windows、macOS 和 Linux。

## 2. 运行环境

- **操作系统**：Windows 10/11、macOS 10.14+、Linux
- **Python 版本**：Python 3.8+
- **依赖库**：PySide6 >= 6.4.0

## 3. 安装过程

### 3.1 使用 pip 安装 (推荐)

您可以直接从 PyPI 安装 FolderLens：

```bash
pip install folderlens
```

### 3.2 从源码安装 (Git)

如果您想体验最新功能或进行开发，可以从 GitHub 源码安装：

1. 克隆仓库：
   ```bash
   git clone https://github.com/EasyCam/FolderLens.git
   cd FolderLens
   ```

2. 安装依赖并运行：
   ```bash
   pip install -e .
   ```

   如果是开发环境，建议安装开发依赖：
   ```bash
   pip install -e ".[dev]"
   ```

## 4. 使用说明

### 4.1 启动软件

安装完成后，可以通过命令行直接启动：

```bash
folderlens
```

或者作为 Python 模块运行：

```bash
python -m folderlens
```

### 4.2 界面功能

#### 文件夹选择
点击"打开路径"按钮或在路径输入框中输入目标路径并按回车。软件会更新文件树显示选定目录的内容，并在后台异步计算文件夹大小。

![](./images/02_OpenPath.png)

#### 修改语言
在顶部工具栏中选择语言下拉框，即可切换中英文界面。

![](./images/03_ChangeLang.png)

#### 搜索功能
在底部操作栏的搜索框中输入关键字，即可实时过滤显示匹配的文件和文件夹。

![](./images/04_Search.png)

#### 清空视图
点击底部操作栏的清除按钮，可以清空当前视图。

![](./images/05_Clear.png)

## 5. 协议

本项目采用 GPLv3 许可证。
