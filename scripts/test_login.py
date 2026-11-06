from config import BASE_URL
from pages import log
from pages.page_login import LoginPage


class TestLogin:

    def test_01_login_success(self, page):
        """
        测试登录功能
        :param page: 标签页面对象
        :return: 无
        """
        # 创建页面对象
        login_page = LoginPage(page)
        # 输入网址
        login_page.open_url(BASE_URL + "/common/member/login")
        # 调用登录
        login_page.login("13800002011", "Aa123456")
        # 打印结果
        result = login_page.get_success_result()
        log.info(f"登录结果：{result}")
        # 断言
        assert "登录成功" in result
        # 截图
        login_page.get_screen_shot("login_success")

    def test_02_login_fail_pwd_error(self, page):
        """
        测试登录功能
        :param page: 测试页面对象
        :return: 无
        """
        # 创建页面对象
        login_page = LoginPage(page)
        # 输入网址
        login_page.open_url(BASE_URL + "/common/member/login")
        # 调用登录
        login_page.login("13800002011", "Aa1234567")
        # 获取结果
        result = login_page.get_fail_result()
        log.info(f"登录结果：{result}")
        # 断言
        assert "密码错误" in result
        # 截图
        login_page.get_screen_shot("login_fail")

    def test_03_login_fail_no_register(self, page):
        """
        测试登录功能
        :param page: 测试页面对象
        :return: 无
        """
        # 创建页面对象
        login_page = LoginPage(page)
        login_page.open_url(BASE_URL + "/common/member/login")
        login_page.login("13800003111", "Aa123456")
        result = login_page.get_fail_result()
        log.info(f"登录结果：{result}")
        assert "用户不存在" in result
        login_page.get_screen_shot("login_fail_no_register")
