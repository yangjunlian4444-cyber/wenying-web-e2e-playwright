"""端到端业务闭环：注册 → 开通托管 → 申请额度 → 后台审核 → 前台看到结果

这是 Selenium 版没有覆盖的部分：它把「前台申请」和「后台审核」拆成两条独立用例，
数据靠人工准备，前后台结果对不对得上没人验。
这条用例跨两个站点（8081 前台 + 8082 后台），
最后回到**前台**核对记录状态，验证的是「跨端数据一致」。
"""
from datetime import datetime

import allure
import pytest

from config import BASE_URL, CREDIT_VERIFY_CODE
from flows.account_flow import AccountFlow
from flows.review_flow import ReviewFlow
from pages.page_credit_apply import CreditApplyPage


def unique_remark():
    return f"闭环{datetime.now().strftime('%H%M%S')}"


def parse_amount(text):
    return float((text or "0").replace(",", "").strip() or 0)


@allure.epic("稳盈理财平台")
@allure.feature("业务闭环")
@pytest.mark.xdist_group("signup")
class TestLoanCreditE2E:
    """借款额度全链路"""

    @allure.story("新用户从注册到额度审核通过，前台可查到「通过」状态")
    @allure.severity(allure.severity_level.BLOCKER)
    @pytest.mark.smoke
    @pytest.mark.flow
    def test_01_full_chain_register_to_approved(self, front_page, back_page):
        account = AccountFlow(front_page)
        amount = 2000
        remark = unique_remark()

        with allure.step("第 1 步：前台注册新账号"):
            info = account.register()
            assert info["success"], f"注册失败：{info['result']}"
            phone = info["phone"]
            allure.attach(phone, name="本次账号", attachment_type=allure.attachment_type.TEXT)

        with allure.step("第 2 步：开通资金托管（跳第三方托管平台）"):
            open_result = account.open_account(real_name="张三")
            assert "OK" in open_result, f"开户失败：{open_result}"

        with allure.step(f"第 3 步：前台申请额度 {amount} 元"):
            credit = CreditApplyPage(front_page).open(BASE_URL)
            credit.apply_credit(amount, remark, CREDIT_VERIFY_CODE)
            assert "成功" in credit.get_toast(), "额度申请未成功"

            # 申请后前台应处于待审核
            credit.reload(BASE_URL)
            before = credit.find_record(remark)
            assert before is not None, "前台记录表里找不到刚提交的申请"
            assert before["状态"] == "待审核", f"提交后状态应为待审核，实际 {before['状态']}"

        with allure.step("第 4 步：管理员在后台审核通过"):
            review = ReviewFlow(back_page)
            assert review.login(), "后台登录失败"
            reviewed = review.approve(phone, note="闭环审核通过")
            assert reviewed["用户名"] == phone

        with allure.step("第 5 步：回到前台，校验这条申请已变为「通过」且金额一致"):
            credit.reload(BASE_URL)
            after = credit.find_record(remark)
            assert after is not None, f"审核后前台查不到说明为「{remark}」的记录"
            allure.attach(str(after), name="审核后的前台记录",
                          attachment_type=allure.attachment_type.TEXT)

            # 注意：后台列表显示「通过」，前台记录表显示「审核通过」——同一状态两边文案不同
            assert after["状态"] == "审核通过", f"前台状态应为审核通过，实际 {after['状态']}"
            assert parse_amount(after["通过金额(元)"]) == amount, \
                f"前台通过金额应为 {amount}，实际 {after['通过金额(元)']}"
            assert after["审核备注"], "审核备注为空，审核结果没有同步到前台"
