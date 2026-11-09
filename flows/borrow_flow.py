"""借款侧业务流（Flow 层）

分层位置：
    scripts（用例）  →  flows（业务流）  →  pages（页面）  →  base（操作）

为什么要单独有这一层：
- pages 只知道"页面上有什么可点"，不知道"业务上一步接一步该怎么走"；
- 用例应该只描述"我要验证什么业务结果"，不该关心中间要绕几个页面；
- 业务规则变化时，只改 flow 一处，所有链路用例自动跟上。
"""
from config import (BASE_URL, LOGIN_PATH, CENTER_PATH,
                    CREDIT_VERIFY_CODE, DEFAULT_CREDIT_TYPE, ROLE_BORROW)
from pages import log
from pages.page_credit_apply import CreditApplyPage
from pages.page_login import LoginPage


class BorrowFlow:
    """借款侧链路：登录 → 进入借款账户 → 申请额度 → 校验申请记录"""

    def __init__(self, page):
        self.page = page
        self.login_page = LoginPage(page)
        self.credit_page = CreditApplyPage(page)

    # ---------- 登录 ----------
    def login(self, phone, password):
        """完整登录动作（首次进入或登录态失效时使用）"""
        self.login_page.open_url(BASE_URL + LOGIN_PATH)
        self.login_page.login(phone, password)
        self.page.wait_for_url("**/member/**", timeout=15000)
        log.info(f"登录成功：{phone}")
        return self

    # ---------- 切换角色 ----------
    def switch_to_borrow_account(self):
        """
        个人中心顶部切换为「借款账户」视角。
        未切换时侧边栏是资金/理财管理，切换后才出现「借款管理 → 申请额度」。
        """
        if self.page.locator("text=申请额度").count() > 0:
            log.info("当前已是借款账户视角，无需切换")
            return self

        role_tab = self.page.locator(f"text={ROLE_BORROW}")
        if role_tab.count() == 0:
            raise AssertionError(
                f"未找到「{ROLE_BORROW}」切换入口，页面可能未登录或结构已变更")
        role_tab.first.click()
        self.page.wait_for_selector("text=申请额度", timeout=15000)
        log.info("已切换到借款账户视角")
        return self

    # ---------- 进入额度申请页 ----------
    def open_credit_apply_by_menu(self):
        """走真实用户路径：个人中心 → 借款账户 → 申请额度"""
        self.page.goto(BASE_URL + CENTER_PATH)
        self.page.wait_for_load_state("load")
        self.switch_to_borrow_account()
        self.page.locator("text=申请额度").first.click()
        self.page.wait_for_selector(self.credit_page.amount_input, timeout=15000)
        log.info(f"已进入额度申请页：{self.page.url}")
        return self

    def open_credit_apply(self):
        """直达额度申请页（批量跑数据时用，省去菜单跳转时间）"""
        self.credit_page.open(BASE_URL)
        return self

    # ---------- 申请与校验 ----------
    def apply_credit(self, amount, remark,
                     verifycode=CREDIT_VERIFY_CODE,
                     type_name=DEFAULT_CREDIT_TYPE):
        """提交一笔额度申请，返回提交结果提示"""
        self.credit_page.apply_credit(amount, remark, verifycode, type_name)
        toast = self.credit_page.get_toast()
        log.info(f"提交额度申请 amount={amount} remark={remark} → {toast}")
        return toast

    def records(self):
        """当前申请记录列表"""
        return self.credit_page.get_records()

    def record_count(self):
        return len(self.credit_page.get_records())

    def find_record(self, remark):
        """按说明定位一条记录，没有则返回 None"""
        return self.credit_page.find_record(remark)

    def reload_records(self):
        """重新加载页面后取最新记录"""
        self.credit_page.reload(BASE_URL)
        return self.credit_page.get_records()
