#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cbeta_client.py  v3.3  CBETA API 客戶端 for BuddhaNLP Pipeline

CBETA API v3.6.9  https://cbdata.dila.edu.tw/stable

支援指令:
  toc      <work>                        目次（巢狀結構）
  juan     <work> <N>                    單卷全文（前500字預覽）
  search   <work> <詞>                   全文搜尋（term_hits）
  kwic     <work> <詞> [卷數]            KWIC 檢索
  fulltext <work> <end> [--start <N>]    逐卷全文擷取（可指定起始卷）
  lines    <lb_start> <lb_end>           行範圍擷取

Work ID（直接使用，不做轉換）:
  T1579   瑜伽師地論（100卷）
  T1585   成唯識論（10卷）
  T1594   攝大乘論本（3卷，玄奘）
  T1592   攝大乘論本（3卷，真諦）
  T0676   解深密經（5卷）
  T0099   雜阿含經
  T0220   大般若波羅蜜多經

修正記錄:
  v3.3  fulltext 新增 --start <N> 參數，支援分段擷取（例: fulltext T1579 50 --start 35）
        _strip_html 新增移除 <head>...</head>，解決書名重複問題
  v3.2  _strip_html 新增 span.lb 整體移除（含內容）
  v3.1  修正 header（加 User-Agent / Accept）
        修正 get_juan_html_raw 相容兩種 results 格式
        normalize_work 不做任何轉換
