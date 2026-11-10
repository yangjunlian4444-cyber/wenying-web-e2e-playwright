"""跨端全链路用例：后台发标 → 初审 → 前台投标 → 满标待审 → 投资信息

这是整套用例里唯一一条「跨角色、跨站点」的链路：
- 后台 admin（8082）发标、初审、满标审核；
- 前台投资人（8081）投标。

为什么非要做这条链路：
前台存量标的没有一个是「1000 元余额能成交」的（3208/3207 有投资密码、
2986 单价 5 万、其余已满标），正向成交只能自己造标；
而自己发标又顺带验证了「借款人和投资人必须是两个账号」这条业务规则
（同账号投标会被系统拒绝）。

注意：每执行一次会在测试环境里新建一笔 100 元的标（最小金额），
用于演示/回归前请确认环境允许造数。
"""
import allure
import pytest

from config import (CHAIN_BORROW_AMOUNT, CHAIN_TENDER_AMOUNT, USER_A)
from flows.chain_flow import InvestChainFlow, unique_title


def brief(resp):
    """把接口响应压成一行，失败时直接看得到系统到底回了什么"""
    if not isinstance(resp, dict):
        return str(resp)
    return f"status={resp.get('status')}, description={resp.get('description')!r}"


@allure.epic("稳盈理财平台")
@allure.feature("跨端全链路")
class TestInvestChain:
    """后台发标 → 初审 → 前台投标 → 满标待审"""

    @pytest.mark.flow
    @pytest.mark.xdist_group("e2e_chain")
    @allure.story("发标到满标")
    @allure.title("后台发标→初审→前台投标→满标待审，全链路数据一致")
    def test_01_publish_review_tender(self, borrow_page, back_page):
        chain = InvestChainFlow(back_page, borrow_page)

        with allure.step("后台登录（admin）"):
            assert chain.login_back(), "后台登录失败，无法继续发标"

        # ---------- 1. 发标 ----------
        title = unique_title()
        with allure.step(f"后台发布借款：{title}（{CHAIN_BORROW_AMOUNT} 元 / 6% / 1 个月）"):
            resp, credit = chain.publish(title)
            allure.attach(f"{title}\n{brief(resp)}\n借款人可用额度={credit}",
                          name="发标结果", attachment_type=allure.attachment_type.TEXT)
            assert resp.get("status") == 200, f"发标失败：{brief(resp)}"
            assert credit and credit >= CHAIN_BORROW_AMOUNT, \
                f"借款人可用额度不足（{credit}），无法发布 {CHAIN_BORROW_AMOUNT} 元的标"

        # ---------- 2. 初审 ----------
        with allure.step("后台初审通过（初审标 → 审核 → 通过）"):
            resp, loan_no, loan_id, _ = chain.review_first(title)
            allure.attach(f"贷款号={loan_no} 标的id={loan_id}\n{brief(resp)}",
                          name="初审结果", attachment_type=allure.attachment_type.TEXT)
            assert resp.get("status") == 200, f"初审失败：{brief(resp)}"
            assert "成功" in (resp.get("description") or ""), \
                f"初审接口返回非成功：{brief(resp)}"
            assert loan_no and loan_id, "初审后未取到贷款号/标的 id，后续无法定位该标"

        # ---------- 3. 前台能查到，且待投金额正确 ----------
        with allure.step("前台打开该标的，核对借款总额与待投金额"):
            snap = chain.open_loan(loan_id)
            allure.attach(str(snap), name="投标前标的快照",
                          attachment_type=allure.attachment_type.TEXT)
            assert snap["total"] == CHAIN_BORROW_AMOUNT, \
                f"借款总额应为 {CHAIN_BORROW_AMOUNT}，实际 {snap['total']}"
            assert snap["wait_amount"] == CHAIN_BORROW_AMOUNT, \
                f"待投金额应为 {CHAIN_BORROW_AMOUNT}，实际 {snap['wait_amount']}"

        # ---------- 4. 投标 ----------
        with allure.step(f"前台投标 {CHAIN_TENDER_AMOUNT} 元（弹窗内点「马上投标」）"):
            res = chain.tender(loan_id)
            allure.attach(str(res), name="投标过程数据",
                          attachment_type=allure.attachment_type.TEXT)
            assert res["dialog_opened"], "点「确认投标」后投资弹窗没有打开"
            assert res["amount_input"] == str(CHAIN_TENDER_AMOUNT), \
                f"金额框实际值为 {res['amount_input']!r}，输入被改写"
            assert res["balance_before"] - res["balance_after"] == CHAIN_TENDER_AMOUNT, \
                (f"账户余额应减少 {CHAIN_TENDER_AMOUNT} 元，"
                 f"实际 {res['balance_before']} → {res['balance_after']}")
            assert res["wait_after"] == 0, \
                f"投标后待投金额应清零，实际 {res['wait_after']}"

        # ---------- 5. 前台资金流水：出现「冻结投资金额」 ----------
        with allure.step("交易记录里出现「冻结投资金额」流水"):
            logs = chain.account_log_rows(title)
            allure.attach("\n".join(logs) or "(无)", name="交易记录",
                          attachment_type=allure.attachment_type.TEXT)
            assert logs, "交易记录里查不到这笔投资的冻结流水"
            assert any("冻结" in row for row in logs), \
                f"流水里没有「冻结」字样：{logs[:2]}"
            assert any(f"{CHAIN_TENDER_AMOUNT:.2f}" in row for row in logs), \
                f"流水金额与投标金额 {CHAIN_TENDER_AMOUNT} 不一致：{logs[:2]}"

        # ---------- 6. 后台满标待审 ----------
        with allure.step("后台「满标待审」出现该标"):
            page = chain.review_page.open_full_review_list()
            idx = page.find_row(loan_no)
            assert idx >= 0, f"满标待审列表里找不到贷款号 {loan_no}"
            row = page.row_text(idx)
            allure.attach(row, name="满标待审行",
                          attachment_type=allure.attachment_type.TEXT)
            assert "满标待审" in row, f"该标状态不是「满标待审」：{row}"

        # ---------- 7. 后台投资信息 ----------
        with allure.step("后台「借贷记录 → 投资信息」里出现这笔投标"):
            page = chain.review_page.open_tender_list()
            rows = page.tender_rows(loan_no)
            allure.attach("\n".join(rows) or "(无)", name="投资信息",
                          attachment_type=allure.attachment_type.TEXT)
            assert rows, f"投资信息里找不到标的 {loan_no} 的投标记录"
            assert any(USER_A in r for r in rows), \
                f"投标记录里没有投资人 {USER_A}：{rows[:2]}"
            assert any("待审核" in r for r in rows), \
                f"满标审核前投标状态应为「待审核」：{rows[:2]}"

        # ---------- 8. 满标审核（本环境被第三方托管拦下，单独记一条缺陷用例） ----------
        with allure.step("尝试满标审核，记录本环境的最终结果"):
            resp = chain.review_full(loan_no)
            allure.attach(brief(resp), name="满标审核结果",
                          attachment_type=allure.attachment_type.TEXT)
            assert resp.get("status") is not None, "满标审核接口没有任何响应"
            # 注意：这里只记录不判定。本环境「通过」返回 {"status":100}（无 description），
            # 「不通过」返回「第三方托管复审失败」，前者已在
            # test_02_full_review_failure_has_reason 里单独立为缺陷用例。

        # ---------- 9. 记录一个观察点：冻结后「我的投资」查不到 ----------
        with allure.step("观察：投标资金已冻结，但「我的投资」列表无记录"):
            my = chain.my_invest_rows()
            allure.attach("\n".join(my) or "(空列表)", name="我的投资",
                          attachment_type=allure.attachment_type.TEXT)

    @pytest.mark.defect
    @pytest.mark.xfail(strict=True,
                       reason="满标审核「通过」失败时接口只返回 {\"status\":100}，"
                              "既没有 description 也没有任何界面提示——管理员点了保存等于没点")
    @pytest.mark.xdist_group("e2e_chain")
    @allure.story("满标审核")
    @allure.title("满标审核：通过失败时应返回可读原因，而不是静默返回 status=100")
    def test_02_full_review_failure_has_reason(self, back_page):
        """取一条本套用例自己发的标（标题前缀 UI链路标），对它的满标审核提交「通过」

        只碰自动化自己造的数据，不动环境里其他人的标。
        """
        chain = InvestChainFlow(back_page, back_page)
        assert chain.login_back(), "后台登录失败"

        page = chain.review_page.open_full_review_list()
        idx = page.find_row("UI链路标")
        if idx < 0:
            pytest.skip("满标待审里没有本套用例发的标，跳过（先跑 test_01 造数）")
        loan_no = page.loan_no_of("UI链路标")

        with allure.step(f"对标的 {loan_no} 提交满标审核「通过」"):
            resp = chain.review_full(loan_no)
            allure.attach(brief(resp), name="满标审核响应",
                          attachment_type=allure.attachment_type.TEXT)

        assert resp.get("status") == 200, f"满标审核未成功：{brief(resp)}"
        assert resp.get("description"), \
            "满标审核失败时既没有 description，界面也没有任何提示（静默失败）"
