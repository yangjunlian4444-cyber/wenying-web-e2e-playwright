"""后台登录页（http://...:8082/）的页面对象

对应 Selenium 版的 page_login_back.PageBackLogin。
后台是独立站点（8082），和前台（8081）不共用登录态。
"""
from base.page_base import BasePage
from config import BACK_LOGIN_ERROR_TEXT


class BackLoginPage(BasePage):
    """后台登录"""

    username_input = "#username"
    password_input = "#password"
    valicode_input = "#valicode"
    submit_button = ".login-button"

    # 登录成功：URL 跳到 /system/index/index，页面上出现当前账号名
    success_flag = "/system/index"

    def open(self, back_url):
        self.open_url(back_url)
        self.page.wait_for_selector(self.username_input, timeout=15000)
        return self

    def login(self, username, password, valicode):
        self.base_input(self.username_input, username)
        self.base_input(self.password_input, password)
        self.base_input(self.valicode_input, valicode)
        self.base_click(self.submit_button)

    def wait_result(self, timeout=15000):
        """等待登录结束：成功返回 True，失败返回 False"""
        try:
            self.page.wait_for_url(f"**{self.success_flag}**", timeout=timeout)
            return True
        except Exception:
            return False

    def is_success(self):
        return self.success_flag in self.page.url

    def get_error_text(self):
        """登录失败提示（实测为「用户名/密码错误」）"""
        body = self.page.inner_text("body")
        return BACK_LOGIN_ERROR_TEXT if BACK_LOGIN_ERROR_TEXT in body else ""
