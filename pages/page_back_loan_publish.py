"""后台「发布借款」页面对象（所有借款 → 发布借款，/loan/loan/add）

这个页面用来造「可投标的」数据 —— 前台那些存量标的要么满标、要么带投资密码，
没法完成正向成交，所以全链路用例自己发标。

实测四个坑，全部在这里处理：

1. 表单在 iframe#iframe_box 里，页面主体只有菜单；
2. 「借款对象」（个人/企业）是 Ace 风格单选，input 上 value 是 **-1 / 1**
   （不是 0/1），而且 input 本身透明，只能点外层 label；
3. 漏填必填项时**页面一声不响**：点「保存」不会报错，只有抓
   POST /loan/loan/addSubmit 的响应体才看得到
   {"status":100,"description":"借款对象不能为空"} —— 所以提交必须等响应；
4. 「借款描述」是 UMeditor 的 contenteditable div（id=udeitor），
   直接改 innerHTML 不会同步进 ng-model，必须真的点进去敲字。
"""
import re

from base.page_base import BasePage
from config import BACK_LOAN_PUBLISH_PATH


class BackLoanPublishPage(BasePage):
    """后台发布借款页"""

    frame_box = "#iframe_box"
    member_input = "input[name=member_name]"
    category_select = "select[name=category_id]"
    title_input = "input[name=loan_title]"
    use_select = "select[name=borrow_use]"
    amount_input = "input[name=borrow_amount]"
    apr_input = "input[name=borrow_apr]"
    repay_select = "select[name=repay_type]"
    period_select = "select[name=borrow_period]"
    validate_select = "select[name=borrow_validate]"
    min_tender_select = "select[name=tender_amount_min]"
    max_tender_select = "select[name=tender_amount_max]"
    desc_editor = "#udeitor"
    save_button = "input[type=submit][value=保存]"

    # 借款对象单选的 value（实测）：
    PERSONAL = "-1"
    COMPANY = "1"

    def __init__(self, page):
        super().__init__(page)

    @property
    def box(self):
        return self.page.frame_locator(self.frame_box)

    # ---------- 导航 ----------
    def _open_submenu(self, parent, child, wait=1500):
        """展开父菜单并点中子项（父菜单是点击切换，已展开时要先判断）"""
        target = self.page.locator("#sidebar a", has_text=child).first
        for _ in range(3):
            if target.is_visible():
                break
            self.page.locator("#sidebar a", has_text=parent).first.click()
            self.page.wait_for_timeout(600)
        target.click()
        self.page.wait_for_timeout(wait)

    def open(self):
        """进入「所有借款 → 发布借款」，等表单加载完"""
        self._open_submenu("所有借款", "发布借款", wait=2500)
        self.box.locator(self.member_input).wait_for(state="visible", timeout=25000)
        # UMeditor 初始化比表单慢，等编辑器可编辑再算加载完成
        self.box.locator(self.desc_editor).wait_for(state="attached", timeout=25000)
        self.page.wait_for_timeout(1500)
        return self

    # ---------- 填写 ----------
    def fill_member(self, phone, wait=2500):
        """填借款人手机号

        这个输入框带 ng-change，输入后会异步拉取该用户的可用额度，
        必须等额度出来再往下填，否则表单里额度是空的、提交也会被判无额度。
        """
        self.box.locator(self.member_input).fill(phone)
        self.page.wait_for_timeout(wait)
        text = self.box.locator("body").inner_text()
        m = re.search(r"信用额度[:：]\s*([\d,]+(?:\.\d+)?)\s*元", text)
        return float(m.group(1).replace(",", "")) if m else None

    def choose_personal(self):
        self.box.locator(
            f"label:has(input[name=iscompany][value='{self.PERSONAL}'])"
        ).first.click()
        self.page.wait_for_timeout(300)

    def select_option(self, selector, label):
        self.box.locator(selector).select_option(label=label)

    def fill_basic(self, title, amount, apr, borrow_use="创业",
                   period="1个月", validate="3天",
                   min_tender="100元", max_tender="不限", category="信用标"):
        """一次填完除借款人、描述以外的所有字段"""
        self.select_option(self.category_select, category)
        self.box.locator(self.title_input).fill(title)
        self.select_option(self.use_select, borrow_use)
        self.box.locator(self.amount_input).fill(str(amount))
        self.box.locator(self.apr_input).fill(str(apr))
        self.select_option(self.repay_select, "到期还本还息")
        self.select_option(self.period_select, period)
        self.select_option(self.validate_select, validate)
        self.select_option(self.min_tender_select, min_tender)
        self.select_option(self.max_tender_select, max_tender)
        self.page.wait_for_timeout(400)

    def fill_description(self, text):
        """填借款描述（UMeditor）

        必须聚焦后真实输入：它绑的是 ng-model，只有 input 事件才会同步。
        """
        editor = self.box.locator(self.desc_editor)
        editor.click()
        self.page.keyboard.type(text)
        self.page.wait_for_timeout(500)

    # ---------- 提交 ----------
    def submit(self, timeout=25000):
        """点保存，返回接口响应 {"status":..,"description":..}

        页面不会提示成功/失败，只能以接口响应为准：
        status=200 才是真的建标成功（description 为「申请成功」）。
        """
        with self.page.expect_response(
                lambda r: "addSubmit" in r.url, timeout=timeout) as info:
            self.box.locator(self.save_button).click()
        resp = info.value
        try:
            return resp.json()
        except Exception:
            return {"status": None, "description": (resp.text() or "")[:200]}

    def is_open(self):
        """当前 iframe 是否停在发标页"""
        return BACK_LOAN_PUBLISH_PATH in self.page.frame(
            name="iframe_box").url
