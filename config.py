# 项目配置相关的文件
import os
from faker import Faker

# 获取项目路径[不同操作系统都可以获取]
PATH = os.path.dirname(__file__)
# print(PATH)
# 项目的地址[切换测试环境]
BASE_URL = "http://121.43.169.97:8081"
BACK_URL = "http://121.43.169.97:8082"
# 人的信息
fk = Faker(locale="zh_CN")
# 姓名，手机号，身份证
NAME = fk.name()
PHONE = fk.phone_number()
CARD = fk.ssn()
# 前台登录测试数据
USER_A = "13800002011"
PWD_A = "Aa123456"
# 后台登录测试数据


# ==========================
# 业务链路框架配置
# ==========================
# 是否无头运行：CI/批量回归用 True，本地调试想看浏览器改成 False
HEADLESS = True

# 关键页面路径集中管理，避免散落在用例里
LOGIN_PATH = "/common/member/login"
CENTER_PATH = "/member/member/center"
CREDIT_APPLY_PATH = "/loan/amount/index"
REGISTER_PATH = "/common/member/reg"           # 前台注册
TRUST_REG_PATH = "/trust/public/reg"           # 开通资金托管（实名提交 + 跳第三方）
BACK_CREDIT_REVIEW_PATH = "/loan/amountapply/list"      # 后台：额度申请审核
BACK_CREDIT_RECORD_PATH = "/loan/amountapplylog/list"   # 后台：额度申请记录
BACK_CREDIT_VERIFY_PATH = "/loan/amount/verify"         # 后台：审核弹窗（&editid=记录ID）

# 额度申请的固定验证码（测试环境写死）
CREDIT_VERIFY_CODE = "8888"
# 额度类型：与页面上的四个 tab 一致
CREDIT_TYPES = ["信用额度", "担保额度", "抵押额度", "流转额度"]
DEFAULT_CREDIT_TYPE = "信用额度"

# 角色：个人中心顶部可切换的两个身份
ROLE_BORROW = "借款账户"
ROLE_INVEST = "投资账户"

# ==========================
# 注册 / 开户 / 后台配置
# ==========================
# 前台注册的固定验证码（图形码 8888，短信码 666666，测试环境写死，不发真短信）
REG_VERIFY_CODE = "8888"
REG_PHONE_CODE = "666666"
# 新账号统一密码
NEW_USER_PWD = "Ab123456"

# 后台管理员账号（额度审核用）
ADMIN_USER = "admin"
ADMIN_PWD = "HM_2023_test"
ADMIN_VERIFY_CODE = "8888"

# 后台登录失败提示
BACK_LOGIN_ERROR_TEXT = "用户名/密码错误"

# 环境可用性探测超时（秒）
ENV_CHECK_TIMEOUT = 5
