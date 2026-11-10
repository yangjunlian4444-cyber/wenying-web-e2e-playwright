"""后台借款审核页面对象：初审（初审标）+ 满标审核（满标待审）+ 投资信息

三个列表同一套骨架（工具栏 + Angular 表格 + xubox 弹窗 iframe），
差异只在弹窗字段和提交接口，所以合成一个页面对象：

| 环节 | 列表 iframe | 弹窗 iframe | 提交接口 |
|---|---|---|---|
| 初审 | /loan/verify/list | /loan/loan/verify&editid=xx | /loan/loan/verifySubmit |
| 满标审核 | /loan/full/list | /loan/loan/verifyfields&editid=xx | /loan/loan/reVerifySubmit |
| 投资信息 | /loan/tender/list | —（只读列表） | — |

实测坑位：

1. 弹窗 iframe 名字会递增（xubox_iframe1/2…），只能按 URL 认，不能按名字找；
2. 初审弹窗的「标签」是**必填**，但界面上没有红星：不填点保存，
   页面只在字段下方冒一行「此处为必填!」，接口根本不会发出去；
3. 弹窗内的单选同样是 Ace 风格，value 为 3=通过 / -1=不通过 / -10=驳回（初审），
   满标审核则是 1=通过 / -1=不通过，且必须点 label；
4. 满标审核提交在本环境会被第三方托管（汇付）复审拦下，接口返回
   {"status":100,"description":"第三方托管复审失败"} —— 这是环境限制，不是脚本问题。
"""
import re
import time

from base.page_base import BasePage


class BackLoanReviewPage(BasePage):
    """后台借款审核（初审 / 满标 / 投资信息）"""

    frame_box = "#iframe_box"
    # 初审弹窗的三个选项
    FIRST_PASS = "3"
    FIRST_REJECT = "-1"
    FIRST_BACK = "-10"
    # 满标审核只有两个选项
    FULL_PASS = "1"
    FULL_REJECT = "-1"

    def __init__(self, page):
        super().__init__(page)

    @property
    def box(self):
        return self.page.frame_locator(self.frame_box)

    # ---------- 菜单 ----------
    def _open_submenu(self, parent, child, wait=1500):
        target = self.page.locator("#sidebar a", has_text=child).first
        for _ in range(3):
            if target.is_visible():
                break
            self.page.locator("#sidebar a", has_text=parent).first.click()
            self.page.wait_for_timeout(600)
        target.click()
        self.page.wait_for_timeout(wait)

    def open_first_review_list(self):
        self._open_submenu("初审管理", "初审标", wait=2500)
        self.box.locator("table tbody tr").first.wait_for(timeout=25000)
        self.page.wait_for_timeout(1200)
        return self

    def open_full_review_list(self):
        self._open_submenu("满标管理", "满标待审", wait=2500)
        self.box.locator("table tbody tr").first.wait_for(timeout=25000)
        self.page.wait_for_timeout(1200)
        return self

    def open_tender_list(self):
        self._open_submenu("借贷记录", "投资信息", wait=2500)
        self.box.locator("table tbody tr").first.wait_for(timeout=25000)
        self.page.wait_for_timeout(1200)
        return self

    # ---------- 列表 ----------
    def rows(self):
        """当前列表所有行文本（一行一条，制表符分隔的原始文本）"""
        return self.box.locator("table tbody tr").evaluate_all(
            "els => els.map(e => e.innerText.replace(/\\s+/g, ' ').trim())")

    def find_row(self, keyword, timeout=30):
        """按关键字（贷款号或标题）找行号，找不到返回 -1

        列表是异步渲染的，刚进页面时可能只有上一页的缓存数据，
        所以轮询到出现为止，不能只看一次。
        """
        end = time.time() + timeout
        while time.time() < end:
            for idx, text in enumerate(self.rows()):
                if keyword and keyword in text:
                    return idx
            self.page.wait_for_timeout(800)
        return -1

    def row_text(self, idx):
        return self.rows()[idx]

    def loan_no_of(self, keyword, timeout=30):
        """取该行的贷款号（第一列，形如 202611100003）"""
        idx = self.find_row(keyword, timeout=timeout)
        if idx < 0:
            return None
        m = re.search(r"\b(\d{12})\b", self.row_text(idx))
        return m.group(1) if m else None

    def select_row(self, idx):
        """勾选一行：单选框是隐藏的，只能点第二个单元格"""
        self.box.locator("table tbody tr").nth(idx).locator("td").nth(1).click()
        self.page.wait_for_timeout(600)

    def click_toolbar(self, text="审核"):
        self.box.locator("a", has_text=text).first.click()
        self.page.wait_for_timeout(1500)

    # ---------- 弹窗 ----------
    def wait_dialog(self, url_keyword, timeout=15):
        """按 URL 特征等弹窗 iframe，返回 (frame, editid)"""
        end = time.time() + timeout
        while time.time() < end:
            for frame in self.page.frames:
                if url_keyword in frame.url:
                    m = re.search(r"editid=(\d+)", frame.url)
                    return frame, (m.group(1) if m else None)
            time.sleep(0.3)
        return None, None

    def _choose(self, frame, status_value):
        frame.locator(
            f"label:has(input[name=status][value='{status_value}'])").first.click()
        self.page.wait_for_timeout(300)

    def _submit(self, frame, api_keyword, timeout=25000):
        with self.page.expect_response(
                lambda r: api_keyword in r.url, timeout=timeout) as info:
            frame.locator("input[type=submit]").first.click()
        resp = info.value
        try:
            return resp.json()
        except Exception:
            return {"status": None, "description": (resp.text() or "")[:200]}

    # ---------- 初审 ----------
    def open_first_dialog(self, idx):
        self.select_row(idx)
        self.click_toolbar("审核")
        return self.wait_dialog("/loan/loan/verify&")

    def approve_first(self, frame, comment, tag, verifycode,
                      status=None):
        """初审通过/不通过/驳回，返回接口响应"""
        self._choose(frame, status or self.FIRST_PASS)
        if tag is not None:
            # 「标签」必填但无红星提示，不填会静默卡住
            frame.locator("input[name=marker_type]").fill(tag)
        frame.locator("textarea").fill(comment)
        frame.locator("input[name=valicode]").fill(verifycode)
        return self._submit(frame, "verifySubmit")

    # ---------- 满标审核 ----------
    def open_full_dialog(self, idx):
        self.select_row(idx)
        self.click_toolbar("审核")
        return self.wait_dialog("/loan/loan/verifyfields")

    def approve_full(self, frame, comment, verifycode, status=None):
        self._choose(frame, status or self.FULL_PASS)
        frame.locator("textarea").fill(comment)
        frame.locator("input[name=valicode]").fill(verifycode)
        return self._submit(frame, "reVerifySubmit")

    # ---------- 投资信息（借贷记录） ----------
    def tender_rows(self, keyword):
        """投资信息里属于某个标的的投标记录"""
        return [r for r in self.rows() if keyword and keyword in r]
