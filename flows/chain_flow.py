"""跨端全链路业务流：后台发标 → 后台初审 → 前台投标 → 后台满标待审/投资信息

为什么需要这条链路：
前台现有的存量标的都不满足「用 1000 元余额完成一次正向成交」的条件
（3208/3207 有投资密码、2986 单价 5 万、其余满标），所以正向成交必须自己造标。
自己发标还有个额外好处：借款人和投资人是两个账号，能顺带验证
「不能投自己的标」这类跨账号业务规则。

这条链路横跨两个站点、两个角色：
- 后台 admin（8082）：发标、初审、满标审核
- 前台投资人（8081）：投标

所以 flow 持有两个 page，调用方要保证两个 page 都已登录对应角色。
"""
import time

from config import (ADMIN_PWD, ADMIN_USER, ADMIN_VERIFY_CODE, BACK_URL,
                    CHAIN_APR, CHAIN_BORROW_AMOUNT, CHAIN_BORROWER,
                    CHAIN_PERIOD, CHAIN_REVIEW_TAG, CHAIN_TENDER_AMOUNT,
                    CHAIN_TENDER_UNIT, CHAIN_VALIDATE)
from pages.page_back_loan_publish import BackLoanPublishPage
from pages.page_back_loan_review import BackLoanReviewPage
from pages.page_back_login import BackLoginPage
from pages.page_invest_center import InvestCenterPage
from pages.page_loan_detail import LoanDetailPage


def unique_title(prefix="UI链路标"):
    """每次跑都用一个新标题，方便在后台列表里精确定位这一笔"""
    return f"{prefix}{int(time.time())}"


class InvestChainFlow:
    """后台发标 + 审核 与 前台投标 的编排"""

    def __init__(self, back_page, front_page):
        self.back = back_page
        self.front = front_page
        self.publish_page = BackLoanPublishPage(back_page)
        self.review_page = BackLoanReviewPage(back_page)
        self.loan = LoanDetailPage(front_page)
        self.center = InvestCenterPage(front_page)

    # ================= 登录 =================
    def login_back(self, username=ADMIN_USER, password=ADMIN_PWD,
                   valicode=ADMIN_VERIFY_CODE):
        """后台登录（独立 context，前后台 cookie 不互串）"""
        login = BackLoginPage(self.back).open(BACK_URL)
        login.login(username, password, valicode)
        if not login.wait_result():
            return False
        self.back.wait_for_selector("#sidebar a", state="attached", timeout=20000)
        self.back.wait_for_timeout(1200)
        return True

    # ================= 后台：发标 =================
    def publish(self, title, borrower=CHAIN_BORROWER,
                amount=CHAIN_BORROW_AMOUNT, apr=CHAIN_APR,
                period=CHAIN_PERIOD, validate=CHAIN_VALIDATE,
                min_tender=f"{CHAIN_TENDER_UNIT}元",
                description="全链路自动化测试标：发标-初审-投标-成交。"):
        """发一个 100 元、100 元起投、不设密码的标

        :return: (接口响应 dict, 借款人可用额度)
        """
        page = self.publish_page.open()
        credit = page.fill_member(borrower)
        page.choose_personal()
        page.fill_basic(title, amount, apr, period=period, validate=validate,
                        min_tender=min_tender)
        page.fill_description(description)
        return page.submit(), credit

    # ================= 后台：初审 =================
    def review_first(self, title, comment="全链路：初审通过",
                     tag=CHAIN_REVIEW_TAG, verifycode="8888"):
        """在「初审标」里找到该标并审核通过

        :return: (接口响应 dict, 贷款号, 标的 id, 弹窗 frame)
        """
        page = self.review_page.open_first_review_list()
        idx = page.find_row(title)
        if idx < 0:
            return {"status": None, "description": "初审标列表里找不到该标"}, None, None, None
        loan_no = page.loan_no_of(title)
        frame, loan_id = page.open_first_dialog(idx)
        if frame is None:
            return {"status": None, "description": "初审弹窗没有打开"}, loan_no, None, None
        resp = page.approve_first(frame, comment, tag, verifycode)
        return resp, loan_no, loan_id, frame

    # ================= 后台：满标审核 =================
    def review_full(self, keyword, comment="满标审核通过（自动化）",
                    verifycode="8888"):
        """在「满标待审」里审核该标（本环境会被第三方托管复审拦下）"""
        page = self.review_page.open_full_review_list()
        idx = page.find_row(keyword)
        if idx < 0:
            return {"status": None, "description": "满标待审列表里找不到该标"}
        frame, _ = page.open_full_dialog(idx)
        if frame is None:
            return {"status": None, "description": "满标审核弹窗没有打开"}
        return page.approve_full(frame, comment, verifycode)

    # ================= 前台：投标 =================
    def open_loan(self, loan_id):
        """读标的当前状态（宽松打开：满标后按钮变灰也能读）"""
        self.loan.open_any(loan_id)
        return {
            "balance": self.loan.balance(),
            "wait_amount": self.loan.wait_amount(),
            "total": self.loan.total_amount(),
        }

    def tender(self, loan_id, amount=CHAIN_TENDER_AMOUNT):
        """完整投标一次，返回过程数据

        :return: {
            "amount_input": 金额框实际值,
            "dialog_opened": 弹窗是否打开,
            "balance_before"/"balance_after": 前后余额,
            "wait_before"/"wait_after": 前后待投金额,
        }
        """
        before = self.open_loan(loan_id)
        amount_input = self.loan.fill_amount(amount)
        frame = self.loan.open_bid_dialog()
        dialog_opened = frame is not None
        if dialog_opened:
            self.loan.submit_tender(frame)
        after = self.open_loan(loan_id)
        return {
            "amount_input": amount_input,
            "dialog_opened": dialog_opened,
            "balance_before": before["balance"],
            "balance_after": after["balance"],
            "wait_before": before["wait_amount"],
            "wait_after": after["wait_amount"],
        }

    # ================= 前台：结果核对 =================
    def account_log_rows(self, keyword=None):
        """交易记录（每行拼成一条字符串，方便按关键字过滤）"""
        self.center.open_account_log()
        rows = [" | ".join(cells) for cells in self.center.rows()]
        return [r for r in rows if not keyword or keyword in r]

    def my_invest_rows(self):
        self.center.open_my_invest()
        return [" | ".join(cells) for cells in self.center.rows()]
