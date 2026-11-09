"""借款侧业务链路用例

与旧的 test_credit.py / test_credit_ex.py / test_credit_ex1.py 的区别：

旧用例：断言"toast 上写了申请成功"——文案级，系统就算没落库也能通过；
新用例：走完整业务链路，并断言"这笔申请真的进了申请记录、字段和状态正确"——数据级。
"""
from datetime import datetime

import allure
import pytest

from config import USER_A, PWD_A, CREDIT_VERIFY_CODE, DEFAULT_CREDIT_TYPE
from flows.borrow_flow import BorrowFlow
from pages.page_credit_apply import display_matches


def unique_remark(prefix="正"):
    """生成唯一备注：控制在 8 个字符以内，避免被记录表「详细说明」列截断"""
    return f"{prefix}{datetime.now().strftime('%H%M%S')}"


def parse_amount(text):
    """把页面上的 '1,000.00' 解析成 1000.0"""
    cleaned = text.replace(",", "").replace("元", "").strip()
    return float(cleaned) if cleaned else 0.0


@allure.epic("借款业务")
@allure.feature("额度申请")
class TestBorrowCreditFlow:
    """借款侧核心链路：进入借款账户 → 提交额度申请 → 校验申请记录"""

    @allure.story("提交额度申请后，申请记录正确落库")
    @allure.severity(allure.severity_level.CRITICAL)
    @pytest.mark.smoke
    @pytest.mark.flow
    def test_01_apply_credit_creates_record(self, borrow_page):
        flow = BorrowFlow(borrow_page)

        with allure.step("走真实路径进入额度申请页（个人中心 → 借款账户 → 申请额度）"):
            flow.open_credit_apply_by_menu()
            before = flow.records()
            before_latest = before[0]["申请时间"] if before else "无记录"
            allure.attach(f"提交前最新一条申请时间：{before_latest}", name="提交前快照",
                          attachment_type=allure.attachment_type.TEXT)

        remark = unique_remark("正向")
        with allure.step(f"提交额度申请：{DEFAULT_CREDIT_TYPE} 1000 元，验证码 {CREDIT_VERIFY_CODE}"):
            toast = flow.apply_credit(1000, remark, CREDIT_VERIFY_CODE)
        assert "申请成功" in toast, f"提交未成功，实际提示：{toast}"

        with allure.step("重新加载页面，校验申请记录已落库且字段正确"):
            after = flow.reload_records()
            assert after, "申请记录表为空，未取到任何记录"

            # 按唯一备注定位，而不是断言「首行」：
            # 并行执行时其他进程也在提交申请，而记录表只显示最近 5 条，
            # 首行随时可能被别人挤掉，用位置断言在并发下必然误报。
            record = flow.credit_page.find_record(remark)
            assert record is not None, \
                f"未找到本次提交的记录（「{remark}」），申请未落库或已被挤出最近 5 条"

            assert record["申请时间"] >= before_latest or before_latest == "无记录", \
                "新记录的时间应晚于提交前的最后一条"

            assert record["申请类型"] == DEFAULT_CREDIT_TYPE, \
                f"申请类型应为 {DEFAULT_CREDIT_TYPE}，实际 {record['申请类型']}"
            assert parse_amount(record["申请金额(元)"]) == 1000, \
                f"申请金额应为 1000，实际 {record['申请金额(元)']}"
            assert record["状态"] == "待审核", \
                f"新提交的申请状态应为待审核，实际 {record['状态']}"
            assert record["通过金额(元)"] in ("0.00", "0"), \
                f"待审核状态下通过金额应为 0，实际 {record['通过金额(元)']}"

            allure.attach(str(record), name="本次提交的记录", attachment_type=allure.attachment_type.TEXT)

    @allure.story("验证码错误时，不产生申请记录")
    @allure.severity(allure.severity_level.NORMAL)
    @pytest.mark.smoke
    @pytest.mark.flow
    def test_02_invalid_verifycode_creates_no_record(self, borrow_page):
        flow = BorrowFlow(borrow_page)

        with allure.step("进入额度申请页"):
            flow.open_credit_apply()

        remark = unique_remark("负向")
        with allure.step("故意填写错误验证码 0000 提交"):
            toast = flow.apply_credit(1000, remark, "0000")
        assert "验证码错误" in toast, f"未出现验证码错误提示，实际提示：{toast}"

        with allure.step("校验失败提交没有留下脏数据"):
            after = flow.reload_records()
            # 注意：记录表固定只显示最近 5 条，条数不会变化，
            # 因此只能按唯一备注判断这条脏数据有没有被写进去
            assert flow.find_record(remark) is None, \
                "验证码错误的申请不应写入申请记录表"
            assert not after or not display_matches(after[0]["详细说明"], remark), \
                "验证码错误时最新一条记录不应是本次提交"
