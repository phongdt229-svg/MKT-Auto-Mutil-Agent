"""Lọc HTML do AI viết: chỉ giữ thẻ an toàn trước khi đăng lên web."""
from html import escape
from html.parser import HTMLParser

ALLOWED = {"p", "h2", "h3", "h4", "ul", "ol", "li", "strong", "em", "b", "i", "a", "blockquote",
           "br", "table", "thead", "tbody", "tr", "th", "td"}
DROP_CONTENT = {"script", "style", "iframe", "object", "noscript", "template"}


class _Cleaner(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.open, self.skip = [], [], 0

    def handle_starttag(self, tag, attrs):
        if tag in DROP_CONTENT:
            self.skip += 1
        if self.skip or tag not in ALLOWED:
            return
        extra = ""
        if tag == "a":
            href = (dict(attrs).get("href") or "").strip()
            if href.lower().startswith(("http://", "https://", "mailto:", "tel:")):
                extra = f' href="{escape(href)}" rel="noopener" target="_blank"'
        self.out.append(f"<{tag}{extra}>")
        if tag != "br":
            self.open.append(tag)

    def handle_endtag(self, tag):
        if tag in DROP_CONTENT:
            self.skip = max(self.skip - 1, 0)
        elif not self.skip and tag in self.open:
            while self.open:
                last = self.open.pop()
                self.out.append(f"</{last}>")
                if last == tag:
                    break

    def handle_data(self, data):
        if not self.skip:
            self.out.append(escape(data, quote=False))


def clean(html):
    parser = _Cleaner()
    parser.feed(html or "")
    parser.close()
    return "".join(parser.out) + "".join(f"</{t}>" for t in reversed(parser.open))
