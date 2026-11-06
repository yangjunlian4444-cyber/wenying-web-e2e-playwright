import pytest
from pages import log
from pages.page_credit import CreditPage
from utils.tools import read_json


class TestCredit:
    """额度申请测试类"""
    arg_names = "amount,remark,code,expect_result,img"
    arg_values = read_json("credit_data.json")

    @pytest.mark.parametrize(arg_names, arg_values)
    def test_00_credit(self, page, a_login, amount, remark, code, expect_result, img):
        """测试额度申请功能"""
        # 创建页面对象
        credit_page = CreditPage(page)
        # 调用方法
        credit_page.credit_apply(amount, remark, code)
        # 获取结果
        result = credit_page.get_result()
        log.info(f"额度申请结果：{result}")
        # 断言
        assert expect_result in result
        # 截图
        credit_page.get_screen_shot(img)
