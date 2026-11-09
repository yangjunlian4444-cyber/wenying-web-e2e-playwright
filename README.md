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
│   ├── test_credit_boundary.py 金额边界值用例：等价类 + 边界值，含 3 条已确认缺陷
│   ├── test_register.py        注册用例：成功 / 已注册被拦截
│   ├── test_open_account.py    开通托管用例
│   ├── test_back_login.py      后台登录用例：成功 / 密码错误
│   ├── test_credit_review.py   后台审核用例：审核通过并核对记录
│   └── test_e2e_loan.py        端到端闭环：注册到审核通过，前台核对
├── data/                     测试数据
│   └── login_data.json         登录数据（成功 / 密码错误 / 用户不存在）
├── utils/
│   └── tools.py                日志封装 GetLog、JSON 读取 read_json
├── docs/
│   ├── 缺陷报告.md              3 个已确认缺陷的完整缺陷单
│   └── images/                 缺陷复现截图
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
# 串行运行全部用例（18 条，无头，实测 4 分 16 秒）
pytest

# 并行运行（2 进程 + 分组，实测 15 passed + 3 xfailed / 147 秒）
pytest -n 2 --dist loadgroup

# 失败重试（UI 自动化偶发抖动治理，只对超时类失败重试 1 次）
pytest --reruns 1 --reruns-delay 2 --only-rerun TimeoutError

# 排掉已确认缺陷，只看功能是否正常（流水线用）
pytest -m "not defect"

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
| 提交前回归 / CI | `-n 2 --dist loadgroup` | 18 条 147 秒；用例涨到上百条时仍是分钟级 |
| 流水线无人值守 | `-n 2 --dist loadgroup --reruns 1 --reruns-delay 2 --only-rerun TimeoutError` | 只对超时重试，断言失败不重试，避免把真 Bug 掩盖成 flaky |

**为什么是 `-n 2` 而不是 `-n 4`**：这台被测环境是单机公网服务，实测 `-n 4` 时
4 个 Chromium 同时启动会把服务端压到响应变慢，后台审核用例（要连开三层 iframe）
出现「提交了但状态没变」，重试 2 次仍失败。降到 `-n 2` 后 18 条稳定全绿。
**并行度应按被测环境的承载能力定，不是越大越好**——这是实测结论，不是拍脑袋。

**为什么加 `--dist loadgroup`**：注册、开户、端到端这三类用例共享资源
（短信验证码、手机号唯一性、后台待审核队列），并发执行会互相抢资源导致误报。
给它们打了 `@pytest.mark.xdist_group("signup")`，同组内串行、组间并行。

并行的前提是**用例之间没有共享状态**：登录态 `auth_state` 是内存里的 dict（不是共享文件），
每个用例各自启动独立浏览器 context；注册用例用 Faker 生成随机手机号；
审核用例按记录 ID 定位自己造的数据。

> 踩坑记录：原来额度申请用例是断言「记录表首行是本次提交」，串行时一直对，
> 并行后频繁误报——因为记录表只显示最近 5 条，别的进程一提交就把首行挤掉。
> 已改为按唯一备注定位（`find_record`）。**位置断言在并发下必然不可靠。**


> **浏览器默认无头运行，不会弹出窗口。** 想看浏览器实际操作过程，
> 把 `config.py` 里的 `HEADLESS` 改成 `False`。
> （注意：本项目是直接使用 Playwright 同步 API，没有装 `pytest-playwright` 插件，
> 所以 `pytest --headed` 这种参数是不生效的，只能通过 `HEADLESS` 开关控制。）

## 生成测试报告

```bash
pytest --alluredir=report --clean-alluredir
allure serve report
```

## 持续集成（Jenkins）

`Jenkinsfile` 是 Declarative Pipeline，按「先探活、再执行、失败也留证据」的顺序编排：

| Stage | 做什么 | 为什么这么设计 |
|---|---|---|
| 环境检查 | 校验 Python 版本与 playwright / pytest / xdist 依赖 | 依赖缺失时尽早失败，别等到跑用例才报 ImportError |
| 被测环境探活 | `curl` 探测 8081，不可达直接终止构建 | 被测服务挂了还跑，会得到一堆无意义的超时失败 |
| 执行自动化用例 | 按 `SUITE` 参数选 marker，`-n 2 --dist loadgroup`，只对 TimeoutError 重试 1 次 | 并行度按环境承载力定；重试限定超时，不掩盖真 Bug |
| 归档报告 | 生成 Allure HTML 并归档 `report_ci/`，构建失败也执行 | 失败现场（截图 + 调用日志）是排查的唯一依据 |

