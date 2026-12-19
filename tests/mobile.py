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
    phone.grant_permissions(["clipboard-read", "clipboard-write"])
    page = phone.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    response = page.goto(base)
    assert "no-store" in response.headers.get("cache-control", "")
    find = page.locator
    expect(find("#home")).to_be_visible()
    expect(find("#homeLists .list-card")).to_have_count(1)
    expect(find("#homeLists")).to_contain_text("Мои покупки")
    expect(find("#homeLists")).to_contain_text("Планирование")
    expect(find("#title")).to_have_text("Списки покупок")
    assert page.url.endswith("#/lists")
    expect(find("header .brand")).to_have_attribute("href", "#/lists")
    expect(find("header #copyLink")).to_be_hidden()
    for path in ("", "app.js", "style.css", "sw.js", "version.js"):
        assert "no-store" in page.request.get(base + path).headers.get("cache-control", ""), path
    assert page.evaluate("document.documentElement.scrollWidth") == 360
    page.wait_for_function("navigator.serviceWorker.controller !== null")
    assert "shopping-1.5.1" in page.evaluate("caches.keys()")

    # Share a list directly from its home card.
    home_hash = find("#homeLists .list-open").get_attribute("data-open")
    assert len(home_hash) == 16
    find("#homeLists .list-share").tap()
    expect(find("#toast")).to_contain_text("Ссылка на список скопирована")
    assert page.evaluate("navigator.clipboard.readText()") == f"{base}#/list/{home_hash}"

    # Open the seeded list from the home card.
    find("#homeLists .list-open").tap()
    page.wait_for_function("location.hash.startsWith('#/list/')")
    list_hash = page.evaluate("location.hash.slice(7)")
    assert list_hash == home_hash
    expect(find("#title")).to_have_text("Мои покупки")
    expect(find("#listStatus")).to_have_text("Планирование")
    expect(find(".row")).to_have_count(10)
    expect(find("header #copyLink")).to_be_visible()
    expect(find('[data-store="10"]')).to_contain_text("Прочее")
    expect(find('[data-store="11"]')).to_contain_text("Ozon")
    expect(find('[data-store="12"]')).to_contain_text("Wildberries")
    expect(find('[data-store="3"]')).to_contain_text("Пятёрочка")
    expect(find('[data-store="9"]')).to_contain_text("Аптека")
    for store, src in [(3, "/pyaterochka.svg"), (5, "/magnit.svg"), (6, "/magnit-cosmetics.svg"), (7, "/kb.svg"), (9, "/pharmacy.svg"), (11, "/ozon.svg"), (12, "/wildberries.svg")]:
        expect(find(f'[data-store="{store}"] img.brand-mark')).to_have_attribute("src", src)
    stores = {s["id"]: s["badge"] for s in page.request.get(base + "api/items").json()["stores"]}
    for store, badge in [(3, "pyaterochka"), (5, "magnit"), (6, "magnitcos"), (7, "kb"), (9, "pharmacy"), (12, "wildberries")]:
        assert stores[store] == badge, stores
    assert page.evaluate("document.documentElement.scrollWidth") == 360

    # Copy a shareable link from the list header, then return to the home page via the brand.
    find("header #copyLink").tap()
    expect(find("#toast")).to_contain_text("Ссылка на список скопирована")
    assert page.evaluate("navigator.clipboard.readText()") == f"{base}#/list/{list_hash}"
    find("header .brand").tap()
    expect(find("#home")).to_be_visible()
    assert page.url.endswith("#/lists")
    find("#homeLists .list-open").tap()
    page.wait_for_function("location.hash.startsWith('#/list/')")
    expect(find("#title")).to_have_text("Мои покупки")

    # About dialog with version.
    find("#menu").tap()
    find("#aboutBtn").tap()
    expect(find("#about")).to_be_visible()
    expect(find("#aboutVersion")).to_have_text("1.5.1")
    expect(find("#about")).to_contain_text("Артём Asian")
    expect(find("#about")).to_contain_text("GNU GPL v3.0")
    expect(find(".about-link")).to_have_attribute("href", "https://github.com/AsianMoscow/5ka-shopping-list")
    assert page.evaluate("document.documentElement.scrollWidth") == 360
    find("#about .close").tap()

    # Notes and places still work inside a list.
    unassigned_card = find(".card").filter(has_text="Без магазина")
    unassigned_card.locator(".note-btn").tap()
    expect(find("#note")).to_be_visible()
    find("#noteText").fill("Проверить наличие")
    find("#noteForm .primary").tap()
    expect(unassigned_card.locator(".note")).to_have_text("Проверить наличие")
    find("#menu").tap()
    find("#manage").tap()
    for label, value in [("Ozon", "ozon"), ("Магнит Косметик", "magnitcos"), ("Wildberries", "wildberries"), ("КБ", "kb"), ("Пятёрочка", "pyaterochka"), ("Аптека", "pharmacy")]:
        find("#placeList button").filter(has_text=label).tap()
        expect(find("#placeBadge")).to_have_value(value)
        expect(find("#customBadgeField")).to_be_hidden()
        find("#place .close").tap()
    find("#newPlace").tap()
    find("#placeName").fill("Кофейня")
    find("#placeBadge").select_option("custom")
    find("#customBadge").fill("☕☕")
    find("#placeForm .primary").tap()
    assert not find("#customBadge").evaluate("el=>el.validity.valid")
    find("#customBadge").fill("👩🏽‍🍳")
    find("#placeForm .primary").tap()
    find("#places .close").tap()
    find("#stores button").filter(has_text="Кофейня").tap()
    find("#entry").fill("Кофе")
    find("#entry").press("Enter")
    coffee_card = find(".card").filter(has_text="Кофейня")
    expect(coffee_card).to_contain_text("Кофе")
    coffee_card.locator(".note-btn").tap()
    find("#noteText").fill("Проверить акции")
    find("#noteForm .primary").tap()
    expect(coffee_card.locator(".note")).to_have_text("Проверить акции")

    # Edit quantities, chips, parsing and category hints.
    find('[data-store="0"]').tap()
    expect(find(".check").first).to_be_hidden()
    base_card = find(".card").filter(has_text="Без магазина")
    base_card.locator(".amount").first.tap()
    expect(find("#edit")).to_be_visible()
    find("#edit .close").tap()
    base_card.locator("[data-step='1']").first.tap()
    expect(base_card.locator(".amount").first).to_have_text("2 кг")
    base_card.locator("[data-step='-1']").first.tap()
    for text, code in [('Свежая морковь','1f955'), ('Молотый кофе','2615'), ('СЫР треугольничком','1f9c0')]:
        find("#entry").fill(text)
        expect(find("#category img")).to_have_attribute("src", f"/food/{code}.svg")
    find("#entry").press("Enter")
    cheese = find(".row").filter(has_text="треугольничком")
    expect(cheese.locator("img")).to_have_attribute("src", "/food/1f9c0.svg")
    find("#toast button").tap()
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

    # Shared status: planning -> shopping -> planning.
    find("#mode").tap()
    expect(find("#listStatus")).to_have_text("Покупка")
    expect(find("body")).to_have_class("shopping")
    page.wait_for_function("!queue.length")
    page.reload()
    expect(find("#listStatus")).to_have_text("Покупка")
    expect(find("#mode")).to_have_text("К редактированию")
    for selector in ("#stores", "#entry", ".quick", "[data-step]"):
        expect(find(selector).first).to_be_hidden()
    find(".name").filter(has_text="Сыр").tap()
    expect(find(".row").filter(has_text="Сыр")).to_have_class("row done")
    expect(find("#mode")).to_be_visible()

    # Second device opens the same list by direct link and sees the shopping state.
    second = browser.new_page()
    second.goto(f"{base}#/list/{list_hash}")
    expect(second.locator("#title")).to_have_text("Мои покупки")
    expect(second.locator("#listStatus")).to_have_text("Покупка")
    expect(second.locator(".row").filter(has_text="Кефир")).to_contain_text("2 л")
    second.locator("#mode").click()
    expect(second.locator("#listStatus")).to_have_text("Планирование")
    expect(page.locator("#listStatus")).to_have_text("Планирование", timeout=12000)
    find("#mode").tap()  # shopping again for the finish scenario
    page.wait_for_function("!queue.length")
    expect(second.locator("#listStatus")).to_have_text("Покупка", timeout=12000)
    second.locator("#menu").click()
    second.locator("#allListsBtn").click()
    expect(second.locator("#home")).to_be_visible()
    assert second.url.endswith("#/lists")
    expect(second.locator("#homeLists")).to_contain_text("Покупка")
    expect(second.locator("#homeLists")).to_contain_text("Мои покупки")
    second.locator("#homeLists .list-open").filter(has_text="Мои покупки").click()
    expect(second.locator("#title")).to_have_text("Мои покупки")

    # Finish the list: it stays available as read-only history with a snapshot of places.
    page.wait_for_function("!queue.length")
    find("#menu").tap()
    find("#finishBtn").tap()
    expect(find("#finishTrip")).to_be_visible()
    expect(find("#finishText")).to_contain_text("перейдёт в статус «Завершён»")
    find("#confirmFinish").tap()
    expect(find("#listStatus")).to_have_text("Завершён")
    expect(find("#doneBar")).to_be_visible()
    expect(find("#copyLink")).to_be_visible()
    expect(find("#entry")).to_be_hidden()
    expect(find("#mode")).to_be_hidden()
    expect(find(".row")).to_have_count(0)
    expect(find(".trip-group").filter(has_text="Кофейня")).to_contain_text("Кофе")
    expect(find(".trip-group").filter(has_text="Кофейня").locator(".note")).to_have_text("Проверить акции")
    expect(find(".trip-group").filter(has_text="Кофейня")).to_contain_text("👩🏽‍🍳")
    expect(find("#repeatTrip")).to_be_visible()
    page.wait_for_function("!queue.length")
    expect(second.locator("#listStatus")).to_have_text("Завершён", timeout=12000)
    expect(second.locator("#doneBar")).to_be_visible()

    # Deleting a place must not change a completed list snapshot.
    find("#menu").tap()
    find("#manage").tap()
    find("#placeList button").filter(has_text="Кофейня").tap()
    page.once("dialog", lambda dialog: dialog.accept())
    find("#deletePlace").tap()
    find("#places .close").tap()
    expect(find(".trip-group").filter(has_text="Кофейня")).to_contain_text("Кофе")
    expect(find(".trip-group").filter(has_text="Кофейня")).to_contain_text("👩🏽‍🍳")

    # Repeat creates a new planning list without bought marks and restores notes.
    find("#repeatTrip").tap()
    page.wait_for_function("location.hash.startsWith('#/list/')")
    page.wait_for_function(f"location.hash !== '#/list/{list_hash}'")
    repeat_hash = page.evaluate("location.hash.slice(7)")
    assert repeat_hash != list_hash
    expect(find("#title")).to_contain_text("Повтор: Мои покупки")
    expect(find("#listStatus")).to_have_text("Планирование")
    expect(find("#doneBar")).to_be_hidden()
    expect(find("#entry")).to_be_visible()
    expect(find(".row").filter(has_text="Кофе")).to_contain_text("1 шт")
    # place was deleted, so repeated items fall back to «Без магазина» and keep the note there
    expect(find(".card").filter(has_text="Без магазина").locator(".note")).to_have_text("Проверить акции")
    page.wait_for_function("!queue.length")
    second.goto(f"{base}#/list/{repeat_hash}")
    expect(second.locator("#title")).to_have_text("Повтор: Мои покупки")
    expect(second.locator(".row")).to_have_count(find(".row").count())

    # All lists are on the home page; create and rename a list for another person.
    find("#menu").tap()
    find("#allListsBtn").tap()
    expect(find("#home")).to_be_visible()
    expect(find("#homeLists .list-card")).to_have_count(2)
    cards = find("#homeLists")
    expect(cards).to_contain_text("Завершён")
    expect(cards).to_contain_text("Планирование")
    expect(cards).to_contain_text("Мои покупки")
    find("#newList").tap()
    expect(find("#listDialog")).to_be_visible()
    find("#listTitle").fill("Дача")
    find("#listForm .primary").tap()
    page.wait_for_function("location.hash.startsWith('#/list/')")
    dacha_hash = page.evaluate("location.hash.slice(7)")
    assert dacha_hash not in (list_hash, repeat_hash)
    expect(find("#title")).to_have_text("Дача")
    expect(find("#listStatus")).to_have_text("Планирование")
    expect(find("#mode")).to_be_hidden()
    find("#menu").tap()
    find("#renameListBtn").tap()
    find("#listTitle").fill("Дача на выходные")
    find("#listForm .primary").tap()
    expect(find("#title")).to_have_text("Дача на выходные")
    page.wait_for_function("!queue.length")

    # Another device opens the new list by link, sees it, adds an item and goes shopping.
    second.goto(f"{base}#/list/{dacha_hash}")
    expect(second.locator("#title")).to_have_text("Дача на выходные")
    expect(second.locator(".row")).to_have_count(0)
    second.locator('[data-store="12"]').click()
    second.locator("#entry").fill("Сок 3 л")
    second.locator("#entry").press("Enter")
    expect(second.locator(".row").filter(has_text="Сок")).to_contain_text("3 л")
    expect(second.locator(".card").filter(has_text="Wildberries").locator(".badge img.brand-mark")).to_have_attribute("src", "/wildberries.svg")
    second.locator("#entry").fill("Яблоки 2 кг")
    second.locator("#entry").press("Enter")
    second.locator("#mode").click()
    expect(second.locator("#listStatus")).to_have_text("Покупка")
    expect(page.locator("#listStatus")).to_have_text("Покупка", timeout=12000)
    expect(find(".row").filter(has_text="Сок")).to_contain_text("3 л")
    find("#mode").tap()
    expect(find("#listStatus")).to_have_text("Планирование")
    page.wait_for_function("!queue.length")

    # Offline reload and queue for a separate list.
    phone.set_offline(True)
    page.reload()
    expect(find("#title")).to_have_text("Дача на выходные")
    find("#entry").fill("Печенье 2 уп")
    find("#entry").press("Enter")
    page.reload()
    expect(find(".row").filter(has_text="Печенье")).to_contain_text("2 уп")
    phone.set_offline(False)
    expect(second.locator(".row").filter(has_text="Печенье")).to_contain_text("2 уп", timeout=12000)
    assert page.evaluate("document.documentElement.scrollWidth") == 360

    # Share text still works.
    find("#share").tap()
    expect(find("#toast")).to_contain_text("Список скопирован")

    # Delete the current list and return to the home page with all lists.
    page.wait_for_function("!queue.length")
    page.once("dialog", lambda dialog: dialog.accept())
    find("#menu").tap()
    find("#deleteListBtn").tap()
    expect(find("#home")).to_be_visible()
    assert page.url.endswith("#/lists")
    expect(find("#homeLists .list-card")).to_have_count(2)
    expect(find("#homeLists")).not_to_contain_text("Дача на выходные")
    page.wait_for_function("!queue.length")
    expect(second.locator("#home")).to_be_visible(timeout=12000)
    expect(second.locator("#homeLists .list-card")).to_have_count(2)
    expect(second.locator("#homeLists")).not_to_contain_text("Дача на выходные")

    # Delete the remaining lists one by one; the empty home offers to create the first one.
    for _ in range(2):
        page.wait_for_function("!queue.length")
        find("#homeLists .list-open").first.tap()
        page.wait_for_function("location.hash.startsWith('#/list/')")
        page.wait_for_function("!queue.length")
        page.once("dialog", lambda dialog: dialog.accept())
        find("#menu").tap()
        find("#deleteListBtn").tap()
        expect(find("#home")).to_be_visible()
        page.wait_for_function("!queue.length")
    expect(find("#homeLists .empty")).to_be_visible()
    expect(find("#title")).to_have_text("Списки покупок")
    expect(find("#newList")).to_be_visible()
    expect(find("header #copyLink")).to_be_hidden()
    find("#newList").tap()
    expect(find("#listDialog")).to_be_visible()
    find("#cancelList").tap()
    expect(find("#home")).to_be_visible()

    # Catalog import via API (as the browser collector does), CORS and local images.
    tiny_png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    image_data = "data:image/png;base64," + tiny_png
    preflight = page.request.fetch(base + "api/catalog/import", method="OPTIONS", headers={
        "Origin": "https://5ka.ru",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type",
    })
    assert preflight.status == 204
    assert preflight.headers.get("access-control-allow-origin") == "https://5ka.ru"
    first = page.request.post(base + "api/catalog/import", headers={"Origin": "https://5ka.ru"}, data={
        "sync": "test-sync-01", "reset": True, "complete": False,
        "products": [{"id": "cat-1", "name": "Молоко Тестовое 1 л", "category": "Молочные продукты", "image_data": image_data}],
    })
    assert first.ok and first.json()["staged"] == 1
    final = page.request.post(base + "api/catalog/import", data={
        "sync": "test-sync-01", "reset": False, "complete": True,
        "products": [{"id": "cat-2", "name": "Хлеб Тестовый 400 г", "category": "Хлеб", "image_data": image_data}],
    })
    assert final.ok
    catalog = page.request.get(base + "api/catalog").json()
    assert catalog["total"] == 2 and sorted(catalog["categories"]) == ["Молочные продукты", "Хлеб"]
    found = page.request.get(base + "api/catalog?q=молоко").json()
    assert len(found["products"]) == 1 and found["products"][0]["name"] == "Молоко Тестовое 1 л"
    image_path = found["products"][0]["image"]
    assert image_path.startswith("/catalog-img/")
    image_response = page.request.get(base + image_path.lstrip("/"))
    assert image_response.status == 200 and "immutable" in image_response.headers.get("cache-control", "")

    # Create a list and add products from the catalog dialog.
    find("#newList").tap()
    find("#listTitle").fill("Каталог")
    find("#listForm .primary").tap()
    page.wait_for_function("location.hash.startsWith('#/list/')")
    expect(find("#catalogBtn")).to_be_visible()
    find("#catalogBtn").tap()
    expect(find("#catalogDialog")).to_be_visible()
    expect(find("#catalogList .catalog-item")).to_have_count(2)
    expect(find("#catalogList .catalog-item").filter(has_text="Молоко Тестовое").locator("img")).to_have_attribute("src", image_path)
    find("#catalogSearch").fill("молоко")
    expect(find("#catalogList .catalog-item")).to_have_count(1)
    expect(find("#catalogList")).to_contain_text("Молоко Тестовое")
    find("#catalogSearch").fill("")
    expect(find("#catalogList .catalog-item")).to_have_count(2)
    find("#catalogCats button").filter(has_text="Хлеб").tap()
    expect(find("#catalogList .catalog-item")).to_have_count(1)
    find("#catalogList .catalog-item").tap()
    expect(find("#catalogNotice")).to_contain_text("Добавлено: Хлеб Тестовый")
    find("#catalogCats button").filter(has_text="Молочные продукты").tap()
    find("#catalogList .catalog-item").tap()
    expect(find("#catalogNotice")).to_contain_text("Добавлено: Молоко Тестовое")
    find("#catalogDialog .close").tap()
    expect(find("#catalogDialog")).to_be_hidden()
    milk_row = find(".row").filter(has_text="Молоко Тестовое")
    expect(milk_row).to_contain_text("1 л")
    expect(milk_row.locator("img.product-photo")).to_have_attribute("src", image_path)
    bread_row = find(".row").filter(has_text="Хлеб Тестовый")
    expect(bread_row).to_contain_text("400 г")
    assert page.evaluate("document.documentElement.scrollWidth") == 360
    find(".row").filter(has_text="Молоко Тестовое").locator(".name").tap()
    expect(find("#edit")).to_be_visible()
    find("#edit .close").tap()
    page.wait_for_function("!queue.length")
    milk = [i for i in page.request.get(base + "api/items").json()["lists"] if i["title"] == "Каталог"][0]["items"]
    assert any(i["name"] == "Молоко Тестовое" and i["image"] == image_path for i in milk), milk

    # Catalog import dialog copies the collector with the app origin baked in.
    find("#catalogBtn").tap()
    find("#catalogImportBtn").tap()
    expect(find("#catalogImport")).to_be_visible()
    expect(find("#catalogImportStatus")).to_contain_text("В каталоге 2 товаров")
    find("#copyCollector").tap()
    expect(find("#catalogImportStatus")).to_contain_text("Код сборщика скопирован")
    collector = page.evaluate("navigator.clipboard.readText()")
    assert base.rstrip("/") in collector and "__APP_ORIGIN__" not in collector
    find("#checkCatalog").tap()
    expect(find("#catalogImportStatus")).to_contain_text("В каталоге 2 товаров")
    find("#catalogImport .close").tap()

    # Photos remain in completed and repeated lists and work offline.
    find("#menu").tap()
    find("#finishBtn").tap()
    find("#confirmFinish").tap()
    expect(find("#doneBar")).to_be_visible()
    expect(find(".trip-item").filter(has_text="Молоко Тестовое").locator("img.product-photo")).to_have_attribute("src", image_path)
    find("#repeatTrip").tap()
    page.wait_for_function("location.hash.startsWith('#/list/')")
    expect(find(".row").filter(has_text="Молоко Тестовое").locator("img.product-photo")).to_have_attribute("src", image_path)
    page.wait_for_function("!queue.length")
    phone.set_offline(True)
    page.reload()
    expect(find(".row").filter(has_text="Молоко Тестовое").locator("img.product-photo")).to_be_visible()
    phone.set_offline(False)
    assert page.evaluate("document.documentElement.scrollWidth") == 360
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
