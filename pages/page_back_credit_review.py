"""后台「额度申请审核 / 额度申请记录」页面对象

对应 Selenium 版的 page_credit_review.PageCreditReview，但把原来写死的
XPath 和固定 sleep 全部换成了可轮询的逻辑，原因是实测这套后台有三个坑：

1. 后台内容全部装在 iframe#iframe_box 里，操作必须先切 frame；
2. 审核弹窗是**再嵌一层**的 iframe，而且名字会递增
   （xubox_iframe1 / iframe2 / iframe3…），按固定名字找必然时好时坏，
   所以改成「按 URL 里是否含 /loan/amount/verify 来认弹窗」；
3. 工具栏「审核」按钮要求先勾选记录，未勾选点了不会有任何反应，
   而那个单选框是 display:none，只能点行或点 label。
"""
import time

from base.page_base import BasePage
from config import (BACK_CREDIT_REVIEW_PATH, BACK_CREDIT_RECORD_PATH,
                    BACK_CREDIT_VERIFY_PATH)

# 审核列表列序（实测）
REVIEW_COLUMNS = ["ID", "用户名", "额度类型", "申请额度", "通过额度",
                  "详细说明", "状态", "申请时间"]
# 申请记录列序（比上面多两列：审核时间、审核备注）
RECORD_COLUMNS = ["ID", "用户名", "额度类型", "申请额度", "通过额度",
                  "详细说明", "状态", "申请时间", "审核时间", "审核备注"]


class BackCreditReviewPage(BasePage):
    """后台额度审核页"""

    frame_box = "#iframe_box"
    search_input = "input[name=member_name]"
    search_button = "input[type=button]"

    def __init__(self, page, back_url):
        super().__init__(page)
        self.back_url = back_url

    # ---------- iframe ----------
    @property
    def box(self):
        """列表所在的 iframe"""
        return self.page.frame_locator(self.frame_box)

    def _click_menu(self, text, wait=1200):
        self.page.locator("#sidebar a", has_text=text).first.click()
        self.page.wait_for_timeout(wait)

    def _open_submenu(self, parent, child, wait=1500):
        """展开父菜单并点中子项

        后台的父级菜单是「点击切换」：子菜单已展开时再点父级会把它收起，
        所以不能无脑先点父级，必须先判断子项是否已经可见。
        """
        target = self.page.locator("#sidebar a", has_text=child).first
        for _ in range(3):
            if target.is_visible():
                break
            self.page.locator("#sidebar a", has_text=parent).first.click()
            self.page.wait_for_timeout(600)
        target.click()
        self.page.wait_for_timeout(wait)

    # ---------- 导航 ----------
    def open_review_list(self):
        """进入「额度管理 → 额度申请审核」"""
        self._open_submenu("额度管理", "额度申请审核")
        self.box.locator(self.search_input).wait_for(state="visible", timeout=25000)
        self.page.wait_for_timeout(1200)
        return self

    def open_record_list(self):
        """进入「额度管理 → 额度申请记录」"""
        self._open_submenu("额度管理", "额度申请记录")
        self.box.locator(self.search_input).wait_for(state="visible", timeout=25000)
        self.page.wait_for_timeout(1200)
        return self

    # ---------- 搜索 ----------
    def search(self, phone, expect_rows=1, timeout=25):
        """按手机号搜索，轮询到结果行数符合预期

        不能写完就固定 sleep：这里 Angular 是异步刷新，
        列表初始有 20 行（全部待审核），搜索生效后才会变少。
        """
        self.box.locator(self.search_input).fill(phone)
        self.box.locator(self.search_button).first.click()

        end = time.time() + timeout
        while time.time() < end:
            rows = self.box.locator("table tbody tr")
            if rows.count() == expect_rows:
                if expect_rows == 0:
                    return True
                if phone in rows.first.inner_text():
                    return True
            time.sleep(0.4)
        return False

    def get_rows(self, columns=None):
        """解析当前列表，返回 [{列名: 值}, ...]"""
        columns = columns or REVIEW_COLUMNS
        records = []
        rows = self.box.locator("table tbody tr")
        for i in range(rows.count()):
            cells = rows.nth(i).locator("td")
            values = [cells.nth(j).inner_text().strip() for j in range(cells.count())]
            if not values or not any(values):
                continue
            records.append(dict(zip(columns, values)))
        return records

    def first_record(self):
        records = self.get_rows()
        return records[0] if records else None

    # ---------- 审核 ----------
    def _wait_dialog_frame(self, timeout=12):
        """等审核弹窗出现

        弹窗 iframe 的 name 每次打开都会递增，不能按名字找，
        只能按 URL 里有 /loan/amount/verify 来认。
        """
        end = time.time() + timeout
        while time.time() < end:
            for frame in self.page.frames:
                if BACK_CREDIT_VERIFY_PATH in frame.url:
                    return frame
            time.sleep(0.3)
        return None

    def open_review_dialog(self, record_id, timeout=12):
        """打开某条记录的审核弹窗

        先按真实操作路径点（勾选首行 → 点工具栏「审核」）；
        这套后台的工具栏按钮偶发点击无响应，所以留一条兜底路径：
        直接打开弹窗自身的地址（表单与弹窗内完全一致）。

        :return: (frame, page) —— 命中弹窗时返回 frame，走兜底时返回独立 page
        """
        # 1) 正常路径
        self.box.locator("table tbody tr").first.locator("td").nth(1).click()
        self.page.wait_for_timeout(800)
        self.page.frame(name="iframe_box").evaluate(
            """() => {
                const a = document.querySelector('a[ng-click*="editList"]');
                if (a) a.click();
            }"""
        )
        frame = self._wait_dialog_frame(timeout)
        if frame is not None:
            return frame, None

        # 2) 兜底路径
        page = self.page.context.new_page()
        page.goto(f"{self.back_url}{BACK_CREDIT_VERIFY_PATH}&editid={record_id}",
                  timeout=30000)
        page.wait_for_selector("input[name=status]", state="attached", timeout=20000)
        return None, page

    def fill_review(self, target, note, verifycode, approve=True):
        """填写审核弹窗并提交

        :param target: frame 或 page（两者都有 locator，可统一处理）
        """
        status_value = "1" if approve else "-1"
        # 单选框是 Ace 风格的隐藏 input，直接点 input 不会切换，必须点外层 label
        target.locator(
            f"label:has(input[name=status][value='{status_value}'])"
        ).click()
        target.locator("textarea").fill(note)
        target.locator("input[name=valicode]").fill(verifycode)
        target.locator("input[type=submit]").first.click()

    def review(self, record_id, note, verifycode, approve=True):
        """一次完整的审核操作，返回审核后打开记录页所需的 record_id"""
        frame, new_page = self.open_review_dialog(record_id)
        target = frame if frame is not None else new_page
        self.fill_review(target, note, verifycode, approve)

        # 提交后弹窗会自动关闭；兜底页面则手动关掉
        if new_page is not None:
            self.page.wait_for_timeout(4000)
            new_page.close()
        else:
            self.page.wait_for_timeout(5000)
        return record_id

    # ---------- 记录页核对 ----------
    def find_record(self, phone, remark=None, expect_rows=1, timeout=25):
        """在「额度申请记录」里按手机号（可选再加说明）定位一条记录"""
        self.open_record_list()
        if not self.search(phone, expect_rows=expect_rows, timeout=timeout):
            return None
        records = self.get_rows(RECORD_COLUMNS)
        if remark is None:
            return records[0] if records else None
        for record in records:
            if remark in (record.get("详细说明") or ""):
                return record
        return None
