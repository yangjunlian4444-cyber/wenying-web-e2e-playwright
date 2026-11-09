"""投资业务用例：标的详情数据一致性 / 收益计算 / 投标校验 / 投资账户页面

业务背景：这是 P2P 平台的**投资侧**（原文只有借款侧）——
借款人申请额度 → 后台审核 → 发布标的 → 投资人投标 → 满标后按期还款。
本文件覆盖「投资人看到标的并投标」这一段。

断言原则：能断言业务数据就不看提示文案，比如：
- 详情页的投资总额必须等于「可投份数 × 单价 + 已流转份数 × 单价」；
- 预期收益必须等于按年化利率算出来的值；
- 校验类用例则要求系统**给出明确的拒绝提示**，而不是静默无反应。
"""
import re

import allure
import pytest

from config import (TARGET_LOAN_ID, TARGET_UNIT_PRICE, TARGET_APR,
                    TARGET_PERIOD_MONTHS, LOAN_NO_PWD_ID,
                    LOAN_NO_PWD_UNIT_PRICE, LOAN_NO_PWD_SHARES)
from flows.invest_flow import InvestFlow
from pages.page_invest_center import InvestCenterPage
from pages.page_loan_detail import parse_amount


def income_from_text(text):
    """从弹窗文本里取「预期收益：￥0.50」的数值"""
    m = re.search(r"预期收益[：:]\s*[￥¥]?\s*([\d,]+(?:\.\d+)?)", text)
    return parse_amount(m.group(1)) if m else None


def describe(res):
    """把一次投标的实际反馈汇总成一句话，失败时直接看得到系统到底给了什么"""
    parts = []
    if res.get("messages"):
        parts.append("浮层=" + " / ".join(res["messages"]))
    if res.get("alerts"):
        parts.append("alert=" + " / ".join(res["alerts"]))
    if res.get("shares_input"):
        parts.append(f"份数框实际值={res['shares_input']!r}")
    if res.get("dialog_alive") is not None:
        parts.append(f"提交后弹窗仍存在={res['dialog_alive']}")
    return "; ".join(parts) or "(系统未给出任何提示)"


@allure.epic("稳盈理财平台")
@allure.feature("投资业务")
class TestLoanDetail:
    """标的详情：数据一致性与收益计算"""

    @pytest.mark.smoke
    @allure.story("标的详情数据自洽")
    @allure.title("投资总额 = (可投份数 + 已流转份数) × 单价")
    def test_01_detail_amount_consistent(self, borrow_page):
        flow = InvestFlow(borrow_page).open(TARGET_LOAN_ID)
        snap = flow.snapshot()

        with allure.step("读取标的详情关键数值"):
            allure.attach(str(snap), name="详情页数据",
                          attachment_type=allure.attachment_type.TEXT)
            assert snap["available"] is not None, "未取到可投份数，页面结构可能已变更"
            assert snap["transferred"] is not None, "未取到已流转份数"
            assert snap["total"] is not None, "未取到投资总额"

        with allure.step("校验投资总额与份数、单价自洽"):
            expect = (snap["available"] + snap["transferred"]) * TARGET_UNIT_PRICE
            assert snap["total"] == pytest.approx(expect, abs=0.01), (
                f"投资总额应为 {expect:.2f} 元"
                f"（可投 {snap['available']} 份 + 已流转 {snap['transferred']} 份）"
                f"× {TARGET_UNIT_PRICE} 元/份，实际 {snap['total']:.2f} 元"
            )

        with allure.step("校验最小流转金额与单价一致"):
            assert snap["min_shares"] == TARGET_UNIT_PRICE, (
                f"最小流转金额应为 {TARGET_UNIT_PRICE} 元，实际 {snap['min_shares']} 元"
            )

    @pytest.mark.smoke
    @allure.story("预期收益计算")
    @allure.title("点计算预期收益后，金额等于 份数×单价×年化×期限/12")
    def test_02_income_calculated_by_formula(self, borrow_page):
        flow = InvestFlow(borrow_page).open(TARGET_LOAN_ID)
        frame = flow.open_dialog()
        assert frame is not None, "认购弹窗未打开"

        with allure.step("输入 1 份并点「点此计算预期收益」"):
            flow.loan.fill_shares(frame, 1)
            text = flow.loan.calc_income(frame)
            allure.attach(text, name="弹窗文本", attachment_type=allure.attachment_type.TEXT)

        with allure.step("按公式核算并与页面比对"):
            expect = flow.expected_income(1, TARGET_UNIT_PRICE, TARGET_APR,
                                          TARGET_PERIOD_MONTHS)
            actual = income_from_text(text)
            assert actual is not None, f"弹窗里没取到预期收益，实际文本：{text!r}"
            assert actual == pytest.approx(expect, abs=0.01), (
                f"1 份（{TARGET_UNIT_PRICE} 元）按年化 {TARGET_APR:.0%}、"
                f"{TARGET_PERIOD_MONTHS} 个月计算，预期收益应为 {expect:.2f} 元，"
                f"实际 {actual:.2f} 元"
            )


