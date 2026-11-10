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

# ==========================
# 投资业务（2026-11 补充）
# ==========================
# 标的详情页（hash 路由，切换标的必须 reload 才会重新加载）
LOAN_DETAIL_PATH = "/common/loan/loaninfoview"
# 默认使用的标：100 元/份、可投 500 份、需投资密码
# 选它是因为单价最低，余额 1000 元能覆盖"余额不足"之外的场景
TARGET_LOAN_ID = "3208"
TARGET_UNIT_PRICE = 100        # 每份单价（元）
TARGET_TOTAL_SHARES = 500      # 可投份数

# 投资账户下的页面
MY_INVEST_PATH = "/loan/tender/mytender"        # 我的投资
RECOVER_PLAN_PATH = "/loan/recover/index"       # 我的收款计划
TRANSFER_PATH = "/loan/transfer/mytransfer"     # 债权转让
ACCOUNT_LOG_PATH = "/finance/accountlog/index"  # 交易记录

# 风险测评
RISK_RESULT_PATH = "/risk/answer/result"        # 测评结果页
RISK_QUIZ_PATH = "/risk/answer/record"          # 测评问卷页
RISK_QUESTION_COUNT = 10                        # 问卷题数（实测）

# 投资年化利率（标的 3208 展示值，用于收益计算断言）
TARGET_APR = 0.06
TARGET_PERIOD_MONTHS = 1

# 无投资密码的标（用于验证金额/份数校验，避免被密码环节卡住）
# 50000 元/份、可投 4 份，账户余额 1000 元 → 「1 份即超余额」，天然覆盖余额不足场景
LOAN_NO_PWD_ID = "2986"
LOAN_NO_PWD_UNIT_PRICE = 50000
LOAN_NO_PWD_SHARES = 4

# ==========================
# 跨端全链路：后台发标 → 初审 → 前台投标 → 满标待审
# ==========================
# 后台各环节的列表地址（菜单点进去后 iframe 里的真实 URL）
BACK_LOAN_PUBLISH_PATH = "/loan/loan/add"        # 所有借款 → 发布借款
BACK_FIRST_REVIEW_PATH = "/loan/verify/list"     # 初审管理 → 初审标
BACK_FULL_REVIEW_PATH = "/loan/full/list"        # 满标管理 → 满标待审
BACK_TENDER_LIST_PATH = "/loan/tender/list"      # 借贷记录 → 投资信息

# 发标用的借款人：和投资人（USER_A）必须是两个账号，
# 否则前台会以「不能投自己的标」拒绝（实测业务规则）
CHAIN_BORROWER = "19999999991"
CHAIN_BORROW_AMOUNT = 100       # 借款总额（元）：系统下限 100 元，投 1 笔即可满标
CHAIN_TENDER_UNIT = 100         # 最低投标金额（元）：1「份」= 100 元
CHAIN_APR = 6                   # 年利率（%），范围 3%-10%
CHAIN_PERIOD = "1个月"
CHAIN_VALIDATE = "3天"          # 等标期限
CHAIN_TENDER_AMOUNT = 100       # 前台实际投标金额（元）
CHAIN_REVIEW_TAG = "UI自动化"    # 初审「标签」是必填项（界面没有任何红星提示）
