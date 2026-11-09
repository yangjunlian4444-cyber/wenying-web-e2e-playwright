"""注册页（/common/member/reg）的页面对象

对应 Selenium 版的 papge_register.PageRegister，差异：
- Selenium 版断言的是页面上的元素文本，注册失败时那个元素其实一直是空的；
- 这里改为「优先取浮层提示，取不到再用接口返回兜底」：
  实测注册失败时浮层（.xubox_msg）只显示约 0.8 秒就消失，
  用固定 sleep 去抓必然时好时坏，所以两种来源都留一份。
"""
import time

from base.page_base import BasePage
from config import REGISTER_PATH, REG_VERIFY_CODE, REG_PHONE_CODE, NEW_USER_PWD


class RegisterPage(BasePage):
    """前台注册页"""

    # ---------- 表单 ----------
    phone_input = "#phone"
    password_input = "#password"
    verifycode_input = "#verifycode"
    sms_button = "#get_phone_code"
    phone_code_input = "#phone_code"
    agree_checkbox = "#dy_server"
    submit_button = ".lg-btn"

    # ---------- 结果 ----------
    toast = ".xubox_msg"          # 失败提示浮层（约 0.8 秒后消失）
    success_text = "注册成功"      # 成功页可见文案：恭喜您，注册成功！

    def __init__(self, page):
        super().__init__(page)
        self._api_msg = None
        # 注册接口返回里的 description，作为浮层漏抓时的兜底
        page.on("response", self._on_response)

    def _on_response(self, resp):
        try:
            if resp.url.endswith("/member/public/reg") and resp.request.method == "POST":
                self._api_msg = resp.json().get("description")
        except Exception:
            pass

    # ---------- 打开 ----------
    def open(self, base_url):
        self.open_url(base_url + REGISTER_PATH)
        self.page.wait_for_selector(self.phone_input, timeout=15000)
        return self

    # ---------- 操作 ----------
    def request_sms_code(self):
        """点「获取短信验证码」

        测试环境不会真发短信，后端直接返回固定码 666666。
        """
        self.base_click(self.sms_button)

    def fill_form(self, phone, password=NEW_USER_PWD,
                  verifycode=REG_VERIFY_CODE, phone_code=REG_PHONE_CODE):
        """填写注册表单（含勾选协议、获取短信码）"""
        if not self.page.locator(self.agree_checkbox).is_checked():
            self.page.locator(self.agree_checkbox).check(force=True)

        self.base_input(self.phone_input, phone)
        self.base_input(self.password_input, password)
        self.base_input(self.verifycode_input, verifycode)

        self.request_sms_code()
        # 等短信码下发，否则随即填入会被前端清空
        self.page.wait_for_timeout(1500)

        self.base_input(self.phone_code_input, phone_code)

    def submit(self):
        self.base_click(self.submit_button)

    def register(self, phone, password=NEW_USER_PWD,
                 verifycode=REG_VERIFY_CODE, phone_code=REG_PHONE_CODE):
        """一次完整的注册操作"""
        self.fill_form(phone, password, verifycode, phone_code)
        self.submit()

    # ---------- 结果 ----------
    def wait_result(self, timeout=8):
        """等待并返回注册结果文本

        成功 → 「注册成功」
        失败 → 浮层提示原文（如「手机已存在!」）

        注意：不能用「div.reg-step-last 是否存在」判断成功——
        这个节点在失败时也存在于 DOM 里，只是不可见。
        """
        end = time.time() + timeout
        while time.time() < end:
            if self.is_success():
                return "注册成功"
            layer = self.page.locator(self.toast)
            if layer.count() and layer.first.is_visible():
                text = layer.first.inner_text().strip()
                if text:
                    return text
            time.sleep(0.1)
        return self._api_msg or ""

    def is_success(self):
        """当前是否停留在注册成功页（按可见文案判断）"""
        try:
            return self.success_text in self.page.inner_text("body")
        except Exception:
            return False