@allure.epic("稳盈理财平台")
@allure.feature("投资业务")
class TestBidValidation:
    """投标的异常输入：必须被拦住，且必须给出用户看得懂的提示

    这一组是**已知缺陷的回归用例**：断言写的是「期望行为」，当前系统不满足，
    所以统一标 defect + xfail(strict=True)。缺陷修复后会自动变 XPASS 并报红，
    逼着把标记摘掉 —— 避免把错误行为断言成通过、长期伪装成绿灯。
    """

    @pytest.mark.defect
    @pytest.mark.xfail(strict=True,
                       reason="已确认缺陷：投标金额超过账户余额时，点「马上认购」无任何提示")
    @allure.story("投标金额校验")
    @allure.title("投标金额超过账户余额：应提示余额不足（当前静默无反应）")
    def test_03_reject_when_balance_insufficient(self, borrow_page):
        # 用 50000 元/份的标：1 份即超过 1000 元余额，且该标**没有投资密码**，
        # 不会被密码环节挡住，能真正走到金额校验那一步
        flow = InvestFlow(borrow_page).open(LOAN_NO_PWD_ID)
        before = flow.snapshot()["balance"]
        assert before is not None, "未取到账户余额"
        assert before < LOAN_NO_PWD_UNIT_PRICE, (
            f"该用例要求账户余额低于标的单价：余额 {before} 元，"
            f"单价 {LOAN_NO_PWD_UNIT_PRICE} 元，当前不满足"
        )

        with allure.step(f"投 1 份（{LOAN_NO_PWD_UNIT_PRICE} 元），超过余额 {before} 元"):
            res = flow.bid(1, loan_id=LOAN_NO_PWD_ID)
            detail = describe(res)
            allure.attach(detail, name="系统实际反馈",
                          attachment_type=allure.attachment_type.TEXT)

        with allure.step("断言：应提示余额不足，且不产生扣款"):
            assert "不足" in detail, (
                f"投标金额超过账户余额时，应提示「余额不足」，实际：{detail}"
            )
            assert res["balance_after"] == pytest.approx(before, abs=0.01), (
                f"被拦截后余额不应变化：投标前 {before} 元，之后 {res['balance_after']} 元"
            )

    @pytest.mark.defect
    @pytest.mark.xfail(strict=True,
                       reason="已确认缺陷：份数输入 0 或超过可投上限时被静默改写，无任何提示")
    @pytest.mark.parametrize("shares", [0, LOAN_NO_PWD_SHARES + 1],
                             ids=["zero", "exceed_available"])
    @allure.story("投标份数校验")
    @allure.title("份数超出合法范围：应给出提示而不是静默改写")
    def test_04_shares_out_of_range_not_silent(self, borrow_page, shares):
        flow = InvestFlow(borrow_page).open(LOAN_NO_PWD_ID)
        snap = flow.snapshot()
        available = snap["available"]
        assert available == LOAN_NO_PWD_SHARES, (
            f"标的 {LOAN_NO_PWD_ID} 的可投份数已变化（期望 {LOAN_NO_PWD_SHARES}，"
            f"实际 {available}），请检查环境数据"
        )
        before = snap["balance"]

        with allure.step(f"份数输入框填 {shares}（可投上限 {available}）"):
            res = flow.bid(shares, loan_id=LOAN_NO_PWD_ID)
            detail = describe(res)
            # 断言只能看系统自己给出的反馈，不能看 describe() 里我拼的描述，
            # 否则「份数框实际值」这类字样会误命中关键词，把缺陷断言成通过
            sys_feedback = " / ".join(res["messages"] + res["alerts"])
            shown = (res["shares_input"] or "").replace("份", "").strip()
            allure.attach(f"输入 {shares} → 输入框实际显示 {res['shares_input']!r}\n{detail}",
                          name="实际行为", attachment_type=allure.attachment_type.TEXT)

        with allure.step("断言：改写或拦截都必须有提示"):
            if shown != str(shares):
                # 前端把非法值改写成了合法值（实测 0 和 5 都会被改成 1）
                assert any(k in sys_feedback for k in
                           ("调整", "范围", "最多", "最少", "份数", "请输入")), (
                    f"份数输入 {shares} 被静默改为 {res['shares_input']!r}，"
                    f"用户完全不知道数值被改动过，可能投出非预期的金额。实际：{detail}"
                )
            else:
                assert any(k in sys_feedback for k in
                           ("超出", "超过", "份数", "范围", "最多")), (
                    f"份数 {shares} 超出合法范围时应被拦截并提示，实际：{detail}"
                )
            assert res["balance_after"] == pytest.approx(before, abs=0.01), (
                f"非法份数不应产生扣款：投标前 {before} 元，之后 {res['balance_after']} 元"
            )

    @pytest.mark.defect
    @pytest.mark.xfail(strict=True,
                       reason="已确认缺陷：未填写投资密码提交时，无任何提示且弹窗不关闭")
    @allure.story("投资密码校验")
    @allure.title("有投资密码的标不输密码：应提示请输入密码（当前静默）")
    def test_05_reject_when_password_missing(self, borrow_page):
        flow = InvestFlow(borrow_page).open(TARGET_LOAN_ID)
        frame = flow.open_dialog()
        assert frame is not None, "认购弹窗未打开"

        with allure.step("确认该标确实要求投资密码"):
            has_pwd_field = frame.locator("input[name=password]").count() > 0
            allure.attach(f"弹窗内存在投资密码输入框：{has_pwd_field}",
                          name="前置检查", attachment_type=allure.attachment_type.TEXT)
            assert has_pwd_field, f"标的 {TARGET_LOAN_ID} 没有密码输入框，用例前提不成立"

        with allure.step("不填密码直接提交 1 份"):
            flow.loan.fill_shares(frame, 1)
            alive, messages, alerts = flow.loan.submit_bid(frame)
            detail = " / ".join(messages + alerts)
            allure.attach(f"弹窗仍存在={alive}\n提示={detail}",
                          name="提交结果", attachment_type=allure.attachment_type.TEXT)

        with allure.step("断言：应提示需要投资密码"):
            assert "密码" in detail and len(detail) > len("投资"), (
                f"标的设置了投资密码，未填写就提交时应提示需要密码，实际："
                f"{detail!r}（弹窗仍存在={alive}，即既没成交也没给任何反馈）"
            )

    @pytest.mark.defect
    @pytest.mark.xfail(strict=True,
                       reason="已确认缺陷：投资密码错误时无任何提示")
    @allure.story("投资密码校验")
    @allure.title("投资密码错误：应提示密码错误（当前静默）")
    def test_06_reject_when_password_wrong(self, borrow_page):
        flow = InvestFlow(borrow_page).open(TARGET_LOAN_ID)

        with allure.step("填一个错误的投资密码并提交"):
            res = flow.bid(1, password="111111")
            detail = describe(res)
            allure.attach(detail, name="系统实际反馈",
                          attachment_type=allure.attachment_type.TEXT)

        with allure.step("断言：应提示密码错误"):
            assert "密码" in detail, (
                f"投资密码错误时应提示「投资密码错误」，实际：{detail}"
            )


