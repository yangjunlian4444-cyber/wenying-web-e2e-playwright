# 稳盈理财平台 · UI 自动化测试

基于 `Playwright + PO 模式 + pytest` 的 Web UI 自动化测试框架，覆盖理财平台的登录与额度申请两大核心业务。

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
| 测试框架 | pytest（fixture / 参数化） |
| 报告 | Allure |
| 测试数据 | JSON + Faker 随机数据 |

## 目录结构

```
02_ui_automation_playwright/
├── base/
│   └── page_base.py          基类：12 类通用操作封装
├── pages/                    页面对象层（PO）
│   ├── page_login.py           登录页：输入手机号/密码、点击登录、获取提示
│   └── page_credit.py          额度申请页：切换账号、输入金额/备注/验证码、提交、取结果
├── scripts/                  用例层
│   ├── test_login.py           登录用例（独立编写版）
│   ├── test_login_ex.py        登录用例（参数化版）
│   ├── test_credit.py          额度申请用例（独立编写版）
│   ├── test_credit_ex.py       额度申请用例（fixture 前置登录版）
│   └── test_credit_ex1.py      额度申请用例（完整参数化版）
├── data/                     测试数据
│   ├── login_data.json         登录数据（成功 / 密码错误 / 用户不存在）
│   └── credit_data.json        额度申请数据
├── utils/
│   └── tools.py                日志封装 GetLog、JSON 读取 read_json
├── img/                      用例执行截图
├── report/                   Allure 原始结果
├── config.py                 环境配置（前台/后台地址、测试账号、Faker 数据）
├── conftest.py               fixture：浏览器生命周期、登录前置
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

`test_login_ex.py` / `test_credit_ex1.py` 通过 `@pytest.mark.parametrize` + JSON
实现数据与脚本分离，新增场景只需添加数据，不用改代码。

**6. Playwright 自动等待**

全程不写 `sleep`，依赖 Playwright 的自动等待能力（元素可交互、页面加载完成），
减少因元素未就绪导致的偶发失败。

## 环境准备

```bash
pip install -r requirements.txt
playwright install chromium
```

## 运行测试

```bash
# 运行全部用例
pytest

# 运行单个模块
pytest scripts/test_login.py -v

# 有头模式（可看到浏览器操作过程）
pytest --headed
```

## 生成测试报告

```bash
pytest --alluredir=report --clean-alluredir
allure serve report
```

## 用例覆盖

| 模块 | 场景 | 用例数 |
|------|------|--------|
| 登录 | 登录成功 / 密码错误 / 用户不存在 | 6（含参数化展开） |
| 额度申请 | 申请成功 / 验证码错误 | 6（含参数化展开） |

合计 **12 条用例**，覆盖正向流程与异常分支，当前全部通过。
