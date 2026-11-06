from config import BASE_URL
from pages import log
from pages.page_credit import CreditPage
from pages.page_login import LoginPage


class TestCredit:
    """额度申请测试类"""

    def test_01_credit_success(self, page):
        """测试额度申请功能"""
        # 前置：
        login_page = LoginPage(page)
        # 输入网址
        login_page.open_url(BASE_URL+"/common/member/login")
        # 调用登录方法
        login_page.login("13800002011", "Aa123456")
        # 测试当前：
        # 创建页面对象
        credit_page = CreditPage(page)
        # 调用方法
        credit_page.credit_apply("1000", "测试金额", "8888")
        # 获取结果
        result = credit_page.get_result()
        log.info(f"额度申请结果：{result}")
        # 断言
        assert "申请成功" in result
        # 截图
        credit_page.get_screen_shot("credit_success")

    def test_02_credit_fail_code_error(self, page):
        """测试额度申请功能"""
        # 前置：
        login_page = LoginPage(page)
        # 输入网址
        login_page.open_url(BASE_URL+"/common/member/login")
        # 调用登录方法
        login_page.login("13800002011", "Aa123456")
        # 测试当前：
        # 创建页面对象
        credit_page = CreditPage(page)
        # 调用方法
        credit_page.credit_apply("1000", "测试金额", "1234")
        # 获取结果
        result = credit_page.get_result()
        log.info(f"额度申请结果：{result}")
        # 断言
        assert "验证码错误" in result
        # 截图
        credit_page.get_screen_shot("credit_code_error")