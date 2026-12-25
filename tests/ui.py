from playwright.sync_api import sync_playwright
from pathlib import Path

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    p = b.new_page(viewport={"width": 1440, "height": 1000})
    p.set_default_timeout(10000)
    errs = []
    p.on("pageerror", lambda ex: errs.append(str(ex)))
    p.goto("http://127.0.0.1:8344/")
    p.wait_for_selector("#fill")
    p.wait_for_function(
        "document.querySelector('audio').duration>0 && Array.from(document.images).every(x=>x.naturalWidth)"
    )
    p.screenshot(path="docs/工作台.jpg")
    with p.expect_download() as dl:
        p.locator("#html").click()
    assert "质量诊断报告" in Path(dl.value.path()).read_text("utf8")
    p.locator("#fill").click()
    assert p.locator("#modal").is_visible()
    p.locator("#close").click()
    with p.expect_popup() as popup:
        p.locator(".ref a").first.click()
    popup.value.wait_for_selector("pre")
    assert "叶轮" in popup.value.locator("pre").inner_text()
    p.get_by_text("证据不足", exact=True).first.click()
    p.wait_for_selector('.hero h2:text("MISSING")')
    p.get_by_text("知识检索", exact=True).click()
    p.locator("#find button").click()
    p.wait_for_selector("#hits .ref")
    p.get_by_text("评测与验收", exact=True).click()
    p.wait_for_selector(".metricgrid")
    p.screenshot(path="docs/评测.jpg")
    p.set_viewport_size({"width": 390, "height": 844})
    p.reload()
    p.wait_for_selector("#fill")
    p.screenshot(path="docs/移动.jpg", full_page=True)
    assert p.evaluate("document.body.scrollWidth<=innerWidth")
    assert not errs, errs
    print(
        "PASS desktop, audio, image, download, review form, citation, missing, RAG, evaluation, mobile"
    )
    b.close()
