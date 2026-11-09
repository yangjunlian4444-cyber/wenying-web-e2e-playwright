"""开通资金托管页（/trust/public/reg）的页面对象

对应 Selenium 版的 page_open_account.PageOpenAccount。

这个流程分三步（页面上的步骤条）：
  ① 信息提交：填真实姓名 + 身份证号
  ② 开通账户：点「立即开通」，弹出第三方托管平台窗口
  ③ 第三方页面返回结果（测试环境返回 OK）

注意两个坑：
- 输入框没有 id，只有 name（input[name=realname] / input[name=card_id]），
  用 #realname 会找不到元素——这也是 Selenium 版用 By.NAME 的原因。
- 「立即开通」是弹出的新窗口，不是页内跳转，必须用 expect_popup 接。
"""
from base.page_base import BasePage
from config import TRUST_REG_PATH


class OpenAccountPage(BasePage):
    """开通资金托管页"""

    realname_input = "input[name=realname]"
    card_input = "input[name=card_id]"
    identity_submit = "#safeName input[type=submit]"
    third_party_btn = "input[type=button]"      # 文案「立即开通」

    def open(self, base_url):
        self.open_url(base_url + TRUST_REG_PATH)
        self.page.wait_for_timeout(2000)
        return self

    # ---------- 步骤一：实名信息 ----------
    def need_identity(self):
        """当前是否需要先填实名信息（已提交过的账号会直接停在第三步）"""
        return self.page.locator(self.realname_input).count() > 0

    def submit_identity(self, real_name, id_card):
        self.base_input(self.realname_input, real_name)
        self.base_input(self.card_input, id_card)
        self.base_click(self.identity_submit)
        # 提交后页面切到「开通账户」这一步
        self.page.wait_for_selector(self.third_party_btn, timeout=20000)

    # ---------- 步骤二：跳第三方 ----------
    def open_third_party_account(self, timeout=25000):
        """点「立即开通」，返回第三方托管平台的 page 对象"""
        with self.page.expect_popup(timeout=timeout) as popup_info:
            self.base_click(self.third_party_btn)
        new_page = popup_info.value
        try:
            new_page.wait_for_load_state("load", timeout=15000)
        except Exception:
            pass
        return new_page

    # ---------- 整体 ----------
    def open_account(self, base_url, real_name, id_card):
        """一次完整的开通操作：进页面 → 按需填实名 → 跳第三方

        :return: 第三方结果页的 page 对象
        """
        self.open(base_url)
        if self.need_identity():
            self.submit_identity(real_name, id_card)
        return self.open_third_party_account()
