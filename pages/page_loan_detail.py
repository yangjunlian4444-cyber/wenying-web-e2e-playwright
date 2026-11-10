"""标的详情页 + 认购弹窗

实测这套前台投资页有四个坑，全部在这里处理掉：

1. 详情页是 hash 路由（/common/loan/loaninfoview#?id=xxx），直接改 hash
   不会重新加载，页面会停在上一个标的，所以必须 reload；
2. 认购弹窗内容不在主文档，而在一层 xubox iframe 里，且 iframe 名字会递增
   （xubox_iframe1/2/3…），关闭后 iframe 还留在 frames 列表里不会移除，
   因此「按新增 frame 找」从第二次起必然失败 —— 改用 URL 含 investview 来认；
3. 详情页 DOM 渲染完时 ng-click 可能还没绑定，此时点「认购」没有任何反应，
   所以要「点一次 → 等不到弹窗 → 再点一次」；
4. 份数输入框的值带单位（"1份"），且 Angular 要等 input 事件才会更新模型，
   直接读初始 value 会被误导（看起来有值，模型其实是空的）；
5. 同一功能有两套按钮模板 —— 普通标是「确认投标」，流转标是「认 购」，
   class 都是 tender-sub，靠 ng-if 切换。直接写 input.tender-sub 会命中 2 个元素
   触发 strict mode 报错，必须按可见性或 value 文案区分。
"""
import re
import time

from base.page_base import BasePage
from config import BASE_URL, LOAN_DETAIL_PATH


def parse_amount(text):
    """从「1,000.00元」「￥0.50」这类文本里取出数字"""
    if not text:
        return None
    m = re.search(r"([\d,]+(?:\.\d+)?)", text.replace(",", ""))
    return float(m.group(1)) if m else None