@allure.epic("稳盈理财平台")
@allure.feature("投资账户")
class TestInvestCenter:
    """投资账户下的列表页"""

    @pytest.mark.smoke
    @allure.story("我的投资")
    @allure.title("我的投资列表结构正确（8 列）")
    def test_07_my_invest_columns(self, borrow_page):
        page = InvestCenterPage(borrow_page).open_my_invest()
        headers = page.headers()
        rows = page.rows()
        allure.attach(f"表头：{headers}\n数据行：{len(rows)}", name="列表结构",
                      attachment_type=allure.attachment_type.TEXT)

        expect = ["起息日-到期日", "项目名称", "投资金额", "总收益",
                  "已收利息", "待收本息", "状态", "操作"]
        assert headers == expect, f"我的投资表头应为 {expect}，实际 {headers}"

    @allure.story("我的收款计划")
    @allure.title("收款计划列表可访问且结构正确")
    def test_08_recover_plan_columns(self, borrow_page):
        page = InvestCenterPage(borrow_page).open_recover_plan()
        headers = page.headers()
        rows = page.rows()
        allure.attach(f"表头：{headers}\n数据行：{len(rows)}", name="列表结构",
                      attachment_type=allure.attachment_type.TEXT)
        assert len(headers) >= 4, f"收款计划表头至少 4 列，实际 {headers}"

    @allure.story("交易记录")
    @allure.title("交易记录：表头完整且充值与余额一致")
    def test_09_account_log_consistent(self, borrow_page):
        page = InvestCenterPage(borrow_page).open_account_log()
        headers = page.headers()
        rows = page.rows()
        allure.attach(f"表头：{headers}\n前 3 行：{rows[:3]}", name="交易记录",
                      attachment_type=allure.attachment_type.TEXT)

        expect_columns = ["时间", "类型", "存入", "支出", "余额"]
        missing = [c for c in expect_columns if c not in headers]
        assert not missing, f"交易记录缺少必要列 {missing}，实际表头 {headers}"
        assert rows, "交易记录为空，与账户有充值记录不符"

        with allure.step("最新一条充值记录与账户余额一致"):
            latest = rows[0]
            idx = headers.index("余额")
            log_balance = parse_amount(latest[idx])
            # 交易记录页不显示账户余额，回标的详情页（右侧有「账户余额」）取
            detail_balance = InvestFlow(borrow_page).open(TARGET_LOAN_ID).snapshot()["balance"]
            assert log_balance is not None, f"交易记录里的余额解析失败：{latest[idx]!r}"
            assert log_balance == pytest.approx(detail_balance, abs=0.01), (
                f"交易记录最新余额 {log_balance} 元与账户余额 {detail_balance} 元不一致"
            )


@allure.epic("稳盈理财平台")
@allure.feature("投资业务")
class TestRiskAssess:
    """风险测评：投标的前置条件"""

    @allure.story("风险测评")
    @allure.title("风险测评结果页显示等级（未测评时不能投标）")
    def test_10_risk_result_shows_level(self, borrow_page):
        page = InvestCenterPage(borrow_page).open_risk_result()
        level = page.risk_level()
        allure.attach(f"风险等级：{level!r}", name="测评结果",
                      attachment_type=allure.attachment_type.TEXT)

        assert level, (
            "风险测评结果页未显示等级。该平台的业务规则是：未完成风险测评的账户"
            "点「认购」会提示「请先进行风险评测」，因此已测评账户必须能看到等级"
        )
