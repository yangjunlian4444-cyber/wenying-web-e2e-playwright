"""用户注册用例

对应 Selenium 版的 script/test_02_register.py，覆盖：
- 新手机号注册成功
- 已注册手机号不能重复注册
"""
import allure
import pytest

from config import USER_A
from flows.account_flow import AccountFlow


@allure.epic("稳盈理财平台")
@allure.feature("用户注册")
@pytest.mark.xdist_group("signup")
class TestRegister:
    """前台注册"""

    @allure.story("新手机号注册成功，进入开通托管引导页")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    def test_01_register_success(self, front_page):
        flow = AccountFlow(front_page)

        with allure.step("用随机生成的手机号完成注册"):
            info = flow.register()
            allure.attach(str(info), name="注册账号", attachment_type=allure.attachment_type.TEXT)

        with allure.step("校验注册结果"):
            assert info["success"], f"注册未成功，页面提示：{info['result']}"
            assert info["result"] == "注册成功"

    @allure.story("已注册的手机号不能重复注册")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.smoke
    def test_02_register_duplicated_phone(self, front_page):
        flow = AccountFlow(front_page)

        with allure.step(f"用已存在的账号 {USER_A} 再次注册"):
            info = flow.register(phone=USER_A)

        with allure.step("校验被拦截，且没有进入注册成功页"):
            assert not info["success"], "已注册手机号竟然注册成功了"
            assert "已存在" in info["result"], \
                f"未出现手机号已存在的提示，实际提示：{info['result']}"
