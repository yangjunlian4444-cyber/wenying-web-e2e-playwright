"""投资业务流：打开标的 → 认购弹窗 → 填份数/密码 → 提交 → 判断结果

这个 flow 只做「编排」，不含任何定位细节；定位都在 pages/page_loan_detail.py。
"""
from config import (BASE_URL, TARGET_LOAN_ID, TARGET_APR, TARGET_PERIOD_MONTHS,
                    TARGET_UNIT_PRICE)
from pages.page_loan_detail import LoanDetailPage, parse_amount


class InvestFlow:
    """前台投资（投标）"""

    def __init__(self, page):
        self.page = page
        self.loan = LoanDetailPage(page)

    # ---------- 标的详情 ----------
    def open(self, loan_id=TARGET_LOAN_ID):
        self.loan.open(loan_id)
        return self

    def snapshot(self):
        """抓详情页当前的关键数值"""
        return {
            "balance": self.loan.balance(),
            "available": self.loan.available_shares(),
            "transferred": self.loan.transferred_shares(),
            "min_shares": self.loan.min_shares(),
            "total": self.loan.total_amount(),
            "records": self.loan.invest_record_count(),
        }

    # ---------- 认购 ----------
    def open_dialog(self):
        return self.loan.open_bid_dialog()

    def read_dialog(self, frame):
        """解析认购弹窗上的关键文本"""
        text = frame.locator("body").inner_text()
        return {
            "text": text.replace("\n", " | "),
            "unit_price": self._unit_price(text),
            "available": self._available(text),
            "balance": parse_amount((text.split("账户余额：")[-1].split("\n")[0]
                                     if "账户余额：" in text else "")),
        }

    @staticmethod
    def _unit_price(text):
        import re
        m = re.search(r"\(\s*(\d+)\s*元/份\s*\)", text)
        return int(m.group(1)) if m else None

    @staticmethod
    def _available(text):
        import re
        m = re.search(r"可投份数[：:]\s*(\d+)\s*份", text)
        return int(m.group(1)) if m else None

    def expected_income(self, shares, unit_price=TARGET_UNIT_PRICE,
                        apr=TARGET_APR, months=TARGET_PERIOD_MONTHS):
        """按「份数 × 单价 × 年化 × 月数/12」算预期收益（到分）"""
        return round(shares * unit_price * apr * months / 12, 2)

    def bid(self, shares, password=None, loan_id=TARGET_LOAN_ID, wait=4000):
        """完整投标一次，返回结果字典

        :return: {
            "dialog_opened": 弹窗是否打开成功,
            "shares_input": 输入后输入框里的实际值,
            "dialog_alive": 提交后弹窗是否还在（还在=未成交/未通过校验）,
            "messages": 可见浮层文本,
            "alerts": 原生 alert 文本,
            "balance_before"/"balance_after": 前后余额,
        }
        """
        self.open(loan_id)
        before = self.loan.balance()
        frame = self.loan.open_bid_dialog()
        if frame is None:
            return {"dialog_opened": False, "dialog_alive": None,
                    "messages": [], "alerts": [], "shares_input": None,
                    "balance_before": before, "balance_after": None}

        shares_input = self.loan.fill_shares(frame, shares)
        if password is not None:
            self.loan.fill_password(frame, password)

        alive, messages, alerts = self.loan.submit_bid(frame, wait=wait)
        after = None
        try:
            self.page.reload(wait_until="domcontentloaded")
            self.page.wait_for_timeout(2500)
            after = self.loan.balance()
        except Exception:
            pass

        return {
            "dialog_opened": True,
            "shares_input": shares_input,
            "dialog_alive": alive,
            "messages": messages,
            "alerts": alerts,
            "balance_before": before,
            "balance_after": after,
        }
