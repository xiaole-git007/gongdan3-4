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
    p.wait_for_selector("#wave[data-ready=true]")
    p.screenshot(path="docs/工作台.jpg")
    p.screenshot(path="docs/全页.jpg", full_page=True, quality=93)
    p.locator("#wave").click()
    p.wait_for_function("Math.abs(document.querySelector('audio').currentTime-5)<0.15")
    p.locator("#wave").press("ArrowRight")
    p.wait_for_function("Math.abs(document.querySelector('audio').currentTime-6)<0.15")
    p.locator(".images figure").first.click()
    assert p.locator("#large img").count() == 2
    p.locator("#dismiss").click()
    p.locator("#next").click()
    p.wait_for_selector('.hero h2:text("0125")')
    p.locator("[data-filter=ng]").click()
    p.wait_for_selector(".hero .NG")
    p.locator("[data-filter=conflict]").click()
    p.wait_for_selector('.hero h2:text("0002")')
    assert p.locator(".case").count() >= 2
    p.locator("#search").fill("0125")
    assert p.locator(".case").count() == 1
    p.locator("#search").fill("")
    p.locator("[data-filter=all]").click()
    with p.expect_download() as csv:
        p.locator(".ledger").click()
    assert "运行编号" in Path(csv.value.path()).read_text("utf8")
    print("PASS waveform seek, image comparison, filters, CSV")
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
