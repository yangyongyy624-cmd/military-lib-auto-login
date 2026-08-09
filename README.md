# 军事医学图书馆自动登录 + PMID 检索

> 使用 Playwright 自动化访问军事医学图书馆（VPN 统一认证网关），实现 PubMed 文章搜索、摘要提取和全文链接发现。

## 功能

- 🔐 **自动登录** — 通过 VPN 统一认证网关自动登录
- 🔍 **PMID 搜索** — 通过图书馆代理访问 PubMed 搜索文章
- 📄 **摘要提取** — 自动提取标题、作者、DOI、摘要
- 🔗 **全文链接发现** — 自动发现全文下载链接（Psychiatry Online 等）
- 📊 **批量搜索** — 支持批量 PMID 搜索 + JSON 报告生成

## 快速开始

### 安装依赖

```bash
pip install playwright
playwright install chromium
```

### 使用

```bash
# 1. 登录（保存 Cookie）
python3 military_lib_auto_login_v3.py --login --username YOUR_USERNAME --password YOUR_PASSWORD

# 2. 搜索 PMID
python3 military_lib_auto_login_v3.py --search 29656663

# 3. 批量搜索
python3 military_lib_auto_login_v3.py --batch pmids.txt
```

## 输出示例

```
🔍 搜索 PMID: 29656663
  文章标题：Efficacy and Safety of Intranasal Esketamine for the Rapid Reduction of Symptoms of Depression and Suicidality...
  作者：Carla M Canuso, Jaskaran B Singh, Maggie Fedgchin, Larry Alphs, Rosanne Lane
  DOI：10.1176/appi.ajp.2018.17060720.
  摘要：Abstract

Objective: The authors compared the efficacy of standard-of-care treatment plus intranasal...
  全文链接：4 个
    [Atypon] /s/org/psychiatryonline/G.https/doi/10.1176/appi.ajp.2018.17060720...
```

## 技术细节

### 全文检索流程

```
1. PubMed MCP 搜索 → 获取文章信息（标题/作者/DOI/摘要）+ 检查 PMC 号
2. PMC 开放获取 → 有 PMC 号 → 直接下载 PDF（免费，~60% 成功率）
3. 军事医学图书馆 → Fallback 确认文章存在 + 提供全文链接
```

### 工具定位

| 工具 | 定位 | 成功率 |
|------|------|--------|
| PubMed MCP | 首选搜索 | 100% |
| PMC 开放获取 | 首选下载 | ~60% |
| 军事医学图书馆 | Fallback 确认 | 100%（搜索）|

### 已知限制

- PDF 下载可能被出版商的 Cloudflare 保护阻挡（需人工浏览器访问）
- Cookie 有效期约 3 天，过期需重新登录

## 文件说明

| 文件 | 说明 |
|------|------|
| `military_lib_auto_login_v3.py` | 主脚本 |
| `~/.a2a/military_lib_cookies.json` | Cookie 缓存（自动管理） |
| `~/.a2a/military_lib_report.json` | 批量搜索报告 |

## 许可证

MIT

---

*本文档由 A2A 多 Agent 系统生成*
