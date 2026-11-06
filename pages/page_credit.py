from base.page_base import BasePage


class CreditPage(BasePage):
    """额度申请页面"""

    # 类属性：页面元素
    loc1 = "text=借款账户"  # 文本
    loc2 = "text=申请额度"  # 文本
    loc3 = "#amount_account"  # CSS   ID属性值
    loc4 = '[name="remark"]'  # CSS  普通属->name="remark"
    loc5 = '#verifycode'  # CSS   ID属性值
    loc6 = '.btn-submit.btn-md'  # CSS class的属性值
    # 获取成功结果toast提示
    success_result = ".xubox_layer"
    # success_result = "#xubox_layer1"

    # 方法:单步+业务方法
    def click_switch_account(self):
        """点击切换账户"""
        # self.page.locator(self.loc1).click()
        # 等待1秒（登录后的页面跳转）
        self.page.wait_for_timeout(1000)
        self.base_click(self.loc1)

    def click_credit_apply(self):
        """点击额度申请"""
        self.base_click(self.loc2)

    def input_amount(self, amount):
        """输入借款金额"""
        # self.page.locator(self.loc3).fill(amount)
        self.base_input(self.loc3, amount)

    def input_remark(self, remark):
        """输入申请说明"""
        self.base_input(self.loc4, remark)

    def input_verifycode(self, verifycode):
        """输入验证码"""
        self.base_input(self.loc5, verifycode)

    def click_submit(self):
        """点击提交按钮"""
        self.base_click(self.loc6)

    def credit_apply(self, amount, remark, verifycode="8888"):
        """额度申请业务"""
        self.click_switch_account()
        self.click_credit_apply()
        self.input_amount(amount)
        self.input_remark(remark)
        self.input_verifycode(verifycode)
        self.click_submit()

    def get_result(self):
        """获取成功结果"""
        return self.get_text(self.success_result)