class LoanDetailPage(BasePage):
    """标的详情页（含认购弹窗）"""

    pay_shares = "input.tender-sub"          # 详情页右侧的投标按钮（普通标/流转标两套）
    amount_input = "input.tz-cash"           # 详情页右侧「投资金额」输入框（不设密码的标）
    summary_balance = "账户余额"

    def __init__(self, page):
        super().__init__(page)
        # 捕获 window.alert / confirm：部分提示走原生弹窗，不接就会挂住用例
        self._alerts = []
        self.page.on("dialog", self._on_dialog)

    def _on_dialog(self, dialog):
        self._alerts.append(dialog.message)
        dialog.dismiss()

    def pay_button(self):
        """取当前标的的投标按钮

        普通标渲染「确认投标」、流转标渲染「认 购」，class 都是 tender-sub，
        两个 input 同时在 DOM 里（靠 ng-if 控制显示），所以优先挑可见的那个。
        """
        visible = self.page.locator(f"{self.pay_shares}:visible")
        if visible.count() == 1:
            return visible.first
        for sel in (f"{self.pay_shares}[value*='认']",
                    f"{self.pay_shares}[value*='确认投标']"):
            loc = self.page.locator(sel)
            if loc.count() and loc.first.is_visible():
                return loc.first
        return self.page.locator(self.pay_shares).first

    # ---------- 打开 ----------
    def open(self, loan_id):
        self.page.goto(f"{BASE_URL}{LOAN_DETAIL_PATH}#?id={loan_id}",
                       wait_until="domcontentloaded")
        # hash 变化不会重新加载，必须 reload，否则会停在上一个标的
        self.page.reload(wait_until="domcontentloaded")
        self.page.locator(f"{self.pay_shares}:visible").wait_for(
            state="visible", timeout=30000)
        self.page.wait_for_timeout(1500)
        return self

    def open_any(self, loan_id):
        """打开标的详情，但不要求出现「确认投标」按钮

        满标/放款后的标的，右侧按钮会变成灰色的「满标待审」，
        此时 open() 会一直等不到 tender-sub；但余额、待投金额这些数据仍要能读，
        所以另留一个宽松入口给「投标后复查」用。
        """
        self.page.goto(f"{BASE_URL}{LOAN_DETAIL_PATH}#?id={loan_id}",
                       wait_until="domcontentloaded")
        self.page.reload(wait_until="domcontentloaded")
        self.page.locator("text=投资总额").first.wait_for(
            state="visible", timeout=30000)
        self.page.wait_for_timeout(1500)
        return self

    # ---------- 详情页数据 ----------
    @property
    def body_text(self):
        return self.page.inner_text("body")

    def available_shares(self):
        """可投份数（详情页右侧「可投份数500份」）"""
        m = re.search(r"可投份数\s*(\d+)\s*份", self.body_text)
        return int(m.group(1)) if m else None

    def transferred_shares(self):
        """已流转份数"""
        m = re.search(r"已流转[：:]\s*(\d+)\s*份", self.body_text)
        return int(m.group(1)) if m else None

    def min_shares(self):
        """最小流转金额（元）"""
        m = re.search(r"最小流转[：:]\s*([\d,]+)\s*元", self.body_text)
        return parse_amount(m.group(1)) if m else None

    def total_amount(self):
        """投资总额（元）"""
        m = re.search(r"([\d,]+(?:\.\d+)?)\s*元\s*\|?\s*投资总额", self.body_text)
        if not m:
            m = re.search(r"投资总额", self.body_text)
        # 文本顺序是「50,000.00元 | 投资总额」
        m2 = re.search(r"([\d,]+\.\d{2})元\s*\n?\s*投资总额", self.body_text)
        return parse_amount(m2.group(1)) if m2 else None

    def balance(self):
        """账户余额（元）"""
        m = re.search(r"账户余额\s*([\d,]+(?:\.\d+)?)\s*元", self.body_text)
        return parse_amount(m.group(1)) if m else None

    def wait_amount(self):
        """待投金额（元）：页面右侧「可投金额 100.00元」"""
        m = re.search(r"可投金额\s*([\d,]+(?:\.\d+)?)\s*元", self.body_text)
        return parse_amount(m.group(1)) if m else None

    # ---------- 按金额投标（不设投资密码的标走这条路径）----------
    def fill_amount(self, amount):
        """填投标金额（详情页右侧 input.tz-cash）

        和份数输入框一样，Angular 要收到 input 事件才更新模型，
        所以必须真实输入，不能用 fill 之后直接读 value 判断成败。
        """
        box = self.page.locator(self.amount_input)
        box.click()
        box.press("Control+a")
        box.press("Delete")
        if str(amount) != "":
            box.type(str(amount), delay=60)
        self.page.wait_for_timeout(600)
        return box.input_value()

    def submit_tender(self, frame, wait=6000):
        """弹窗内点「马上投标」

        注意：提交成功后这层 xubox iframe 不会立刻销毁（系统只是把外层关了，
        frame 还挂在 page.frames 里），所以**不能**用「弹窗是否还在」判断成败，
        成交与否一律以账户余额和待投金额为准。
        """
        frame.locator("#tender_new_submit").click()
        self.page.wait_for_timeout(wait)
        return True

    def invest_record_count(self):
        """详情页「投资记录N」"""
        m = re.search(r"投资记录\s*(\d+)", self.body_text)
        return int(m.group(1)) if m else None

    # ---------- 认购弹窗 ----------
    def open_bid_dialog(self, timeout=25):
        """打开认购弹窗，返回弹窗 iframe；失败返回 None

        :param timeout: 总超时，内含「点一次不行再点一次」的重试
        """
        end = time.time() + timeout
        while time.time() < end:
            frame = next((f for f in self.page.frames if "investview" in f.url), None)
            if frame is not None:
                self.page.wait_for_timeout(1200)
                return frame
            try:
                self.pay_button().click(timeout=8000)
            except Exception:
                # 元素被上一轮残留的遮罩挡住时，清掉遮罩再试
                self._clear_shade()
            time.sleep(4)
        return None

    def _clear_shade(self):
        """清掉残留的 xubox 遮罩（它会把所有点击都拦下来）"""
        try:
            self.page.evaluate(
                """() => {
                    document.querySelectorAll('[id^=xubox_shade]').forEach(e => e.remove());
                }"""
            )
        except Exception:
            pass

    @staticmethod
    def dialog_shares_input(frame):
        return frame.locator("input[name=amount]")

    def fill_shares(self, frame, shares):
        """填投资份数

        输入框值形如「1份」，要先清空再输入，Angular 才会收到 input 事件更新模型。
        """
        box = frame.locator("input[name=amount]")
        box.click()
        box.press("Control+a")
        box.press("Delete")
        if str(shares) != "":
            box.type(str(shares), delay=60)
        self.page.wait_for_timeout(800)
        return box.input_value()

    def fill_password(self, frame, password):
        frame.locator("input[name=password]").fill(password)

    def calc_income(self, frame):
        """点「点此计算预期收益」，返回弹窗内文本"""
        frame.locator("input[value='点此计算预期收益']").click()
        self.page.wait_for_timeout(2200)
        return frame.locator("body").inner_text()

    def submit_bid(self, frame, wait=4000):
        """点「马上认购」，返回 (弹窗是否仍在, 提示文本列表, 原生弹窗消息)"""
        self._alerts.clear()
        frame.locator("#tender_new_submit").click()
        self.page.wait_for_timeout(wait)

        alive = any("xubox" in (f.name or "") for f in self.page.frames)
        messages = []
        layers = self.page.locator(".xubox_layer")
        for i in range(layers.count()):
            if layers.nth(i).is_visible():
                text = layers.nth(i).inner_text().strip().replace("\n", " | ")
                if text:
                    messages.append(text)
        return alive, messages, list(self._alerts)

    def close_dialog(self):
        for sel in [".xubox_close", "a.xubox_close"]:
            loc = self.page.locator(sel).first
            if loc.count() and loc.is_visible():
                loc.click()
                self.page.wait_for_timeout(600)
                return True
        return False
