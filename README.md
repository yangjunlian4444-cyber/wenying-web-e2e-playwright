# 稳盈理财平台 · UI 自动化测试

基于 `Playwright + PO 模式 + pytest` 的 Web UI 自动化测试框架，覆盖理财平台 **6 个业务模块 + 1 条跨端闭环链路**：
前台登录、注册开户、开通资金托管、额度申请、后台登录、后台额度审核，以及「注册 → 开户 → 申请额度 → 后台审核 → 前台核对」端到端流程。

## 项目背景

理财平台的登录与额度申请是核心业务链路，版本迭代频繁，每次回归都需要人工重复执行。
本项目采用 PO（Page Object）模式对页面元素与操作进行分层封装，将业务用例与页面实现解耦，
页面改版时只需调整页面对象，用例层基本不用改动。

## 技术栈

| 类别 | 技术 |
|------|------|
| 语言 | Python 3.10+ |
| 自动化工具 | Playwright（同步 API） |
| 设计模式 | PO（Page Object） |
| 测试框架 | pytest（fixture / 参数化 / marker 分级） |
| 并发与稳定性 | pytest-xdist（多进程并行）· pytest-rerunfailures（超时重试） |
| 报告 | Allure |
| 测试数据 | JSON + Faker 随机数据 |

## 目录结构

```
02_ui_automation_playwright/
├── base/
│   └── page_base.py          基类：12 类通用操作封装
├── pages/                    页面对象层（PO）
│   ├── page_login.py           登录页：输入手机号/密码、点击登录、获取提示
│   ├── page_credit.py          额度申请页：切换账号、输入金额/备注/验证码、提交、取结果
│   ├── page_credit_apply.py    额度申请页（新版）：额外解析申请记录表，支持数据级断言
│   ├── page_register.py        注册页：填表 / 获取短信码 / 捕获失败浮层
│   ├── page_open_account.py    开通资金托管：实名提交 + 跳第三方窗口
│   ├── page_back_login.py      后台登录页（8082）
│   └── page_back_credit_review.py  后台额度审核 / 申请记录（双层 iframe）
├── flows/                    业务流层
│   ├── borrow_flow.py          借款链路：登录 → 切换借款账户 → 申请额度 → 校验记录
│   ├── account_flow.py         账号链路：注册 → 开通托管（自带造数）
│   └── review_flow.py          审核链路：后台登录 → 审核通过 → 记录核对
├── scripts/                  用例层
│   ├── test_login.py           登录用例（数据驱动，覆盖成功/密码错误/用户不存在）
│   ├── test_borrow_flow.py     借款链路用例：断言申请记录是否落库
│   ├── test_register.py        注册用例：成功 / 已注册被拦截
│   ├── test_open_account.py    开通托管用例
│   ├── test_back_login.py      后台登录用例：成功 / 密码错误
│   ├── test_credit_review.py   后台审核用例：审核通过并核对记录
│   └── test_e2e_loan.py        端到端闭环：注册到审核通过，前台核对
├── data/                     测试数据
│   ├── login_data.json         登录数据（成功 / 密码错误 / 用户不存在）
│   └── credit_data.json        额度申请数据
├── utils/
│   └── tools.py                日志封装 GetLog、JSON 读取 read_json
├── img/                      用例执行截图
├── report/                   Allure 原始结果
├── config.py                 环境配置（前台/后台地址、测试账号、验证码、路径）
├── conftest.py               fixture：浏览器生命周期、登录态、前后台页面
├── pytest.ini                pytest 配置
└── requirements.txt          依赖清单
```

## 框架设计说明

**1. base 层：通用操作封装（12 类）**

`base/page_base.py` 封装了页面操作的原子能力，页面对象只关注业务语义：

| 方法 | 作用 |
|------|------|
| `open_url` | 打开页面 |
| `base_click` / `base_input` / `get_text` | 点击、输入、取文本 |
| `base_hover` / `base_double_click` / `base_right_click` | 悬停、双击、右键 |
| `get_new_window` | 多窗口切换 |
| `get_frame` | iframe 切换 |
| `base_select_option` | 下拉框选择 |
| `get_screen_shot` | 截图留存 |

**2. pages 层：PO 页面对象**

每个页面一个类，元素定位作为类属性，页面操作作为方法，并区分三个层次：

- **单步操作**：`input_phone()`、`click_login_btn()`
- **业务组合**：`login()` = 输手机号 + 输密码 + 点登录
- **结果获取**：`get_success_result()`、`get_fail_result()`

**3. scripts 层：测试用例**

用例只调用页面对象的业务方法，不直接操作元素定位，实现「用例与页面解耦」。

**4. fixture 管理前置**

