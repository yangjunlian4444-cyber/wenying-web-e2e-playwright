from base.page_base import BasePage


class LoginPage(BasePage):
    # 类属性：页面元素
    phone = "#keywords"
    password = "#password"
    login_btn = "#login-btn"
    # 获取成功结果toast提示
    success_result = ".xubox_layer"
    # success_result = "#xubox_layer1"
    # 获取失败结果页面提示
    fail_result = '[ng-bind="loginErr"]'

    def input_phone(self, phone):
        self.base_input(self.phone, phone)

    def input_password(self, password):
        self.base_input(self.password, password)

    def click_login_btn(self):
        self.base_click(self.login_btn)

    def login(self, phone, password):
        """登录业务"""
        self.input_phone(phone)
        self.input_password(password)
        self.click_login_btn()

    def get_success_result(self):
        """成功提示"""
        return self.get_text(self.success_result)

    def get_fail_result(self):
        """失败提示"""
        return self.get_text(self.fail_result)