"""

import re, sys, time, json, logging
from typing import Optional

try:
    import requests
except ImportError:
    raise ImportError("pip install requests")

logger = logging.getLogger(__name__)

BASE_URL = "https://cbdata.dila.edu.tw/stable"
REFERER  = "https://cbetaonline.dila.edu.tw/"


# ── Work ID 正規化（不轉換，直接回傳）──────────────────────────
def normalize_work(raw: str) -> str:
    """CBETA API 使用原始短格式（T1579, T0676），直接回傳不轉換"""
    return raw.strip()


# ── HTML 工具函式 ────────────────────────────────────────────────
def _strip_html(html: str) -> str:
    """
    清除 CBETA HTML 標記，回傳純文字。
    處理順序：
      1. 移除 <head>...</head>（含 <title> 書名，避免重複）← v3.3 新增
      2. 移除 span.lb（含內部 lb 標記文字）
      3. 移除 noteAnchor / lineHead anchor
      4. 移除所有 HTML 標籤
      5. 還原 HTML 實體
      6. 壓縮空白
    """
    # v3.3: 移除 <head> 區塊，避免 <title> 書名混入正文造成重複
    html = re.sub(r'<head[^>]*>.*?</head>', '', html, flags=re.DOTALL)
    # v3.2: 移除 span.lb（含其文字內容）
    html = re.sub(r'<span[^>]*class="lb"[^>]*>.*?</span>', '', html, flags=re.DOTALL)
    html = re.sub(r'<a[^>]*class="[^"]*noteAnchor[^"]*"[^>]*>.*?</a>', '', html, flags=re.DOTALL)
    html = re.sub(r'<a[^>]*class="[^"]*lineHead[^"]*"[^>]*>.*?</a>', '', html, flags=re.DOTALL)
    html = re.sub(r'<[^>]+>', '', html)
    html = html.replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>').replace('&nbsp;', ' ')
    return re.sub(r'\s+', '', html).strip()


def _html_with_lb(html: str) -> tuple:
    """
    回傳 (純文字, [(lb_str, char_offset), ...])
    支援兩種 lb 格式:
      - T0676: <a class="lineHead" id="T16n0676_p0688b06" ...>
      - T1579: <span class="lb" id="T30n1579_p0279a01">
    """
    def sub_lb(m):
        lb = m.group(1).split('_p')[-1]
        return f'\x00LB:{lb}\x00'

    html2 = re.sub(r'<head[^>]*>.*?</head>', '', html, flags=re.DOTALL)
    html2 = re.sub(
        r'<a[^>]*class="[^"]*lineHead[^"]*"[^>]*id="(T\d+n\d+_p[0-9a-c]+)"[^>]*>.*?</a>',
        sub_lb, html2, flags=re.DOTALL)
    html2 = re.sub(
        r'<span[^>]*class="lb"[^>]*id="(T\d+n\d+_p[0-9a-c]+)"[^>]*>.*?</span>',
        sub_lb, html2, flags=re.DOTALL)
    html2 = re.sub(r'<a[^>]*class="[^"]*noteAnchor[^"]*"[^>]*>.*?</a>', '', html2, flags=re.DOTALL)
    html2 = re.sub(r'<[^>]+>', '', html2)
    html2 = html2.replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>').replace('&nbsp;', ' ')

    result, lb_positions = [], []
    i = 0
    while i < len(html2):
        if html2[i] == '\x00' and html2[i:i+4] == '\x00LB:':
            end = html2.find('\x00', i + 1)
            if end >= 0:
                lb_positions.append((html2[i+4:end], len(result)))
                i = end + 1
                continue
        if html2[i] not in (' ', '\n', '\r', '\t'):
            result.append(html2[i])
        i += 1
    return ''.join(result), lb_positions


# ── CBETAClient ──────────────────────────────────────────────────
class CBETAClient:
    def __init__(self, base_url=BASE_URL, rate_limit_sec=0.6, timeout=30, max_retries=3):
        self.base_url    = base_url.rstrip('/')
        self.rate_limit  = rate_limit_sec
        self.timeout     = timeout
        self.max_retries = max_retries
        self._last_call  = 0.0
        self.session     = requests.Session()
        self.session.headers.update({
            'Referer':    REFERER,
            'User-Agent': 'Mozilla/5.0',
            'Accept':     'application/json',
        })

    def _get(self, endpoint: str, params: dict = None) -> dict:
        elapsed = time.time() - self._last_call
        if elapsed < self.rate_limit:
            time.sleep(self.rate_limit - elapsed)
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        for attempt in range(self.max_retries):
            try:
                r = self.session.get(url, params=params, timeout=self.timeout)
                r.raise_for_status()
                self._last_call = time.time()
                return r.json()
            except Exception as e:
                wait = 2 ** attempt
                logger.warning(f"API 失敗 (#{attempt+1}): {e}，等待 {wait}s")
                time.sleep(wait)
        raise RuntimeError(f"API 連線失敗 {self.max_retries} 次: {url}")

    # ── 目次 ──────────────────────────────────────────────────────
    def get_toc(self, work: str) -> dict:
        """回傳 {"mulu": [...], "juan": [...]}"""
        w = normalize_work(work)
        data = self._get('works/toc', {'work': w})
        results = data.get('results', [{}])
        return results[0] if results else {}

    def get_toc_chapters(self, work: str) -> list:
        return self.get_toc(work).get('mulu', [])

    # ── 卷次 ──────────────────────────────────────────────────────
    def get_juan_html_raw(self, work: str, juan: int) -> str:
        """
        相容兩種 results 格式:
          - dict 格式（T0676 等）: results[0] = {"html": "<html>..."}
          - str  格式（T1579 等）: results[0] = "<html>..."
        """
        w = normalize_work(work)
        data = self._get('juans', {'work': w, 'juan': juan})
        results = data.get('results', [])
        if not results:
            return ''
        first = results[0]
        if isinstance(first, str):
            return first
        return first.get('html', '')

    def get_juan_text(self, work: str, juan: int) -> str:
        return _strip_html(self.get_juan_html_raw(work, juan))

    def get_juan_text_with_lb(self, work: str, juan: int) -> tuple:
        return _html_with_lb(self.get_juan_html_raw(work, juan))

    # ── 行範圍 ────────────────────────────────────────────────────
    def get_lines_text(self, linehead_start: str, linehead_end: str) -> str:
        data = self._get('lines', {
            'linehead_start': linehead_start,
            'linehead_end':   linehead_end,
        })
        parts = []
        for r in data.get('results', []):
            if isinstance(r, str):
                parts.append(_strip_html(r))
            else:
                parts.append(_strip_html(r.get('html', '')))
        return ''.join(parts)

    # ── 搜尋 ──────────────────────────────────────────────────────
    def search(self, q: str, work: str = None, rows: int = 100, start: int = 0) -> dict:
        params = {'q': q, 'rows': rows, 'start': start}
        if work:
            params['work'] = normalize_work(work)
        return self._get('search', params)

    # ── KWIC ──────────────────────────────────────────────────────
    def search_kwic(self, q: str, work: str, juan: int, mark: int = 0) -> list:
        data = self._get('search/kwic', {
            'work': normalize_work(work),
            'juan': juan,
            'q':    q,
            'mark': mark,
        })
        return data.get('results', [])

    def search_kwic_all(self, q: str, work: str, juan_count: int) -> list:
        results = []
        for j in range(1, juan_count + 1):
            for r in self.search_kwic(q, work=work, juan=j):
                r['juan'] = j
                results.append(r)
        return results

    # ── 全文擷取（支援起始卷）─────────────────────────────────────
    def fetch_fulltext(self, work: str, juan_end: int, juan_start: int = 1) -> dict:
        """
        回傳 {juan_start: "卷文字", ..., juan_end: "..."}
        v3.3: 新增 juan_start 參數，支援分段擷取
        """
        w = normalize_work(work)
        total_juans = juan_end - juan_start + 1
        print(f"  ▶ 開始擷取 {w}（卷{juan_start}～卷{juan_end}，共 {total_juans} 卷）")
        result = {}
        for j in range(juan_start, juan_end + 1):
            print(f"    卷{j:>3}...", end=" ", flush=True)
            try:
                text = self.get_juan_text(work, j)
                result[j] = text
                print(f"OK {len(text):,} 字")
            except Exception as e:
                print(f"FAIL {e}")
                result[j] = ""
        total = sum(len(v) for v in result.values())
        print(f"\n  ✔ 完成，總字數: {total:,}")
        return result

    @staticmethod
    def _lb_offset(lb_positions: list, target_lb: str) -> Optional[int]:
        for lb, off in lb_positions:
            if lb == target_lb:
                return off
        pre = target_lb[:5]
        for lb, off in lb_positions:
            if lb.startswith(pre):
                return off
        return None


def create_client() -> CBETAClient:
    return CBETAClient(rate_limit_sec=0.6)


# ── CLI ─────────────────────────────────────────────────────────
def print_help():
    print("""
