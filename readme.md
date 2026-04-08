# PWNI

PWNI 是一个专门为 CTF Pwn 题目设计的 libc 管理工具，可以自动识别、下载和修补二进制文件使用的 libc 版本。

## 主要功能
* 版本识别: 自动识别 libc.so.6 的发行版和信息
* 自动下载: 从多个镜像源自动下载对应的`libc`和`ld` 文件
* 自动修补：自动 patchelf 二进制文使其使用对应的libc 和 ld 文件
* 缓存机制: 已经下载的libc 会被缓存，避免重复下载

## 如何安装

### 系统依赖
要求存在如下软件
```bash
# Ubuntu/Debian
sudo apt-get update
sudo apt-get install -y patchelf binutils zstd

# 验证安装
patchelf --version
zstd --version
strings --version
```

## 命令用法

### 1. 识别 libc 版本
```bash
pwni parse -l <libc文件路径>

# eg.
pwni parse -l ./libc.so.6
```

***输出：***
```txt
发行版: ubuntu
版本号: 2.35-0ubuntu3.10
架构: amd64
包名: libc6
```

### 2. 下载 libc (download) 
根据提供的 libc.so.6 文件，自动下载完整的libc 包
```bash
pwni download -l <libc文件路径> [--cache-dir <缓存目录>]

# eg.
# 基本用法
pwni download -l ./libc.so.6

# 指定缓存目录
pwni download -l ./libc.so.6 --cache-dir ./my_cache
```

***输出:***
```txt
[*] 分析 libc 文件： ./libc.so.6
[+] 识别到版本: ubuntu 2.35-0ubuntu3.10 (amd64)
[*] 开始下载libc: ubuntu 2.35-0ubuntu3.10 (amd64)
[+] 下载完成，文件保存在: /home/user/.cache/pwni-cache/ubuntu_2.35-0ubuntu3.10_amd64
```

### 3.自动 patchelf
```bash
pwni fix -l <libc文件路径> -b <二进制文件> [-o <输出目录>] [--cache-dir <缓存目录>]
```

**参数说明:**

* -l, --libc：提供的 libc.so.6 文件路径（必需）
* -b, --binary：需要修补的二进制文件路径（必需）
* -o, --output：输出目录，用于存放下载的 libc 和 ld（可选）
* --cache-dir：自定义缓存目录（可选，默认 ~/.cache/pwni-cache）

**示例:**
```bash
# 基本用法（使用默认缓存）
pwni fix -l ./libc.so.6 -b ./pwn

# 指定输出目录
pwni fix -l ./libc.so.6 -b ./pwn -o ./libs

# 完整示例
pwni fix -l ./test/libc.so.6 -b ./test/pwn -o ./output
```


## 默认缓存地址
```txt
~/.cache/pwni-cache/
├── metadata.json                          # 元数据缓存
├── ubuntu_2.35-0ubuntu3.10_amd64/        # 具体版本目录
│   ├── libc.so.6                          # 下载的 libc
│   └── ld-linux-x86-64.so.2              # 下载的链接器
└── ubuntu_2.31-0ubuntu9.9_amd64/
    ├── libc.so.6
    └── ld-linux-x86-64.so.2
```

:::important
注意：本工具目前仅支持 Ubuntu 发行版的 libc，其他发行版的支持将在后续版本添加
:::

如何编译
```
python -m venv venv
pip install -r ./requirements.txt

pyinstaller --onefile --name pwni --console --clean --noconfirm pwni.py
```