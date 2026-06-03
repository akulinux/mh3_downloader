# 漫画下载器 (Manga Downloader) v4.13

多站点智能漫画下载工具，自动识别URL/关键词，多线程并发下载，支持PDF/ZIP多格式输出。

## 支持网站

| 网站 | 适配器 | URL格式 |
|------|--------|---------|
| 禁漫天堂 (18comic.vip) | `Comic18Site` | `/photo/{id}`, `/album/{id}` |
| 包子漫画 (dzmanga) | `DzMangaSite` | 待完善 |
| 无极漫画 (wujinhtbk) | `WuJinSite` | 待完善 |

## 环境要求

- Python 3.8+
- 网络代理（18comic 需科学上网 + 本地代理）

## 快速安装

```bash
pip install -r requirements.txt
```

## 基础用法

```bash
# 下载单话
python main.py https://18comic.vip/photo/1443509

# 下载整部漫画
python main.py https://18comic.vip/album/123456

# 关键词搜索下载
python main.py "一人之下"
```

## 高级选项

```bash
# 多线程极速下载（8线程）
python main.py URL -t 8

# 输出ZIP格式
python main.py URL -f zip

# 输出 PDF + ZIP
python main.py URL -f both

# 指定输出目录 + 保留原始图片文件
python main.py URL -o ./my_comics --keep

# 图片格式转换（webp → png）
python main.py URL --img-format png

# 无头模式（不弹出浏览器，需要cookie已缓存）
python main.py URL --headless

# 禁用 Cookie 持久化（每次都打开浏览器）
python main.py URL --no-cookie-persist

# 查看帮助
python main.py --help
```

## 完整参数列表

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `target` | URL 或搜索关键词 | (必填) |
| `-o, --output-dir` | 输出目录 | `./output` |
| `-f, --format` | 输出格式：pdf / zip / both | pdf |
| `-t, --threads` | 下载线程数 | 4 |
| `--keep` | 保留原始图片（不删除临时文件） | 否 |
| `--img-format` | 图片格式：original / jpg / png / webp | original |
| `--headless` | 无头模式（不弹出浏览器窗口） | 否 |
| `--no-descramble` | 禁用反扰乱（18comic） | 否 |
| `--no-cdn-fallback` | 禁用 CDN 域名自动切换 | 否 |
| `--no-cookie-persist` | 禁用 Cookie 持久化 | 否 |
| `--list` | 列出支持网站 | - |

## 配置文件 (`option.yml`)

```yaml
download:
  threads: 4               # 并发线程数
  request:
    timeout: 30             # 请求超时(秒)
    delay: 1                # 章节间延迟(秒)
  retry:
    max_retries: 3          # 最大重试
  cdn_fallback: true        # CDN 域名自动切换
  skip_existing: true       # 跳过已有文件

output:
  format: pdf               # pdf / zip / both
  keep_images: false        # 保留原始图片
  image_format: original    # original / jpg / png / webp
  pdf:
    dpi: 200
    quality: 95

comic18:
  cf_timeout: 60            # CF 验证等待时间(秒)
  browser_visible: true     # 浏览器可见(过CF更稳)
  browser_headless: false   # 无头模式(false才生效)
  cookie_persist: true      # Cookie持久化(复用免浏览器)
  descramble: true          # 反扰乱
```

## Cookie 持久化机制 (v4.13)

首次运行时打开浏览器通过 Cloudflare 验证，验证通过后 **Cookie 自动保存**到
`.codebuddy/cookies_18comic.json`。后续运行时直接从磁盘加载 Cookie，
**无需重新打开浏览器**，启动速度从 20+ 秒降到秒级。

Cookie 过期后自动重新获取。可用 `--no-cookie-persist` 禁用此功能。
