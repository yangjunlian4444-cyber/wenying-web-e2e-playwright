"""账号业务流：注册 → 开通资金托管

把「注册」和「开通托管」这两个跨页面、跨窗口的操作串成一次调用，
用例里只写业务意图，不再关心点哪个选择器。

为什么需要每次造新号：
- 注册只能用未注册过的手机号，写死一个号第二次跑就必然失败；
- 开通托管、申请额度都会改变账号状态（实名已提交、待审核记录变多），
  复用同一个账号跑几轮之后用例就互相污染了。
"""
import random

from config import BASE_URL, NEW_USER_PWD, REG_VERIFY_CODE, REG_PHONE_CODE
from pages.page_open_account import OpenAccountPage
from pages.page_register import RegisterPage


def gen_phone():
    """生成一个格式合法、且大概率未注册的手机号"""
    prefix = random.choice(["138", "139", "150", "151", "158", "186", "187", "188"])
    return prefix + "".join(random.choice("0123456789") for _ in range(8))


def gen_id_card(seq=None):
    """按国标校验位算法生成一个能过前端校验的身份证号"""
    seq = seq or f"{random.randint(100, 999)}"
    base = "440301" + "19900101" + seq
    weights = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    mapping = "10X98765432"
    total = sum(int(base[i]) * weights[i] for i in range(17))
    return base + mapping[total % 11]


class AccountFlow:
    """注册 + 开通资金托管"""

    def __init__(self, page, base_url=BASE_URL):
        self.page = page
        self.base_url = base_url

    # ---------- 注册 ----------
    def register(self, phone=None, password=NEW_USER_PWD):
        """注册一个新账号，返回 {phone, password, result, success}"""
        phone = phone or gen_phone()
        reg = RegisterPage(self.page).open(self.base_url)
        reg.register(phone, password, REG_VERIFY_CODE, REG_PHONE_CODE)
        result = reg.wait_result()
        return {
            "phone": phone,
            "password": password,
            "result": result,
            "success": reg.is_success(),
        }

    # ---------- 开通资金托管 ----------
    def open_account(self, real_name="张三", id_card=None):
        """开通资金托管，返回第三方结果页的文本（测试环境为 UserRegister OK）"""
        id_card = id_card or gen_id_card()
        page_obj = OpenAccountPage(self.page)
        third_party = page_obj.open_account(self.base_url, real_name, id_card)
        try:
            text = third_party.inner_text("body")
        except Exception:
            text = ""
        third_party.close()
        return text

    # ---------- 组合 ----------
    def register_and_open(self, real_name="张三"):
        """注册 + 开户，返回账号信息与开户结果"""
        info = self.register()
        assert info["success"], f"注册失败：{info['result']}"
        info["open_result"] = self.open_account(real_name=real_name)
        return info
