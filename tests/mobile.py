"""Run with Playwright and Chromium installed: python tests/mobile.py."""
import base64
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright, expect


def check(browser):
    base = "http://127.0.0.1:8082/"
    phone = browser.new_context(is_mobile=True, has_touch=True, viewport={"width": 360, "height": 780})
    phone.grant_permissions(["clipboard-read", "clipboard-write", "notifications"])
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
    assert "shopping-1.8.0" in page.evaluate("caches.keys()")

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
    find("#chips").dispatch_event("wheel", {"deltaY": 120, "deltaX": 0})
    find("#stores").dispatch_event("wheel", {"deltaY": 120, "deltaX": 0})
    page.wait_for_function("document.getElementById('chips').scrollLeft > 0")
    page.wait_for_function("document.getElementById('stores').scrollLeft > 0")
    expect(find('[data-store="10"]')).to_contain_text("Прочее")
    expect(find('[data-store="11"]')).to_contain_text("Ozon")
    expect(find('[data-store="12"]')).to_contain_text("Wildberries")
    expect(find('[data-store="3"]')).to_contain_text("Пятёрочка")
    expect(find('[data-store="9"]')).to_contain_text("Аптека")
    expect(find('[data-store="13"]')).to_contain_text("Рубль")
    for store, src in [(3, "/pyaterochka.svg"), (5, "/magnit.svg"), (6, "/magnit-cosmetics.svg"), (7, "/kb.svg"), (9, "/pharmacy.svg"), (11, "/ozon.svg"), (12, "/wildberries.svg"), (13, "/ruble.png")]:
        expect(find(f'[data-store="{store}"] img.brand-mark')).to_have_attribute("src", src)
    stores = {s["id"]: s["badge"] for s in page.request.get(base + "api/items").json()["stores"]}
    for store, badge in [(3, "pyaterochka"), (5, "magnit"), (6, "magnitcos"), (7, "kb"), (9, "pharmacy"), (12, "wildberries"), (13, "ruble")]:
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
    expect(find("#aboutVersion")).to_have_text("1.8.0")
    expect(find("#aboutRelease")).to_have_text("21.12.2026, 12:49")
    expect(find("#about")).to_contain_text("Артём Asian")
    expect(find("#about")).to_contain_text("GNU GPL v3.0")
    expect(find(".about-link")).to_have_attribute("href", "https://github.com/AsianMoscow/5ka-shopping-list")
    assert page.evaluate("document.documentElement.scrollWidth") == 360
    find("#about .close").tap()

    # Per-list push notifications toggle with a mocked PushManager.
    page.evaluate("""() => {
      window.__pushEnabled = false
      window.__push = {endpoint:'https://push.example/sub', keys:{p256dh:'test-p256dh',auth:'test-auth'},
        toJSON(){return {endpoint:this.endpoint,keys:this.keys}}}
      PushManager.prototype.getSubscription = async () => window.__pushEnabled ? window.__push : null
      PushManager.prototype.subscribe = async () => { window.__pushEnabled = true; return window.__push }
      Object.defineProperty(Notification, 'permission', {value:'granted', configurable:true})
      Notification.requestPermission = async () => 'granted'
    }""")
    find("#menu").tap()
    expect(find("#notifyBtn")).to_have_text("Включить уведомления")
    find("#notifyBtn").tap()
    expect(find("#toast")).to_contain_text("Уведомления включены")
    status = page.request.get(base + f"api/push/status?list={list_hash}&endpoint=https%3A%2F%2Fpush.example%2Fsub").json()
    assert status["subscribed"] is True
    find("#menu").tap()
    expect(find("#notifyBtn")).to_have_text("Отключить уведомления")
    find("#notifyBtn").tap()
    expect(find("#toast")).to_contain_text("Уведомления отключены")
    status = page.request.get(base + f"api/push/status?list={list_hash}&endpoint=https%3A%2F%2Fpush.example%2Fsub").json()
    assert status["subscribed"] is False

    # Notes and places still work inside a list.
    unassigned_card = find(".card").filter(has_text="Без магазина")
    unassigned_card.locator(".note-btn").tap()
    expect(find("#note")).to_be_visible()
    find("#noteText").fill("Проверить наличие")
    find("#noteForm .primary").tap()
    expect(unassigned_card.locator(".note")).to_have_text("Проверить наличие")
    find("#menu").tap()
    find("#manage").tap()
    for label, value in [("Ozon", "ozon"), ("Магнит Косметик", "magnitcos"), ("Wildberries", "wildberries"), ("КБ", "kb"), ("Пятёрочка", "pyaterochka"), ("Аптека", "pharmacy"), ("Рубль", "ruble")]:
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
    assert re.fullmatch(r"Покупки от \d{2}\.\d{2}\.\d{4}", find("#listTitle").input_value())
    expect(find("#carryItems")).to_be_visible()
    expect(find("#carryItems")).not_to_be_checked()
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
    expect(find("#carryOffer")).to_be_hidden()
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

    # Copy only outstanding items offline, then verify the synced copy.
    find("#mode").tap()
    find(".row").filter(has_text="Яблоки").locator(".name").tap()
    page.wait_for_function("!queue.length")
    phone.set_offline(True)
    find(".brand").tap()
    find("#newList").tap()
    expect(find("#carryLabel")).to_contain_text("Дача на выходные» (2)")
    expect(find("#carryPreview")).not_to_contain_text("Яблоки")
    expect(find("#carryPreview")).to_contain_text("Сок — 3 л")
    find("#carryItems").check()
    find("#listForm .primary").tap()
    expect(find(".row")).to_have_count(2)
    phone.set_offline(False)
    page.wait_for_function("!queue.length", timeout=15000)
    page.reload()
    expect(find(".row")).to_have_count(2)
    assert page.evaluate("current().items.some(i=>i.name==='Сок' && i.store===12 && i.qty===3)")
    page.once("dialog", lambda dialog: dialog.accept())
    find("#menu").tap()
    find("#deleteListBtn").tap()
    page.wait_for_function("!queue.length")
    page.goto(f"{base}#/list/{dacha_hash}")
    expect(find(".row")).to_have_count(3)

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
    expect(find("#carryOffer")).to_be_hidden()
    expect(find("#listDialog")).to_be_visible()
    find("#cancelList").tap()
    expect(find("#home")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth") == 360

    # Web Push delivery: expired endpoint (410) receives the notification and is removed.
    received = []
    class PushOutlet(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            if length:
                self.rfile.read(length)
            received.append(self.path)
            self.send_response(410)
            self.end_headers()
        def log_message(self, *args):
            pass
    outlet = ThreadingHTTPServer(("127.0.0.1", 0), PushOutlet)
    threading.Thread(target=outlet.serve_forever, daemon=True).start()
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        push_list = secrets.token_hex(8)
        headers = {"Content-Type": "application/json"}
        response = page.request.post(base + "api/lists", headers=headers,
            data=json.dumps({"id": secrets.token_hex(12), "action": "create", "list": push_list, "title": "Push-тест"}))
        assert response.ok
        p256dh = base64.urlsafe_b64encode(ec.generate_private_key(ec.SECP256R1()).public_key().public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)).rstrip(b"=").decode()
        auth_key = base64.urlsafe_b64encode(secrets.token_bytes(16)).rstrip(b"=").decode()
        endpoint = f"http://127.0.0.1:{outlet.server_address[1]}/push"
        response = page.request.post(base + "api/push/subscribe", headers=headers,
            data=json.dumps({"list": push_list, "endpoint": endpoint, "p256dh": p256dh, "auth": auth_key}))
        assert response.json() == {"subscribed": True}
        response = page.request.post(base + "api/items", headers=headers, data=json.dumps({
            "id": secrets.token_hex(12), "list": push_list, "action": "add",
            "items": [{"id": secrets.token_hex(12), "name": "Молоко", "qty": 1, "unit": "шт",
                       "category": 1, "bought": False, "store": 0}]}))
        assert response.ok
        deadline = time.time() + 10
        while not received and time.time() < deadline:
            time.sleep(0.05)
        assert received, "push was not delivered"
        subscribed = True
        while subscribed and time.time() < deadline + 5:
            subscribed = page.request.get(base + "api/push/status",
                params={"list": push_list, "endpoint": endpoint}).json()["subscribed"]
            if subscribed:
                time.sleep(0.05)
        assert subscribed is False
    finally:
        outlet.shutdown()
        outlet.server_close()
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
