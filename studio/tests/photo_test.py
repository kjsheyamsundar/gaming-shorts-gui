"""Exercise avatar handling with local fixtures and a mocked HTTPS client."""
import sys
from pathlib import Path
from unittest.mock import patch

app = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(app))
import publish


def fetch(url):
    return publish.profile_image({"medium": {"url": url}})


with patch("http.client.HTTPSConnection") as https:
    for url in ("http://yt3.ggpht.com/test", "https://example.org/test",
                "https://yt3.ggpht.com:444/test", "https://user@yt3.ggpht.com/test"):
        assert fetch(url) is None
    https.assert_not_called()

    url = "https://yt3.ggpht.com/test"
    conn = https.return_value
    response = conn.getresponse.return_value.__enter__.return_value
    response.status = 200
    logo = (app / "channel-logo.jpg").read_bytes()
    response.read.return_value = logo
    assert fetch(url) == ("image/jpeg", logo)
    conn.request.assert_called_once_with("GET", "/test", headers={"Accept": "image/jpeg,image/png,image/webp"})
    for invalid in (logo + bytes(1048576), b"<html>", b""):
        response.read.return_value = invalid
        assert fetch(url) is None
    response.status = 302
    response.read.return_value = logo
    assert fetch(url) is None
    conn.request.side_effect = TimeoutError()
    assert fetch(url) is None
print("PASS avatar host, headers, image type, size, redirect and timeout checks")
