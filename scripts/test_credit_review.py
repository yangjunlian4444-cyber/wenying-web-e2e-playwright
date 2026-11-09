"""后台额度审核用例

对应 Selenium 版的 script/test_06_credit_review.py。

差别在于：Selenium 版是「手工先造好一条待审核数据，再跑审核」，
换台机器或数据被审完就跑不动了。这里改成用例自己造数：
注册新账号 → 开通托管 → 申请额度 → 后台审核 → 回记录页核对，
所以无论跑多少次都能复现。
"""
from datetime import datetime

import allure
import pytest

from config import BASE_URL, CREDIT_VERIFY_CODE
from flows.account_flow import AccountFlow
from flows.review_flow import ReviewFlow
from pages.page_credit_apply import CreditApplyPage


def unique_remark(prefix="审核"):
    """唯一备注，用来在记录里认出本次这条"""
    return f"{prefix}{datetime.now().strftime('%m%d%H%M%S')}"


def parse_amount(text):
    """'1,000.00' → 1000.0"""
    return float((text or "0").replace(",", "").strip() or 0)


@allure.epic("稳盈理财平台")
@allure.feature("后台额度审核")
class TestCreditReview:
    """后台审核额度申请"""

    @allure.story("审核通过后，额度申请记录状态变为「通过」且通过金额正确")
    @allure.severity(allure.severity_level.BLOCKER)
    @pytest.mark.smoke
    @pytest.mark.flow
    def test_01_approve_credit_application(self, front_page, back_page):
        account = AccountFlow(front_page)
        amount = 1000
        remark = unique_remark()

        with allure.step("造数①：注册新账号并开通资金托管"):
            info = account.register()
            assert info["success"], f"注册失败：{info['result']}"
            open_result = account.open_account()
            assert "OK" in open_result, f"开户失败：{open_result}"
            allure.attach(info["phone"], name="本次账号", attachment_type=allure.attachment_type.TEXT)

        with allure.step(f"造数②：申请额度 {amount} 元，说明为「{remark}」"):
            credit = CreditApplyPage(front_page).open(BASE_URL)
            credit.apply_credit(amount, remark, CREDIT_VERIFY_CODE)
            toast = credit.get_toast()
            assert "成功" in toast, f"额度申请未成功，提示：{toast}"

        with allure.step("后台登录并审核通过这条申请"):
            review = ReviewFlow(back_page)
            assert review.login(), "后台登录失败"
            record = review.approve(info["phone"], note="自动化审核通过")
            allure.attach(str(record), name="审核前的申请记录",
                          attachment_type=allure.attachment_type.TEXT)

        with allure.step("校验后台列表里这条申请确实被搜到且金额一致"):
            assert record["用户名"] == info["phone"]
            assert parse_amount(record["申请额度"]) == amount, \
                f"申请额度应为 {amount}，实际 {record['申请额度']}"
            assert record["状态"] == "待审核", \
                f"审核前状态应为待审核，实际 {record['状态']}"

        with allure.step("进入「额度申请记录」，校验审核结果已落库"):
            result = review.get_record(info["phone"])
            assert result is not None, f"记录页查不到 {info['phone']} 的申请记录"
            allure.attach(str(result), name="审核后的申请记录",
                          attachment_type=allure.attachment_type.TEXT)

            assert result["状态"] == "通过", f"审核后状态应为通过，实际 {result['状态']}"
            assert parse_amount(result["通过额度"]) == amount, \
                f"通过额度应为 {amount}，实际 {result['通过额度']}"
            assert result["审核时间"], "审核时间为空，审核结果没有真正落库"
