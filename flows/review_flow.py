"""审核业务流：后台登录 → 搜到申请 → 审核通过 → 回记录页核对

跨的是两个站点：后台（8082）操作审核，前台（8081）看结果，
所以这个 flow 同时持有后台 page 和前台 page。
"""
from config import BACK_URL, ADMIN_USER, ADMIN_PWD, ADMIN_VERIFY_CODE
from pages.page_back_credit_review import BackCreditReviewPage
from pages.page_back_login import BackLoginPage


class ReviewFlow:
    """后台额度审核"""

    def __init__(self, back_page, back_url=BACK_URL):
        self.page = back_page
        self.back_url = back_url

    # ---------- 登录 ----------
    def login(self, username=ADMIN_USER, password=ADMIN_PWD,
              valicode=ADMIN_VERIFY_CODE):
        login = BackLoginPage(self.page).open(self.back_url)
        login.login(username, password, valicode)
        if not login.wait_result():
            return False

        # 登录成功只是 URL 变了，左侧菜单是随后异步渲染的。
        # 这里只等「节点挂载」不等「可见」：菜单在部分分辨率下是收起状态。
        # 等不到说明被弹回了登录页（会话失效），按登录失败处理。
        try:
            self.page.wait_for_selector("#sidebar", state="attached", timeout=20000)
        except Exception:
            return False
        self.page.locator("#sidebar a").first.wait_for(state="attached", timeout=20000)
        self.page.wait_for_timeout(1200)
        return True

    # ---------- 审核 ----------
    def approve(self, phone, note="自动审核通过", verifycode=ADMIN_VERIFY_CODE,
                retries=2):
        """在「额度申请审核」里找到该用户的申请并审核通过

        这套后台的审核弹窗偶尔会出现「提交了但没生效」的情况
        （弹窗关闭、列表刷新，但记录仍是待审核），
        所以提交后回列表复查一次：还在待审核就重试，
        避免把偶发问题当成业务失败上报。

        :return: 审核前列表里的那条记录（含 ID / 申请额度等）
        """
        review = BackCreditReviewPage(self.page, self.back_url)

        for attempt in range(1, retries + 1):
            review.open_review_list()
            assert review.search(phone), \
                f"后台在「额度申请审核」里搜不到手机号 {phone} 的待审核记录"

            record = review.first_record()
            assert record is not None, "搜索到记录但解析为空"
            review.review(record["ID"], note, verifycode, approve=True)

            # 复查：审核通过的记录会从「待审核」列表里消失
            review.open_review_list()
            if review.search(phone, expect_rows=0, timeout=10):
                return record

            print(f"[WARN] 第 {attempt} 次审核未生效，重试（记录 ID={record['ID']}）")

        raise AssertionError(f"审核重试 {retries} 次仍未生效：手机号 {phone}")

    # ---------- 记录核对 ----------
    def get_record(self, phone):
        """在「额度申请记录」里取该用户最新一条记录"""
        review = BackCreditReviewPage(self.page, self.back_url)
        return review.find_record(phone)
