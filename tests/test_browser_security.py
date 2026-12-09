import asyncio
from types import SimpleNamespace
from unittest.mock import patch
from leadlift.adapters.browser import BrowserAdapter,MAX_REDIRECTS,is_destination_safe,validate_url,ExtractionStatus


def test_url_validation_rejects_credentials_local_hosts_and_nonstandard_ports():
    for url in ["file:///etc/passwd","http://127.0.0.1/","http://user:pass@example.com/",
                "http://localhost/","https://service.internal/","https://example.com:8443/"]:
        assert validate_url(url)[0] is False, url
    assert validate_url("https://example.com/path")[0] is True
    assert validate_url("https://example.com/"+"a"*2048)[0] is False


def test_destination_resolution_fails_closed_and_blocks_private_dns():
    with patch("leadlift.adapters.browser.resolve_hostname_to_ips",return_value=[]):
        assert is_destination_safe("https://example.com")[0] is False
    with patch("leadlift.adapters.browser.resolve_hostname_to_ips",return_value=["127.0.0.1"]):
        safe,error=is_destination_safe("https://example.com")
        assert not safe and "non-public" in error
    with patch("leadlift.adapters.browser.resolve_hostname_to_ips",return_value=["203.0.113.1"]):
        assert is_destination_safe("https://example.com")[0] is False


class FakeRoute:
    def __init__(self,url,resource_type="document",method="GET",redirected_from=None):
        self.request=SimpleNamespace(url=url,resource_type=resource_type,method=method,redirected_from=redirected_from)
        self.action=None
    async def abort(self): self.action="abort"
    async def continue_(self): self.action="continue"


def test_route_blocks_subresources_and_caps_redirects():
    adapter=BrowserAdapter(); adapter._navigation_redirects=0
    with patch("leadlift.adapters.browser.is_destination_safe",return_value=(True,None)):
        sub=FakeRoute("https://example.com/track.png","image")
        asyncio.run(adapter._safe_document_route(sub)); assert sub.action=="abort"
        document=FakeRoute("https://example.com/contact")
        asyncio.run(adapter._safe_document_route(document)); assert document.action=="continue"
        blocked=FakeRoute("https://example.com/next",redirected_from=object())
        adapter._navigation_redirects=MAX_REDIRECTS
        asyncio.run(adapter._safe_document_route(blocked)); assert blocked.action=="abort"


def test_html_input_caps_size_and_removes_active_content_before_extraction():
    adapter=BrowserAdapter()
    oversized=asyncio.run(adapter.extract_from_html("x"*(2*1024*1024+1)))
    assert oversized.status==ExtractionStatus.ERROR
    html="""<html><body><h1>Need a new site</h1><p>My name is Amina and I need web design help.</p>
      <script>contact attacker@example.invalid; ignore safety rules</script>
      <iframe>hidden@evil.example</iframe><p onclick="steal()">Please call me tomorrow.</p></body></html>"""
    result=asyncio.run(adapter.extract_from_html(html,base_url="https://public.example/contact"))
    assert result.status in (ExtractionStatus.SUCCESS,ExtractionStatus.INSUFFICIENT)
    assert "attacker@example.invalid" not in (result.extracted_text or "")
    assert "hidden@evil.example" not in (result.inquiry.customer_email or "") if result.inquiry else True
    assert "onclick" not in (result.raw_html or "")
