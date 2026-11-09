"""额度申请页（/loan/amount/index）的页面对象

与旧的 page_credit.py 的区别：
- 旧版只关心"提交后 toast 显示什么"，属于文案级断言；
- 新版额外解析「我的借款申请」记录表，能够断言"这笔申请有没有真的落库、字段对不对"。
"""
from base.page_base import BasePage
from config import CREDIT_APPLY_PATH, CREDIT_VERIFY_CODE, DEFAULT_CREDIT_TYPE


def display_matches(display, expected):
    """比较页面上显示的文本与期望值。

    申请记录表的「详细说明」列对超长内容做了截断（显示为 '正向110923...'），
    所以不能直接用 == 比较，改为按可见前缀匹配。
    """
    if display is None:
        return False
    if display == expected:
        return True
    visible = display.rstrip(".").strip()
    if not visible:
        return False
    return expected.startswith(visible) or display.startswith(expected)


class CreditApplyPage(BasePage):
    """申请额度页"""

    # ---------- 表单 ----------
    amount_input = "#amount_account"
    remark_input = '[name="remark"]'
    verifycode_input = "#verifycode"
    submit_btn = ".btn-submit.btn-md"

    # ---------- 提交结果 ----------
    toast = ".xubox_layer"

    # ---------- 申请记录表 ----------
    record_table = "table.table-striped"
    record_rows = "table.table-striped tbody tr"
    COLUMNS = ["申请时间", "申请类型", "申请金额(元)", "通过金额(元)",
               "详细说明", "状态", "审核时间", "审核备注"]

    def open(self, base_url):
        """直接打开额度申请页"""
        self.open_url(base_url + CREDIT_APPLY_PATH)
        self.page.wait_for_selector(self.amount_input, timeout=15000)
        return self

    def select_type(self, type_name):
        """选择申请类型：信用 / 担保 / 抵押 / 流转
        注意：#mamountapply 是表单容器，必须限定在容器内点击，
        否则会同时命中下方记录表里「申请类型」列的单元格（曾因此 strict mode 报错）。
        """
        self.page.locator(f"#mamountapply label:has-text('{type_name}')").first.click()

    def fill_form(self, amount, remark, verifycode=CREDIT_VERIFY_CODE):
        """填写申请表单"""
        self.base_input(self.amount_input, str(amount))
        self.base_input(self.remark_input, remark)
        if verifycode is not None:
            self.base_input(self.verifycode_input, str(verifycode))

    def submit(self):
        """点击提交"""
        self.base_click(self.submit_btn)

    def apply_credit(self, amount, remark, verifycode=CREDIT_VERIFY_CODE,
                     type_name=DEFAULT_CREDIT_TYPE):
        """一次完整的额度申请操作"""
        self.select_type(type_name)
        self.fill_form(amount, remark, verifycode)
        self.submit()

    # ---------- 提交结果 ----------
    def get_toast(self, timeout=10000):
        """等待并返回提交结果提示"""
        self.page.locator(self.toast).wait_for(state="visible", timeout=timeout)
        return self.get_text(self.toast)

    # ---------- 记录表 ----------
    def _wait_rows_ready(self, timeout=8.0):
        """等记录表的行渲染出来。

        该页面是 Angular 渲染，表格是异步填充的：
        如果页面一加载就取行数，会得到 0，导致"提交前有 0 条"的错误快照。
        """
        import time
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.page.locator(self.record_rows).count() > 0:
                return True
            self.page.wait_for_timeout(200)
        return False

    def get_records(self):
        """解析申请记录表，返回 [{列名: 值}, ...]，顺序与页面一致（最新在最前）"""
        self._wait_rows_ready()
        records = []
        rows = self.page.locator(self.record_rows)
        for i in range(rows.count()):
            cells = rows.nth(i).locator("td")
            values = [cells.nth(j).inner_text().strip() for j in range(cells.count())]
            if not values or not any(values):
                continue
            records.append(dict(zip(self.COLUMNS, values)))
        return records

    def find_record(self, remark):
        """按「详细说明」定位一条申请记录，找不到返回 None

        注意：该列会截断超长文本，所以用前缀匹配而不是等值匹配。
        """
        for record in self.get_records():
            if display_matches(record.get("详细说明"), remark):
                return record
        return None

    def reload(self, base_url):
        """重新加载页面，获取最新记录（提交后列表不会自动刷新）"""
        self.open_url(base_url + CREDIT_APPLY_PATH)
        self.page.wait_for_selector(self.record_table, timeout=15000)
        return self
