"""Run with Playwright and Chromium installed: python tests/mobile.py."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright, expect


def check(browser):
    base = "http://127.0.0.1:8082/"
    phone = browser.new_context(is_mobile=True, has_touch=True, viewport={"width": 360, "height": 780})
    page = phone.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base)
    find = page.locator
    expect(find(".row")).to_have_count(10)
    assert page.evaluate("document.documentElement.scrollWidth") == 360
    page.wait_for_function("navigator.serviceWorker.controller !== null")
    expect(find(".check").first).to_be_hidden()
    find(".amount").first.tap()
    expect(find("#edit")).to_be_visible()
    find("#edit .close").tap()
    find("[data-step='1']").first.tap()
    expect(find(".amount").first).to_have_text("2 кг")
    find("[data-step='-1']").first.tap()
    expect(find('[data-store="9"]')).to_contain_text("Аптека")
    for text, code in [('Свежая морковь','1f955'), ('Молотый кофе','2615'), ('СЫР треугольничком','1f9c0')]:
        find("#entry").fill(text)
        expect(find("#category img")).to_have_attribute("src", f"/food/{code}.svg")
    expect(find("#category")).to_have_attribute("title", "Молочные и яйца")
    find("#entry").press("Enter")
    cheese = find(".row").filter(has_text="треугольничком")
    expect(cheese.locator("img")).to_have_attribute("src", "/food/1f9c0.svg")
    expect(find("#chips button").filter(has_text="треугольничком").locator("img")).to_have_attribute("src", "/food/1f9c0.svg")
    assert page.evaluate("document.documentElement.scrollWidth") == 360
    find("#toast button").tap()
    expect(find("#mode")).to_have_text("Иду в магазин")
    find("#mode").tap()
    page.wait_for_function("!queue.length")
    page.reload()
    expect(find("#mode")).to_have_text("К редактированию")
    expect(find(".check").first).to_be_visible()
    for selector in ("#stores", "#entry", ".quick", "[data-step]"):
        expect(find(selector).first).to_be_hidden()
    find(".name").first.tap()
    expect(find("#progress")).to_contain_text("4 из 10")
    find("#toast button").tap()
    expect(find("#progress")).to_contain_text("3 из 10")
    find("#mode").tap()
    expect(find("#entry")).to_be_visible()
    expect(find("#stores")).to_be_visible()
    find("#mode").tap()
    find("#menu").tap()
    find("#clearAll").tap()
    expect(find(".row")).to_have_count(0)
    expect(find("#entry")).to_be_visible()
    expect(find("#mode")).to_be_hidden()
    find("#toast button").tap()
    expect(find(".row")).to_have_count(10)
    find("#menu").tap()
    find("#clearBought").tap()
    expect(find(".row")).to_have_count(7)
    find("#chips button").filter(has_text="Хлеб").tap()
    expect(find(".row").filter(has_text="Хлеб")).to_contain_text("2 шт")
    find("#entry").fill("Кефир 1,5 л")
    find("#entry").press("Enter")
    kefir = find(".row").filter(has_text="Кефир")
    expect(kefir).to_contain_text("1,5 л")
    kefir.locator(".name").tap()
    expect(find("#group")).to_have_value("1")
    find("#number").fill("2")
    find("#details .primary").tap()
    expect(kefir).to_contain_text("2 л")
    page.wait_for_function("!queue.length")
    second = browser.new_page()
    second.goto(base)
    expect(second.locator(".row").filter(has_text="Кефир")).to_contain_text("2 л")
    find('[data-store="3"]').tap()
    find("#entry").fill("Кефир 1 л")
    find("#entry").press("Enter")
    expect(kefir).to_have_count(2)
    store_card = find(".card").filter(has_text="Пятёрочка")
    expect(store_card).to_contain_text("Кефир")
    store_card.locator(".name").tap()
    expect(find("#store")).to_have_value("3")
    find("#store").select_option("5")
    find("#details .primary").tap()
    expect(find(".card").filter(has_text="Магнит")).to_contain_text("Кефир")
    page.wait_for_function("!queue.length")
    assert page.evaluate("document.documentElement.scrollWidth") == 360
    phone.set_offline(True)
    page.reload()
    find('[data-store="1"]').tap()
    find("#entry").fill("Сок 3 л")
    find("#entry").press("Enter")
    page.reload()
    expect(find("#list")).to_contain_text("Сок")
    phone.set_offline(False)
    expect(second.locator("#list")).to_contain_text("Сок", timeout=12000)
    expect(second.locator(".heading").first).to_contain_text("Строительный магазин")
    second.locator("#menu").click()
    second.locator("#clearAll").click()
    second.locator("#entry").fill("Сыр")
    second.locator("#entry").press("Enter")
    second.locator("#mode").click()
    second.locator(".name").click()
    expect(second.locator("#progress")).to_contain_text("1 из 1")
    second.locator("#mode").click()
    expect(second.locator("#mode")).to_be_hidden()
    expect(second.locator(".done")).to_have_count(1)
    second.wait_for_function("!queue.length")
    expect(find(".row")).to_have_count(1, timeout=12000)
    phone.set_offline(True)
    find("#menu").tap()
    find("#manage").tap()
    find("#newPlace").tap()
    find("#placeName").fill("Киоск")
    find("#placeBadge").select_option("custom")
    find("#customBadge").fill("☕☕")
    find("#placeForm .primary").tap()
    assert not find("#customBadge").evaluate("el=>el.validity.valid")
    find("#customBadge").fill("👩🏽‍🍳")
    find("#placeForm .primary").tap()
    find("#placeList [data-action=up]").last.tap()
    expect(find("#placeList>div").last).to_contain_text("Аптека")
    find("#placeList button").filter(has_text="Киоск").tap()
    expect(find("#customBadge")).to_have_value("👩🏽‍🍳")
    find("#placeName").fill("Кофейня")
    find("#placeForm .primary").tap()
    find("#places .close").tap()
    find("#stores button").filter(has_text="Кофейня").tap()
    find("#entry").fill("Кофе")
    find("#entry").press("Enter")
    page.reload()
    expect(find(".heading").first).to_contain_text("👩🏽‍🍳")
    phone.set_offline(False)
    expect(second.locator(".heading").first).to_contain_text("Кофейня", timeout=12000)
    expect(second.locator(".heading").first).to_contain_text("👩🏽‍🍳")
    find("#menu").tap()
    find("#manage").tap()
    find("#placeList button").filter(has_text="Кофейня").tap()
    page.once("dialog", lambda dialog: dialog.accept())
    find("#deletePlace").tap()
    expect(second.locator(".heading").first).to_contain_text("Без магазина", timeout=12000)
    expect(second.locator(".row").first).to_contain_text("Кофе")
    assert not errors, errors


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.main:app", "--port", "8082", "--no-access-log"],
            cwd=Path(__file__).resolve().parents[1],
            env=dict(os.environ, LIST_DB=f"{tmp}/test.sqlite", EXAMPLES="1"),
            stderr=subprocess.PIPE, text=True)
        try:
            for line in server.stderr:
                if "Uvicorn running" in line:
                    break
            else:
                raise RuntimeError("Test server failed to start")
            check(pw.chromium.launch())
            print("OK")
        finally:
            server.terminate()
            server.wait()
