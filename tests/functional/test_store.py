"""User workflows in a real browser, against all services and a real database."""
import os

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as expect
from selenium.webdriver.support.ui import WebDriverWait


def card(store, product):
    return store.find_element(By.CSS_SELECTOR, f"[data-product='{product}']")


def stock(store, product):
    return int(card(store, product).find_element(By.CLASS_NAME, "stock").text)


def order(store, product, quantity, customer="Ayesha"):
    form = card(store, product)
    form.find_element(By.NAME, "customer").send_keys(customer)
    box = form.find_element(By.NAME, "quantity")
    box.clear()
    box.send_keys(str(quantity))
    form.find_element(By.TAG_NAME, "button").click()


def visible(store, element_id):
    return WebDriverWait(store, 10).until(
        expect.visibility_of_element_located((By.ID, element_id))).text


def test_catalogue_lists_every_product(store):
    assert len(store.find_elements(By.CLASS_NAME, "card")) == 6
    assert card(store, "USB-C Hub").find_element(By.CLASS_NAME, "price").text.startswith("$34.00")


def test_deployed_version_is_shown(store):
    assert store.find_element(By.ID, "version").text == os.environ["EXPECTED_VERSION"]


def test_customer_can_place_an_order(store):
    before = stock(store, "Wireless Mouse")
    order(store, "Wireless Mouse", 3, "Bilal")
    assert "was placed" in visible(store, "placed")
    newest = store.find_element(By.CSS_SELECTOR, "tbody tr").text
    assert "Bilal" in newest and "Wireless Mouse" in newest and "$58.50" in newest
    store.find_element(By.LINK_TEXT, "Products").click()
    assert stock(store, "Wireless Mouse") == before - 3


def test_order_above_stock_is_refused(store):
    order(store, "Desk Lamp", 2)
    assert visible(store, "error") == "Only 1 left in stock"
    assert stock(store, "Desk Lamp") == 1


def test_last_item_sells_out(store):
    order(store, "Desk Lamp", 1)
    visible(store, "placed")
    store.find_element(By.LINK_TEXT, "Products").click()
    button = card(store, "Desk Lamp").find_element(By.TAG_NAME, "button")
    assert button.text == "Sold out" and not button.is_enabled()


def test_browser_blocks_a_missing_name(store):
    order(store, "Webcam 1080p", 1, customer="")
    assert not store.find_elements(By.ID, "placed")


def test_html_in_a_name_is_shown_as_text(store):
    order(store, "Laptop Stand", 1, "<b>Zara</b>")
    visible(store, "placed")
    assert "<b>Zara</b>" in store.find_element(By.CSS_SELECTOR, "tbody tr").text
