"""开通资金托管用例

对应 Selenium 版的 script/test_03_open_account.py。
Selenium 版断言的是「结果里含 OK」，这里额外补一条业务断言：
开户成功后回到个人中心，「立即开通」入口必须消失——
这才说明托管状态真的变了，而不只是弹了个 OK。
"""
import allure
import pytest

from config import BASE_URL, CENTER_PATH
from flows.account_flow import AccountFlow


@allure.epic("稳盈理财平台")
@allure.feature("开通资金托管")
@pytest.mark.xdist_group("signup")
class TestOpenAccount:
    """开通资金托管"""

    @allure.story("新用户开通资金托管成功，个人中心不再提示开通")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @pytest.mark.flow
    def test_01_open_account_success(self, front_page):
        flow = AccountFlow(front_page)

        with allure.step("先注册一个新账号（开户需要已登录且未实名）"):
            info = flow.register()
            assert info["success"], f"注册失败：{info['result']}"
            allure.attach(info["phone"], name="本次账号", attachment_type=allure.attachment_type.TEXT)

        with allure.step("提交实名信息并跳转第三方托管平台"):
            result = flow.open_account(real_name="张三")
            allure.attach(result, name="第三方返回", attachment_type=allure.attachment_type.TEXT)

        with allure.step("校验第三方开户结果"):
            assert "OK" in result, f"第三方托管未返回成功，实际返回：{result}"

        with allure.step("回到个人中心，校验「立即开通」入口已消失"):
            front_page.goto(BASE_URL + CENTER_PATH)
            front_page.wait_for_timeout(2500)
            body = front_page.inner_text("body")
            assert "立即开通" not in body, "开户成功后个人中心仍提示「立即开通」，托管状态未生效"