构建参数：

| 参数 | 默认值 | 说明 |
|---|---|---|
| `SUITE` | `all` | `smoke` 只跑冒烟（3 分钟内）、`flow` 只跑业务链路、`all` 全量 |
| `WORKERS` | `2` | 并行进程数；这台环境实测 2 最稳，4 会压垮服务 |
| `EXCLUDE_DEFECT` | `true` | 排除 3 条已确认缺陷用例，避免已知问题卡住构建 |

接入步骤：

1. 启动 Jenkins（Windows 服务方式，端口 8099）；
2. 新建 **Pipeline** 任务 → Pipeline script from SCM → 填本仓库地址 → Script Path 填 `Jenkinsfile`；
3. 确保节点上 `D:\python\python.exe` 与 allure 命令行可用（路径在 `Jenkinsfile` 的 `environment` 段，
   换机器改这两行即可）；
4. 构建后在任务页看「Allure 测试报告」（需 HTML Publisher 插件；未安装时构建标记为 UNSTABLE，不会失败）。

## 用例覆盖

| 模块 | 场景 | 用例数 |
|------|------|--------|
| 登录（前台） | 登录成功 / 密码错误 / 用户不存在（数据驱动） | 3 |
| 额度申请 | 申请成功落库校验 / 验证码错误不落库 | 2 |
| 额度申请-金额校验 | 边界值 1 元 / 空值 / 非数字 / 0 元 / 负数 / 小数 | 6（3 条为已确认缺陷，xfail） |
| 用户注册 | 新手机号注册成功 / 已注册手机号被拦截 | 2 |
| 开通资金托管 | 开户成功 + 个人中心开户入口消失 | 1 |
| 后台登录 | 管理员登录成功 / 密码错误被拒 | 2 |
| 后台额度审核 | 审核通过 + 记录状态与通过金额落库 | 1 |
| 端到端闭环 | 注册 → 开户 → 申请 → 审核 → 前台核对 | 1 |

合计 **18 条用例**，每条用例对应一个独立业务场景（无重复）。
实测（2026-11-10，无头，同一环境连续跑）：

| 执行方式 | 结果 | 耗时 |
|---|---|---|
| 串行 `pytest` | 15 passed + 3 xfailed | 256.76 秒（4 分 16 秒） |
| 并行 `-n 2 --dist loadgroup` | 15 passed + 3 xfailed | 147.36 秒（2 分 27 秒，快 43%） |

## 已确认缺陷（3 条，用 xfail 标记）

> 完整缺陷单（含复现步骤、期望/实际结果、影响评估、修复建议、复现截图）见
> **[docs/缺陷报告.md](docs/缺陷报告.md)**，截图在 `docs/images/`。

金额校验用例按「等价类 + 边界值」设计时，实测发现 3 个线上问题。这三条用例断言的是**期望行为**，
当前系统不满足，标 `xfail(strict=True)` + `defect`：

| 编号 | 现象 | 影响 |
|---|---|---|
| D1 | 金额填 **0** 可以提交成功并生成待审核记录（金额 0.00） | 业务上应拦截；后台会收到大量无意义申请 |
| D2 | 金额填 **-1000**，输入框静默变成 **1000** 并落库 | 最严重：用户以为申请负数，实际申请了 1000 元，全程无任何提示 |
| D3 | 金额填 **1000.5** 提交后既无提示也不落库 | 静默失败，用户不知道申请没提交上去 |

三个问题的共同根因：`#amount_account` 是 `type=text`、没有 `min/max/step` 约束，
校验全靠前端 JS，而 JS 校验失败时**不抛任何提示**（全程无浮层）。
正确做法应是后端逐项校验金额合法性并返回明确错误码。

> 用 `strict=True` 而不是普通 `xfail`：缺陷修复后这些用例会变成 XPASS，pytest 直接报红，
> 强制开发者摘掉标记，避免"断言了错误行为"长期伪装成通过。
> 流水线里可加 `-m "not defect"` 排除这三条，防止已知缺陷卡住构建。

> 说明：后台审核用例的待审核数据由用例自己造（注册新号 → 开户 → 申请额度），
> 不依赖环境里是否恰好有存量数据，所以可以重复执行。
