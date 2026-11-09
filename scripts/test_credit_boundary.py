"""额度申请金额校验 —— 边界值与异常输入用例

用例设计方法：等价类划分 + 边界值分析

| 等价类             | 代表值      | 期望行为                     |
|--------------------|-------------|------------------------------|
| 有效：最小正整数   | 1           | 提交成功并落库               |
| 无效：空           | ""          | 拦截，不落库                 |
| 无效：非数字       | abc         | 拦截，不落库                 |
| 边界：0            | 0           | 拦截（金额必须 > 0）         |
| 无效：负数         | -1000       | 拦截，不得静默改成正数        |
| 无效：小数         | 1000.5      | 明确提示不支持，不得静默失败   |

标记说明：
- 标 `xfail(strict=True)` 的三条是**已确认的线上缺陷**，断言写的是"期望行为"。
  缺陷修复后这些用例会变成 XPASS，strict 模式会直接报红，提醒把标记摘掉——
  这样缺陷回归不会因为"断言了错误行为"而假装通过。
- 同时标 `defect`，流水线可用 `-m "not defect"` 排除，避免已知缺陷卡住构建。

实测依据（2026-11-10，环境 121.43.169.97:8081）：
- 输入框 `#amount_account` 的 type=text，没有 min/max/step/maxlength 约束；
- 0 能提交成功并落库，记录显示金额 0.00、状态待审核；
- 输入 -1000 后框内值变成 1000（负号被静默丢弃），并落库 1000.00；
- 输入 1000.5 提交后无任何提示，也不落库（静默失败）；
- 上述异常输入全过程**没有任何浮层提示**。
"""
from datetime import datetime

import allure
import pytest

from config import CREDIT_VERIFY_CODE, DEFAULT_CREDIT_TYPE
from flows.borrow_flow import BorrowFlow
from pages.page_credit_apply import display_matches


def unique_remark(prefix):
    """唯一备注，长度控制在 8 字符内，避免被记录表「详细说明」列截断"""
    return f"{prefix}{datetime.now().strftime('%H%M%S')}"


def fill_amount(page, amount):
    """填写金额并返回输入框里的实际值（用于发现"静默改值"）"""
    page.locator("#amount_account").fill("")
    if amount:
        page.locator("#amount_account").type(str(amount), delay=30)
    return page.locator("#amount_account").input_value()


