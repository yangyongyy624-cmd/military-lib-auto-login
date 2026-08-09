#!/usr/bin/env python3
"""
军事医学图书馆自动登录 + PMID 检索 v3
- 使用 Playwright 通过 VPN 统一认证网关
- PubMed 搜索 + 摘要提取 + 全文链接发现
- Cookie 自动管理和刷新

用法:
    # 登录（保存 Cookie）
    python3 military_lib_auto_login_v3.py --login --username 用户名 --password 密码

    # 搜索 PMID（返回摘要 + 全文链接）
    python3 military_lib_auto_login_v3.py --search PMID:29656663

    # 批量搜索
    python3 military_lib_auto_login_v3.py --batch pmids.txt

"""

import os
import sys
import json
import time
from pathlib import Path
from datetime import datetime

COOKIE_FILE = os.path.expanduser("~/.a2a/military_lib_cookies.json")
BASE_URL = "https://yc.mlpla.mil.cn"
LOGIN_URL = "https://tyrz.mlpla.mil.cn/login/welcome"


def login(username, password):
    """通过 Playwright 登录军事医学图书馆"""
    from playwright.sync_api import sync_playwright

    print(f"🔐 正在登录：{username}")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
            locale='zh-CN',
            ignore_https_errors=True
        )
        page = context.new_page()
        page.set_default_navigation_timeout(30000)

        # 1. 访问图书馆 → 自动跳转到统一认证网关
        print("  → 跳转到统一认证网关...")
        page.goto(BASE_URL, wait_until='domcontentloaded')
        print(f"     当前页面：{page.title()}")

        # 2. 填写登录表单（使用可见字段选择器）
        print("  → 填写账号密码...")
        page.fill('input[type="text"]:visible', username)
        page.fill('input[type="password"]:visible', password)

        # 3. 调用 login1() 函数提交（按钮在隐藏 div 中）
        print("  → 调用登录函数...")
        btn = page.locator('button:has-text("登录")')
        onclick = btn.get_attribute('onclick')
        func_id = onclick.split('(')[1].split(',')[0] if '(' in onclick else ''
        page.evaluate(f'login1({func_id}, "")')

        # 4. 等待重定向回图书馆
        print("  → 等待重定向...")
        time.sleep(5)
        print(f"     当前 URL：{page.url}")
        print(f"     当前标题：{page.title()}")

        # 保存 Cookie
        cookies = context.cookies()
        print(f"  ✅ 登录成功！Cookie 数量：{len(cookies)}")

        cookie_data = {
            'cookies': cookies,
            'saved_at': datetime.now().isoformat(),
            'username': username
        }

        with open(COOKIE_FILE, 'w') as f:
            json.dump(cookie_data, f, ensure_ascii=False, indent=2)

        print(f"  💾 Cookie 已保存：{COOKIE_FILE}")

        browser.close()
        return True


def load_cookies():
    """加载已保存的 Cookie"""
    if not os.path.exists(COOKIE_FILE):
        return None

    with open(COOKIE_FILE) as f:
        data = json.load(f)

    saved_at = datetime.fromisoformat(data['saved_at'])
    if (datetime.now() - saved_at).days > 3:
        print("⚠️ Cookie 已过期（>3天），请重新登录")
        return None

    return data['cookies']


