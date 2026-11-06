import pytest

from config import BASE_URL
from pages import log
from pages.page_login import LoginPage
from utils.tools import read_json


class TestLogin:
    arg_names = "phone,password,expect_result,img"
    arg_values = read_json("login_data.json")

    @pytest.mark.parametrize(arg_names, arg_values)
    def test_00_login(self, page, phone, password, expect_result, img):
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
        login_page.login(phone, password)
        # 打印结果
        if expect_result == "登录成功":
            result = login_page.get_success_result()
        else:
            result = login_page.get_fail_result()
        log.info(f"登录结果：{result}")
        # 断言
        assert expect_result in result
        # 截图
        login_page.get_screen_shot(img)
