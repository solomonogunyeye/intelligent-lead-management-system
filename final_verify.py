"""Final visual acceptance test."""
import asyncio
from playwright.async_api import async_playwright

async def verify():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()
        
        viewports = [
            {"width": 1920, "height": 1080, "name": "Desktop"},
            {"width": 1366, "height": 768, "name": "Laptop"},
            {"width": 768, "height": 1024, "name": "Tablet"},
            {"width": 390, "height": 844, "name": "Mobile"},
        ]
        
        results = {}
        
        for vp in viewports:
            print(f"\n=== {vp['name']} ({vp['width']}x{vp['height']}) ===")
            await page.set_viewport_size({"width": vp["width"], "height": vp["height"]})
            await page.goto("http://127.0.0.1:8501", wait_until="networkidle")
            await page.wait_for_timeout(2000)
            
            # Screenshot
            await page.screenshot(path=f"final_{vp['name']}.png", full_page=True)
            
            # Check elements
            checks = {}
            
            # 1. LEADLIFT branding
            brand = await page.locator("text=LEADLIFT").count()
            checks["brand"] = brand > 0
            
            # 2. Welcome back
            welcome = await page.locator("text=Welcome back").count()
            checks["welcome"] = welcome > 0
            
            # 3. Supporting text
            supporting = await page.locator("text=Sign in to your LEADLIFT workspace").count()
            checks["supporting"] = supporting > 0
            
            # 4. Username field
            username = await page.locator("input[autocomplete='username']").count()
            checks["username"] = username > 0
            
            # 6. Sign in button
            signin = await page.locator('button[data-testid="stBaseButton-primaryFormSubmit"]').count()
            checks["signin"] = signin > 0
            
            # 7. Security footer
            security = await page.locator("text=Protected local workspace").count()
            checks["security"] = security > 0
            
            # 8. No split screen
            split_screen = await page.locator(".leadlift-signin-split").count()
            checks["no_split_screen"] = split_screen == 0
            
            # 9. No admin footer
            admin_footer = await page.locator("text=First time here").count()
            checks["no_admin_footer"] = admin_footer == 0
            
            # 10. Button position
            signin_btn = page.locator('button[data-testid="stBaseButton-primaryFormSubmit"]')
            if await signin_btn.count() > 0:
                btn_box = await signin_btn.bounding_box()
                if btn_box:
                    checks["btn_visible"] = btn_box["y"] < vp["height"]
                    print(f"  Sign in button Y: {btn_box['y']:.0f} (viewport: {vp['height']})")
            
            # Login card position
            form = page.locator('.stForm')
            if await form.count() > 0:
                form_box = await form.bounding_box()
                if form_box:
                    viewport_center = vp["width"] / 2
                    form_center = form_box["x"] + form_box["width"] / 2
                    centering_error = abs(form_center - viewport_center) / viewport_center * 100
                    checks["centering_error"] = centering_error
                    print(f"  Form center: {form_center:.0f}, Viewport center: {viewport_center:.0f}, Error: {centering_error:.1f}%")
            
            # Screenshot
            await page.screenshot(path=f"final_{vp['name']}.png", full_page=True)
            
            results[vp["name"]] = checks
            for k, v in checks.items():
                status = 'PASS' if v else 'FAIL' if isinstance(v, bool) else f'{v:.1f}%'
                print(f"  {k}: {status}")
        
        # Auth test
        print("\n=== Auth Test ===")
        await page.set_viewport_size({"width": 1920, "height": 1080})
        await page.goto("http://127.0.0.1:8501", wait_until="networkidle")
        await page.wait_for_timeout(2000)
        
        await page.fill("input[autocomplete='username']", "admin")
        await page.fill("input[autocomplete='current-password']", "TestPass123456")
        await page.click('button[data-testid="stBaseButton-primaryFormSubmit"]')
        await page.wait_for_timeout(5000)
        
        content = await page.content()
        auth_success = "Dashboard" in content
        print(f"Auth success: {auth_success}")
        
        await browser.close()
        return results

asyncio.run(verify())