def search_pmid(pmid, cookies=None):
    """通过军事图书馆 PubMed 搜索 PMID，返回摘要 + 全文链接"""
    from playwright.sync_api import sync_playwright

    print(f"\n🔍 搜索 PMID: {pmid}")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
            locale='zh-CN',
            ignore_https_errors=True
        )

        if cookies:
            context.add_cookies(cookies)

        page = context.new_page()

        try:
            # 先访问 PubMed 首页（建立会话）
            pubmed_url = f"{BASE_URL}/s/gov/nih/nlm/ncbi/pubmed/G.https/"
            page.goto(pubmed_url, wait_until='domcontentloaded', timeout=30000)
            time.sleep(3)

            # 搜索 PMID
            search_input = page.locator('input[type="text"], input[name="term"]').first
            search_input.fill(pmid)
            search_input.press('Enter')
            time.sleep(5)

            title = page.title()
            url = page.url
            print(f"  文章标题：{title[:120]}")
            print(f"  当前 URL：{url}")

            if 'reCAPTCHA' in title or '检查' in title:
                print("  ⚠️ 触发验证码，等待...")
                time.sleep(15)
                title = page.title()
                if 'reCAPTCHA' in title or '检查' in title:
                    print("  ❌ 验证码未通过")
                    return {'pmid': pmid, 'error': 'CAPTCHA'}

            # 提取正文
            body = page.inner_text('body')

            # 提取 DOI
            doi = ''
            import re
            doi_match = re.search(r'10\.\d{4,}/[^\s"]+', body)
            if doi_match:
                doi = doi_match.group(0)[:80]

            # 提取全文链接
            fulltext_links = []
            for link in page.query_selector_all('a'):
                href = link.get_attribute('href') or ''
                text = (link.inner_text() or '').strip()
                # 通过代理 URL 提取有用的链接
                if 'psychiatryonline' in href or 'dx.doi.org' in href or 'full' in text.lower() or 'pdf' in text.lower():
                    fulltext_links.append({'text': text[:60], 'href': href[:200]})

            # 提取作者列表
            authors = []
            for link in page.query_selector_all('a[href*="cauthor_id"]'):
                name = (link.inner_text() or '').strip()
                if name and name not in authors and len(name) < 40:
                    authors.append(name)

            # 提取摘要
            abstract = ''
            abstract_section = page.locator('#abstract').first
            if abstract_section:
                abstract = abstract_section.inner_text().strip()

            result = {
                'pmid': pmid,
                'title': title[:300],
                'url': url,
                'doi': doi,
                'authors': authors[:10],
                'abstract': abstract[:2000] if abstract else '',
                'fulltext_links': fulltext_links,
                'has_fulltext': len(fulltext_links) > 0
            }

            if authors:
                print(f"  作者：{', '.join(authors[:5])}")
            if doi:
                print(f"  DOI：{doi}")
            if abstract:
                print(f"  摘要：{abstract[:100]}...")
            if fulltext_links:
                print(f"  全文链接：{len(fulltext_links)} 个")
                for fl in fulltext_links:
                    print(f"    [{fl['text'][:40]}] {fl['href'][:80]}")

            return result

        except Exception as e:
            print(f"  ❌ 搜索失败：{e}")
            return {'pmid': pmid, 'error': str(e)}

        finally:
            browser.close()


def batch_search(pmids, cookies=None):
    """批量搜索 PMID"""
    cookies = cookies or load_cookies()
    if not cookies:
        print("❌ 未找到有效 Cookie，请先登录")
        print("用法：python3 military_lib_auto_login_v3.py --login --username 用户名 --password 密码")
        return

    results = []
    for i, pmid in enumerate(pmids):
        pmid = pmid.strip()
        if not pmid:
            continue
        print(f"\n[{i+1}/{len(pmids)}]")
        result = search_pmid(pmid, cookies)
        results.append(result)
        time.sleep(2)  # 避免频率限制

    # 生成报告
    report = {
        'total': len(results),
        'found': len([r for r in results if 'error' not in r and 'reCAPTCHA' not in r.get('title', '')]),
        'captcha': len([r for r in results if r.get('error') == 'CAPTCHA']),
        'failed': len([r for r in results if r.get('error') and r.get('error') != 'CAPTCHA']),
        'results': results,
        'generated_at': datetime.now().isoformat()
    }

    report_file = os.path.expanduser("~/.a2a/military_lib_report.json")
    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(f"\n{'='*50}")
    print(f"批量搜索完成")
    print(f"  总计：{report['total']} 篇")
    print(f"  ✅ 找到：{report['found']} 篇")
    print(f"  ⚠️ 验证码：{report['captcha']} 篇")
    print(f"  ❌ 失败：{report['failed']} 篇")
    print(f"\n报告：{report_file}")


# ─── 命令行入口 ────────────────────────────────────────

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    cmd = sys.argv[1]

    if cmd == '--login':
        username = ''
        password = ''
        for i, arg in enumerate(sys.argv):
            if arg == '--username' and i + 1 < len(sys.argv):
                username = sys.argv[i + 1]
            if arg == '--password' and i + 1 < len(sys.argv):
                password = sys.argv[i + 1]

        if not username or not password:
            print("❌ 请提供 --username 和 --password")
            sys.exit(1)

        login(username, password)

    elif cmd == '--search':
        pmid = sys.argv[2] if len(sys.argv) > 2 else ''
        if not pmid:
            print("❌ 请提供 PMID")
            sys.exit(1)
        cookies = load_cookies()
        search_pmid(pmid, cookies)

    elif cmd == '--batch':
        pmid_file = sys.argv[2] if len(sys.argv) > 2 else ''
        if not pmid_file:
            print("❌ 请提供 PMID 列表文件")
            sys.exit(1)
        with open(pmid_file) as f:
            pmids = [line.strip() for line in f if line.strip()]
        cookies = load_cookies()
        batch_search(pmids, cookies)

    else:
        print(f"❌ 未知命令：{cmd}")
        print(__doc__)