@allure.epic("借款业务")
@allure.feature("额度申请-金额校验")
class TestCreditAmountBoundary:
    """金额输入边界值：正常值放行、非法值拦截、不得静默改值或静默失败"""

    @allure.story("边界值：1 元（最小正整数）可正常提交")
    @allure.severity(allure.severity_level.NORMAL)
    def test_01_min_amount_accepted(self, borrow_page):
        flow = BorrowFlow(borrow_page)
        flow.open_credit_apply()

        remark = unique_remark("最小")
        with allure.step("提交 1 元额度申请"):
            toast = flow.apply_credit(1, remark, CREDIT_VERIFY_CODE)
        assert "申请成功" in toast, f"1 元申请未成功，实际提示：{toast}"

        with allure.step("校验记录落库且金额为 1"):
            flow.reload_records()
            record = flow.credit_page.find_record(remark)
            assert record is not None, "1 元申请未写入申请记录表"
            assert float(record["申请金额(元)"].replace(",", "")) == 1, \
                f"申请金额应为 1，实际 {record['申请金额(元)']}"

    @allure.story("异常输入：金额为空时不产生申请记录")
    @allure.severity(allure.severity_level.NORMAL)
    def test_02_empty_amount_creates_no_record(self, borrow_page):
        flow = BorrowFlow(borrow_page)
        flow.open_credit_apply()

        remark = unique_remark("空值")
        page = borrow_page
        with allure.step("金额留空，只填备注和验证码后提交"):
            cp = flow.credit_page
            cp.select_type(DEFAULT_CREDIT_TYPE)
            page.locator(cp.remark_input).fill(remark)
            page.locator(cp.verifycode_input).fill(CREDIT_VERIFY_CODE)
            cp.submit()
            page.wait_for_timeout(1500)

        with allure.step("校验没有脏数据落库"):
            flow.reload_records()
            assert flow.find_record(remark) is None, "金额为空时不应产生申请记录"

    @allure.story("异常输入：非数字金额被清空且不产生记录")
    @allure.severity(allure.severity_level.NORMAL)
    def test_03_non_numeric_creates_no_record(self, borrow_page):
        flow = BorrowFlow(borrow_page)
        flow.open_credit_apply()

        remark = unique_remark("非数字")
        with allure.step("金额输入 abc"):
            actual = fill_amount(borrow_page, "abc")
            assert actual == "", f"非数字输入应被清空，实际输入框保留了「{actual}」"

        with allure.step("补齐备注和验证码后提交"):
            cp = flow.credit_page
            cp.select_type(DEFAULT_CREDIT_TYPE)
            borrow_page.locator(cp.remark_input).fill(remark)
            borrow_page.locator(cp.verifycode_input).fill(CREDIT_VERIFY_CODE)
            cp.submit()
            borrow_page.wait_for_timeout(1500)

        with allure.step("校验没有脏数据落库"):
            flow.reload_records()
            assert flow.find_record(remark) is None, "非数字金额不应产生申请记录"

    @allure.story("【缺陷】金额 0 应被拦截，实际可提交并落库")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.defect
    @pytest.mark.xfail(strict=True, reason="已确认缺陷：金额 0 可通过校验并生成待审核记录")
    def test_04_zero_amount_should_be_rejected(self, borrow_page):
        flow = BorrowFlow(borrow_page)
        flow.open_credit_apply()

        remark = unique_remark("零元")
        with allure.step("提交金额为 0 的申请"):
            flow.credit_page.select_type(DEFAULT_CREDIT_TYPE)
            fill_amount(borrow_page, "0")
            cp = flow.credit_page
            borrow_page.locator(cp.remark_input).fill(remark)
            borrow_page.locator(cp.verifycode_input).fill(CREDIT_VERIFY_CODE)
            cp.submit()
            borrow_page.wait_for_timeout(1500)

        with allure.step("期望：金额为 0 的申请被拦截，不产生记录"):
            flow.reload_records()
            record = flow.find_record(remark)
            assert record is None, \
                f"金额 0 不应通过校验，实际生成了记录：金额={record['申请金额(元)']} 状态={record['状态']}"

    @allure.story("【缺陷】负数金额被静默转成正数，与实际输入不符")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.defect
    @pytest.mark.xfail(strict=True, reason="已确认缺陷：输入 -1000 被静默改为 1000 并落库")
    def test_05_negative_amount_should_not_be_silently_changed(self, borrow_page):
        flow = BorrowFlow(borrow_page)
        flow.open_credit_apply()

        remark = unique_remark("负数")
        with allure.step("金额输入 -1000，观察输入框实际保留的值"):
            actual = fill_amount(borrow_page, "-1000")
            allure.attach(f"输入 -1000，输入框实际值：{actual!r}", name="输入值对比",
                          attachment_type=allure.attachment_type.TEXT)
            assert "-" in actual, \
                f"负数不应被静默改成正数：输入 -1000，输入框实际显示「{actual}」"

        with allure.step("期望：负数申请被拦截，不产生任何记录"):
            cp = flow.credit_page
            cp.select_type(DEFAULT_CREDIT_TYPE)
            borrow_page.locator(cp.remark_input).fill(remark)
            borrow_page.locator(cp.verifycode_input).fill(CREDIT_VERIFY_CODE)
            cp.submit()
            borrow_page.wait_for_timeout(1500)
            flow.reload_records()
            assert flow.find_record(remark) is None, \
                "负数金额不应产生申请记录（实际已被静默转成正数并落库）"

    @allure.story("【缺陷】小数金额提交后无提示且不落库（静默失败）")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.defect
    @pytest.mark.xfail(strict=True, reason="已确认缺陷：1000.5 提交后无任何提示，也未生成记录")
    def test_06_decimal_amount_should_not_fail_silently(self, borrow_page):
        flow = BorrowFlow(borrow_page)
        flow.open_credit_apply()

        remark = unique_remark("小数")
        with allure.step("提交金额 1000.5 的申请"):
            cp = flow.credit_page
            cp.select_type(DEFAULT_CREDIT_TYPE)
            fill_amount(borrow_page, "1000.5")
            borrow_page.locator(cp.remark_input).fill(remark)
            borrow_page.locator(cp.verifycode_input).fill(CREDIT_VERIFY_CODE)
            cp.submit()
            borrow_page.wait_for_timeout(1500)

        with allure.step("期望：要么明确提示不支持小数，要么按规则落库——不能既无提示又无记录"):
            toast = borrow_page.locator(cp.toast)
            has_toast = toast.count() > 0 and toast.first.is_visible()
            flow.reload_records()
            record = flow.find_record(remark)
            assert has_toast or record is not None, \
                "小数金额提交后既没有提示、也没有生成记录，属于静默失败"