BuddhaNLP CBETA Client v3.3

指令格式:
  toc      <work>                        顯示目次（巢狀）
  juan     <work> <N>                    顯示第 N 卷全文（前500字預覽）
  search   <work> <詞>                   全文搜尋
  kwic     <work> <詞> [卷數]            KWIC 檢索（預設10卷）
  fulltext <work> <end> [--start <N>]    逐卷擷取全文（預設從第1卷開始）
  lines    <lb_start> <lb_end>           行範圍擷取

Work ID 範例:
  T1579   瑜伽師地論（100卷）
  T1585   成唯識論（10卷）
  T1594   攝大乘論本（3卷）
  T0676   解深密經（5卷）

範例:
  python cbeta_client.py toc T1579
  python cbeta_client.py juan T1579 35
  python cbeta_client.py fulltext T1579 10
  python cbeta_client.py fulltext T1579 34 --start 25
  python cbeta_client.py fulltext T1579 50 --start 35
  python cbeta_client.py kwic T1579 阿賴耶識 100
  python cbeta_client.py fulltext T1585 10
  python cbeta_client.py search T1579 種子
  python cbeta_client.py lines T30n1579_p0488b06 T30n1579_p0490a01
""")


if __name__ == '__main__':
    logging.basicConfig(level=logging.WARNING)
    client = create_client()
    args = sys.argv[1:]

    if not args or args[0] in ('help', '--help', '-h'):
        print_help()
        sys.exit(0)

    cmd = args[0].lower()

    # ── toc <work> ─────────────────────────────────────────────
    if cmd == 'toc':
        if len(args) < 2:
            print("用法: toc <work>  例: toc T1579")
            sys.exit(1)
        work = args[1]
        print(f"📋 {work} 目次")
        print(json.dumps(client.get_toc(work), ensure_ascii=False, indent=2))

    # ── juan <work> <N> ────────────────────────────────────────
    elif cmd == 'juan':
        if len(args) < 3:
            print("用法: juan <work> <卷號>  例: juan T1579 35")
            sys.exit(1)
        work = args[1]
        juan = int(args[2])
        print(f"📖 {work} 卷{juan}")
        t = client.get_juan_text(work, juan)
        print(f"字數: {len(t):,}\n── 前 500 字 ──\n{t[:500]}")

    # ── search <work> <詞> ─────────────────────────────────────
    elif cmd == 'search':
        if len(args) < 3:
            print("用法: search <work> <詞>  例: search T1579 阿賴耶識")
            sys.exit(1)
        work = args[1]
        q    = args[2]
        print(f"🔍 [{work}] 搜尋「{q}」")
        d = client.search(q, work=work, rows=20)
        print(f"總筆數: {d.get('num_found', 0)}  詞頻: {d.get('total_term_hits', 0)}\n")
        for r in d.get('results', []):
            print(f"  卷{r.get('juan', '?'):>3}  詞頻 {r.get('term_hits', '?'):>4} 次")

    # ── kwic <work> <詞> [卷數] ────────────────────────────────
    elif cmd == 'kwic':
        if len(args) < 3:
            print("用法: kwic <work> <詞> [卷數]  例: kwic T1579 種子 100")
            sys.exit(1)
        work       = args[1]
        q          = args[2]
        juan_count = int(args[3]) if len(args) > 3 else 10
        print(f"🔍 KWIC [{work}]「{q}」（前 {juan_count} 卷）")
        total = 0
        for j in range(1, juan_count + 1):
            for r in client.search_kwic(q, work=work, juan=j, mark=0):
                lb   = r.get('linehead', r.get('lb', '?'))
                kwic = re.sub(r'<[^>]+>', '', r.get('kwic', ''))
                print(f"  [{lb}] 「{kwic}」")
                total += 1
        print(f"\n共 {total} 筆")

    # ── fulltext <work> <end> [--start N] ─────────────────────
    elif cmd == 'fulltext':
        if len(args) < 3:
            print("用法: fulltext <work> <end> [--start N]  例: fulltext T1579 50 --start 35")
            sys.exit(1)
        work     = args[1]
        juan_end = int(args[2])
        # 解析 --start 參數
        juan_start = 1
        if '--start' in args:
            idx = args.index('--start')
            if idx + 1 < len(args):
                juan_start = int(args[idx + 1])
            else:
                print("錯誤: --start 後需要卷號")
                sys.exit(1)
        if juan_start > juan_end:
            print(f"錯誤: --start {juan_start} 不能大於 end {juan_end}")
            sys.exit(1)
        chapters = client.fetch_fulltext(work, juan_end, juan_start)
        print()
        for j, t in chapters.items():
            print(f"  卷{j:>3}: {len(t):>6,} 字  預覽: 「{t[:40]}」")

    # ── lines <lb_start> <lb_end> ─────────────────────────────
    elif cmd == 'lines':
        if len(args) < 3:
            print("用法: lines <lb_start> <lb_end>")
            print("例:   lines T30n1579_p0488b06 T30n1579_p0490a01")
            sys.exit(1)
        ls = args[1]
        le = args[2]
        print(f"📄 {ls} → {le}")
        t = client.get_lines_text(ls, le)
        print(f"字數: {len(t)}\n{t[:800]}")

    else:
        print(f"未知指令: {cmd}")
        print_help()
        sys.exit(1)