`conftest.py` 中管理浏览器启动/关闭与登录前置 `a_login`，
需要登录态的用例直接注入，避免重复登录：

```python
def test_00_credit(self, page, a_login, amount, remark, code, expect_result, img):
```

**5. 数据驱动**

`test_login.py` 通过 `@pytest.mark.parametrize` + `data/login_data.json`
实现数据与脚本分离，新增场景只需往 JSON 里加一条数据，不用改代码。

**6. 等待策略**

前台用例不写固定 `sleep`，依赖 Playwright 的自动等待能力（元素可交互、页面加载完成）。
只有三类场景会保留**显式短等待**，且都写在页面对象层、用例层无感知：

- 后台审核的弹窗是 iframe 异步挂载，`frame` 句柄出现不代表内容已渲染；
- 提交审核后列表是 AJAX 局部刷新，需等刷新完成才能核对状态；
- 注册失败提示浮层只显示约 0.8 秒，需快速轮询抓取（配接口返回兜底）。

## 业务链路框架（重构说明）

初版是页面驱动写法：用例直接调页面对象的单步方法，登录、额度申请两个模块各写了
多轮迭代版本（手写 → 抽 fixture → 参数化），存在同一功能重复多份、断言只到提示文案的问题。

本次重构做了三件事：

1. **去重**：同一功能只保留一份参数化版本，删掉历史迭代残留，用例数与业务场景一一对应；
2. **加了一层业务流**：用例只描述业务意图，跨页面的跳转与中间态交给 `flows/`；
3. **加强断言**：从「断言提示文案」升级为「断言业务数据落库」（申请记录表首行）。

### 分层

```
scripts（用例）  →  flows（业务流）  →  pages（页面对象）  →  base（原子操作）
```

新增 `flows/borrow_flow.py`，把「登录 → 切换借款账户 → 申请额度 → 校验申请记录」
串成一次业务调用，用例只描述业务意图，不再关心中间跳了几个页面。

### 基础设施

| fixture | 作用 |
|---|---|
| `pw` | session 级 Playwright 实例（同一线程不能同时存在两个） |
| `env_check` | 启动前探测被测环境，不可用直接 skip 并说明原因，不再干等 30 秒超时 |
| `auth_state` | 只登录一次，保存 storage_state，后续用例复用登录态 |
| `borrow_page` | 带登录态的页面，每条用例独立浏览器，用完即关 |

用例失败时自动截图并挂到 Allure 报告（`pytest_runtest_makereport` 钩子），不用人肉复现。

### 用例分级

| marker | 含义 |
|---|---|
| `smoke` | 冒烟，核心链路 |
| `flow` | 业务链路，跨页面并断言业务数据 |
| `regression` | 全量回归 |
| `defect` | 已知缺陷回归，不在流水线执行 |

### 测试过程中确认的系统行为（写用例必须知道）

| 现象 | 对用例设计的影响 |
|---|---|
| 申请记录表**固定只显示最近 5 条**，新记录挤掉最旧的 | 不能断言「记录数 +1」，只能断言「首行是本次提交」 |
| 「详细说明」列会**截断超长文本**（显示为 `正向110923...`） | 不能等值比较，需按可见前缀匹配 |
| 记录表是 **Angular 异步渲染** | 页面刚加载就取行数会得到 0，必须先等行渲染出来 |
| 提交成功后状态为「待审核」、通过金额为 0 | 断言要按待审核口径，不能假设额度立即到账 |
| 注册失败提示浮层**只显示约 0.8 秒** | 固定 sleep 去抓必然时好时坏，需快速轮询 + 接口返回兜底 |
| 后台审核弹窗的 iframe 名字**每次递增**（xubox_iframe1/2/3…） | 不能按固定名字找弹窗，只能按 URL 含 `/loan/amount/verify` 识别 |
| 后台「审核」按钮要求**先勾选记录**，且单选框是 `display:none` | 未勾选时点了毫无反应；点行才能选中 |
| 后台父级菜单是**点击切换**，重复点会把子菜单收起 | 点子菜单前要先判断其是否已可见 |
| 8081 与 8082 属同一域名不同端口，**cookie 不区分端口** | 前后台必须用独立浏览器 context，否则会话互相覆盖、后台登录被弹回 |
| 同一审核状态，后台列表显示「通过」，前台记录表显示**「审核通过」** | 两端断言文案要分别写，不能复用同一个期望值 |
| 开户页输入框**只有 name 没有 id**（`input[name=card_id]`） | 用 `#card_id` 会找不到元素 |
| 「立即开通」是**弹出新窗口**打开第三方托管平台 | 必须用 `expect_popup` 接住，不能等页面跳转 |
| 后台审核**偶发「提交了但没生效」**（弹窗关闭、列表刷新，记录仍是待审核） | 不能假设点一次就一定成功：提交后要回列表复查，未生效则重试 |

