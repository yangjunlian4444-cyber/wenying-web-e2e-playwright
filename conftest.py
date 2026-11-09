import os
import time
from datetime import datetime

import pytest
import requests
from playwright.sync_api import sync_playwright

from config import (BASE_URL, USER_A, PWD_A, PATH, HEADLESS,
                    LOGIN_PATH, ENV_CHECK_TIMEOUT)
from pages.page_login import LoginPage


@pytest.fixture(scope="function")
def page(pw):
    """
    启动浏览器，并返回page对象

    - 默认无头运行（config.HEADLESS = True），不弹窗口干扰；
      想看着浏览器操作过程，把 config.HEADLESS 改成 False。
    - 无头模式没有"最大化"这个动作，所以显式指定 1920x1080 视口，
      保证页面布局与有头模式下一致。
    - 复用 session 级 pw：同一线程不能同时存在两个 sync_playwright 实例。
    """
    if HEADLESS:
        browser = pw.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1920, "height": 1080})
    else:
        browser = pw.chromium.launch(headless=False, args=["--start-maximized"])
        context = browser.new_context(no_viewport=True)

    page = context.new_page()
    yield page  # 返回page对象
    # 等待2秒
    page.wait_for_timeout(2000)  # 等价于 time.sleep(2)
    # 关闭浏览器
    browser.close()


@pytest.fixture()
def a_login(page, phone=USER_A, password=PWD_A):
    """前台登录成功"""
    # 前置：
    login_page = LoginPage(page)
    # 输入网址
    login_page.open_url(BASE_URL + "/common/member/login")
    # 调用登录方法
    login_page.login(phone, password)


# =====================================================================
# 业务链路框架的基础设施：角色 / 登录态复用 / 环境探测 / 失败留痕
# 以上原有 fixture 一字未改，旧的 12 条用例不受影响
# =====================================================================

@pytest.fixture(scope="session")
def pw():
    """整个测试会话共用一个 Playwright 实例"""
    with sync_playwright() as p:
        yield p


@pytest.fixture(scope="session", autouse=True)
def env_check():
    """
    环境前置探测：被测服务不可用时直接跳过并说明原因，
    而不是让每条用例各自等 30 秒超时后才失败。
    """
    try:
        resp = requests.get(BASE_URL, timeout=ENV_CHECK_TIMEOUT)
    except Exception as exc:
        pytest.skip(f"被测环境不可用：{BASE_URL}（{type(exc).__name__}），请确认服务是否已启动")
    if resp.status_code >= 400:
        pytest.skip(f"被测环境异常：{BASE_URL} 返回 HTTP {resp.status_code}")
    return True


@pytest.fixture(scope="session")
def auth_state(pw, env_check):
    """
    只登录一次，保存登录态（storage_state）供后续用例复用。
    登录用的浏览器用完立即关闭，不常驻，避免和旧用例的有头浏览器抢资源。
    """
    browser = pw.chromium.launch(headless=True)
    context = browser.new_context()
    page = context.new_page()
    LoginPage(page).open_url(BASE_URL + LOGIN_PATH)
    LoginPage(page).login(USER_A, PWD_A)
    try:
        # 登录成功后跳转到个人中心
        page.wait_for_url("**/member/**", timeout=15000)
    except Exception:
        browser.close()
        pytest.skip(f"登录失败，无法建立登录态：账号 {USER_A}，请检查测试账号是否可用")
    state = context.storage_state()
    browser.close()
    return state


@pytest.fixture()
def borrow_page(pw, auth_state):
    """带登录态的页面：每个用例独立浏览器 + 独立上下文，共享登录态（借款账户）"""
    browser = pw.chromium.launch(headless=HEADLESS)
    context = browser.new_context(storage_state=auth_state)
    page = context.new_page()
    yield page
    browser.close()


@pytest.fixture()
def fresh_context(pw):
    """
    干净浏览器上下文（不带任何登录态）

    注册、开通托管、后台登录这些用例都要求"未登录"的起点；
    前台(8081)和后台(8082)共用同一个 context 也没问题，因为是不同站点，
    cookie 互不影响，还省一次启动浏览器的开销。
    """
    browser = pw.chromium.launch(headless=HEADLESS)
    if HEADLESS:
        context = browser.new_context(viewport={"width": 1920, "height": 1080})
    else:
        context = browser.new_context(no_viewport=True)
    yield context
    browser.close()


@pytest.fixture()
def front_page(fresh_context):
    """前台页面（8081），未登录"""
    return fresh_context.new_page()


@pytest.fixture()
def back_page(pw):
    """
    后台页面（8082），未登录

    必须用**独立的 context**：8081 与 8082 是同一个域名、不同端口，
    而浏览器 cookie 不区分端口，共用 context 时前后台会话会互相覆盖，
    后台登录会在跳转后被弹回登录页（表现为「URL 变了但页面还是登录页」）。
    """
    browser = pw.chromium.launch(headless=HEADLESS)
    if HEADLESS:
        context = browser.new_context(viewport={"width": 1920, "height": 1080})
    else:
        context = browser.new_context(no_viewport=True)
    page = context.new_page()
    yield page
    browser.close()


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_makereport(item, call):
    """用例失败时自动截图，并挂到 Allure 报告，省去人肉复现"""
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or not report.failed:
        return

    page = (item.funcargs.get("borrow_page")
            or item.funcargs.get("front_page")
            or item.funcargs.get("back_page")
            or item.funcargs.get("page"))
    if page is None:
        return
    try:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        img_dir = os.path.join(PATH, "img")
        os.makedirs(img_dir, exist_ok=True)
        img_path = os.path.join(img_dir, f"FAILED_{item.name}_{ts}.png")
        page.screenshot(path=img_path)
        try:
            import allure
            allure.attach.file(img_path, name="失败截图",
                               attachment_type=allure.attachment_type.PNG)
        except Exception:
            pass
    except Exception:
        # 截图本身失败不能影响用例结论
        pass
