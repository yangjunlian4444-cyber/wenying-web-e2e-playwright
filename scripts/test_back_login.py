"""后台登录用例

对应 Selenium 版的 script/test_05_back_login.py。
后台是独立站点（8082），账号固定为 admin，与前台账号体系完全分开。
"""
import allure
import pytest

from config import ADMIN_USER, ADMIN_PWD, ADMIN_VERIFY_CODE
from flows.review_flow import ReviewFlow


@allure.epic("稳盈理财平台")
@allure.feature("后台登录")
class TestBackLogin:
    """后台登录"""

    @allure.story("管理员登录成功，进入后台首页")
    @allure.severity(allure.severity_level.BLOCKER)
    @pytest.mark.smoke
    def test_01_back_login_success(self, back_page):
        flow = ReviewFlow(back_page)

        with allure.step(f"用管理员账号 {ADMIN_USER} 登录后台"):
            ok = flow.login()

        with allure.step("校验已进入后台首页"):
            assert ok, f"后台登录失败，当前停留在：{back_page.url}"
            assert "/system/index" in back_page.url
            assert ADMIN_USER in back_page.inner_text("body")

    @allure.story("密码错误时登录被拒绝")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.smoke
    def test_02_back_login_wrong_password(self, back_page):
        flow = ReviewFlow(back_page)

        with allure.step("用错误密码登录后台"):
            ok = flow.login(password="wrong_pwd_123")

        with allure.step("校验停留在登录页且给出错误提示"):
            assert not ok, "错误密码竟然登录成功了"
            assert "用户名/密码错误" in back_page.inner_text("body")