## 业务覆盖扩展（2026-11 第二轮）

在业务流层之上，把 Selenium 版脚本覆盖的业务全部用 Playwright 重做了一遍，
并补上 Selenium 版没有的跨端闭环。新增页面对象：

| 文件 | 对应页面 |
|---|---|
| `pages/page_register.py` | 前台注册 `/common/member/reg` |
| `pages/page_open_account.py` | 开通资金托管 `/trust/public/reg`（含跳第三方窗口） |
| `pages/page_back_login.py` | 后台登录 `:8082` |
| `pages/page_back_credit_review.py` | 后台额度审核 / 额度申请记录（含双层 iframe） |

新增业务流：

| 文件 | 覆盖的业务 |
|---|---|
| `flows/account_flow.py` | 注册 → 开通托管（自带手机号/身份证造数） |
| `flows/review_flow.py` | 后台登录 → 审核通过 → 回记录页核对 |

新增基础设施 fixture：`fresh_context` / `front_page` / `back_page`。
其中 `back_page` 刻意使用**独立 context**，原因见上表最后几条。

## 环境准备

```bash
pip install -r requirements.txt
playwright install chromium
```

## 运行测试

```bash
# 串行运行全部用例（12 条，无头，实测 3 分 13 秒）
pytest

# 并行运行（4 进程，实测 1 分 58 秒，较串行快约 39%）
pytest -n 4

# 失败重试（UI 自动化偶发抖动治理，只对超时类失败重试 1 次）
pytest --reruns 1 --reruns-delay 2 --only-rerun TimeoutError

# 只跑业务链路用例（借款链路）
pytest scripts/test_borrow_flow.py -v

# 端到端闭环（注册 → 开户 → 申请 → 后台审核 → 前台核对，约 50 秒）
pytest scripts/test_e2e_loan.py -v

# 只跑后台相关（登录 + 审核）
pytest scripts/test_back_login.py scripts/test_credit_review.py -v

# 只跑冒烟用例（核心链路）
pytest -m smoke

# 只跑业务链路标记
pytest -m flow

# 生成报告并查看
pytest --alluredir=report --clean-alluredir
allure serve report
```

### 并行与重试说明

| 场景 | 建议参数 | 理由 |
|---|---|---|
| 本地调试 | 不加参数（串行） | 失败原因看得清，不被并行日志打散 |
| 提交前回归 / CI | `-n 4` | 12 条 118 秒，用例涨到上百条时仍是分钟级 |
| 流水线无人值守 | `-n 4 --reruns 1 --reruns-delay 2 --only-rerun TimeoutError` | 只对超时重试，断言失败不重试，避免把真 Bug 掩盖成 flaky |

并行的前提是**用例之间没有共享状态**：登录态 `auth_state` 是内存里的 dict（不是共享文件），
每个用例各自启动独立浏览器 context；注册用例用 Faker 生成随机手机号，
审核用例按记录 ID 定位自己造的数据，所以多进程并发不会互相踩数据。


> **浏览器默认无头运行，不会弹出窗口。** 想看浏览器实际操作过程，
> 把 `config.py` 里的 `HEADLESS` 改成 `False`。
> （注意：本项目是直接使用 Playwright 同步 API，没有装 `pytest-playwright` 插件，
> 所以 `pytest --headed` 这种参数是不生效的，只能通过 `HEADLESS` 开关控制。）

## 生成测试报告

```bash
pytest --alluredir=report --clean-alluredir
allure serve report
```

## 用例覆盖

| 模块 | 场景 | 用例数 |
|------|------|--------|
| 登录（前台） | 登录成功 / 密码错误 / 用户不存在（数据驱动） | 3 |
| 额度申请 | 申请成功落库校验 / 验证码错误不落库 | 2 |
| 用户注册 | 新手机号注册成功 / 已注册手机号被拦截 | 2 |
| 开通资金托管 | 开户成功 + 个人中心开户入口消失 | 1 |
| 后台登录 | 管理员登录成功 / 密码错误被拒 | 2 |
| 后台额度审核 | 审核通过 + 记录状态与通过金额落库 | 1 |
| 端到端闭环 | 注册 → 开户 → 申请 → 审核 → 前台核对 | 1 |

合计 **12 条用例**，每条用例对应一个独立业务场景（无重复），当前全部通过
（`12 passed`，无头模式实测 **4 分 13 秒 / 253.94s**，2026-11-10）。

> 说明：后台审核用例的待审核数据由用例自己造（注册新号 → 开户 → 申请额度），
> 不依赖环境里是否恰好有存量数据，所以可以重复执行。
