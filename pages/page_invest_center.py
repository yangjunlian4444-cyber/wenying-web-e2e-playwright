"""投资账户下的列表页：我的投资 / 收款计划 / 债权转让 / 交易记录 / 风险测评结果

这几个页面结构一致（Angular 渲染的表格），所以统一用一个解析方法：
先取 thead th 当表头；取不到（交易记录页就是这样）就退化为用 tbody 首行的 td。
空数据时表格里只有一行「-- 暂无记录 --」，要能识别出来。
"""
import re

from base.page_base import BasePage
from config import (BASE_URL, MY_INVEST_PATH, RECOVER_PLAN_PATH,
                    TRANSFER_PATH, ACCOUNT_LOG_PATH, RISK_RESULT_PATH)

EMPTY_HINTS = ("暂无记录", "暂无数据", "没有数据")
# 表头里混有图标字体的私有区字符（如「总收益 \ue640」），比对前要清掉
ICON_CHARS = re.compile(r"[\ue000-\uf8ff]")


def clean_text(text):
    return ICON_CHARS.sub("", text or "").strip()


class InvestCenterPage(BasePage):
    """投资账户各列表页"""

    def __init__(self, page):
        super().__init__(page)

    def _open(self, path, wait=4000):
        self.page.goto(BASE_URL + path, wait_until="domcontentloaded")
        self.page.wait_for_timeout(wait)
        return self

    def open_my_invest(self):
        return self._open(MY_INVEST_PATH)

    def open_recover_plan(self):
        return self._open(RECOVER_PLAN_PATH)

    def open_transfer(self):
        return self._open(TRANSFER_PATH)

    def open_account_log(self):
        return self._open(ACCOUNT_LOG_PATH)

    def open_risk_result(self):
        return self._open(RISK_RESULT_PATH)

    # ---------- 表格解析 ----------
    def headers(self):
        """表头

        这套系统的表头不规整：
        - 「我的投资」用 thead th，但文案里混了图标字体私有区字符；
        - 「交易记录」的 thead 里除了一列，其余都是 <td> 而不是 <th>，
          所以只取 thead th 会漏掉大部分列。
        因此统一取 thead 第一行里的 th+td；取不到再退化为 tbody 首行。
        """
        head_row = self.page.locator("table thead tr").first
        if head_row.count():
            cells = head_row.locator("th,td").evaluate_all(
                "els => els.map(e => e.innerText)")
            cleaned = [clean_text(c) for c in cells if clean_text(c)]
            if cleaned:
                return cleaned

        first = self.page.locator("table tbody tr").first
        if first.count() == 0:
            return []
        return [clean_text(t) for t in
                first.locator("td").evaluate_all("els => els.map(e => e.innerText)")]

    def rows(self):
        """数据行；空数据页会返回 []（识别「暂无记录」占位行）"""
        trs = self.page.locator("table tbody tr")
        out = []
        for i in range(trs.count()):
            text = trs.nth(i).inner_text().strip()
            if not text:
                continue
            if any(hint in text for hint in EMPTY_HINTS):
                return []
            cells = [clean_text(c) for c in
                     trs.nth(i).locator("td").evaluate_all("els => els.map(e => e.innerText)")]
            if cells and any(cells):
                out.append(cells)
        return out

    def is_empty(self):
        return len(self.rows()) == 0

    # ---------- 风险测评 ----------
    def risk_level(self):
        """风险测评结果页上的等级文本（未测评时为空）"""
        return self.page.evaluate(
            """() => {
                const body = document.body.innerText;
                const m = body.match(/客户风险测评等级\\s*[:：]\\s*([^\\n\\r]*)/);
                return m ? m[1].trim() : '';
            }"""
        )

    def has_quiz_link(self):
        """结果页是否提供进入问卷的入口（未测评时点「确定」会进问卷）"""
        return self.page.locator("text=确定").count() > 0
