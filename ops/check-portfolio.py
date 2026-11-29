"""Check the exact static portfolio directory before handing it to a host."""

import argparse
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree


ENTRIES = {"", "aftermarket", "skilltree", "upgrade", "oddly-useful", "worth-it"}
TOP_LEVEL = ENTRIES - {""} | {"assets", "editorial", "_headers", "catalog.json",
                           "index.html", "robots.txt", "sitemap.xml"}
PUBLIC_SUFFIXES = {".html", ".css", ".js", ".json", ".jpg", ".svg", ".woff2", ".txt", ".xml"}
CHECK_ORIGIN = "https://preview.invalid"


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = set()
        self.links = []
        self.canonicals = []
        self.noindex = False
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs.get("href"))
        if tag == "meta" and attrs.get("name") == "robots":
            self.noindex |= "noindex" in attrs.get("content", "").lower()
        self.links.extend(attrs[key] for key in ("href", "src") if attrs.get(key))


def check(root, origin):
    errors = []
    if not (root / "catalog.json").is_file():
        errors.append("Missing catalog.json required by the interactive tools")
    for path in root.rglob("*"):
        relative = path.relative_to(root)
        if (relative.parts[0] not in TOP_LEVEL or path.is_symlink()
                or any(part.startswith(".") for part in relative.parts)
                or path.is_file() and relative.as_posix() != "_headers"
                and path.suffix not in PUBLIC_SUFFIXES):
            errors.append(f"Unexpected release path: {relative.as_posix()}")

    pages = {}
    for path in root.rglob("*.html"):
        relative = path.relative_to(root)
        if path.name != "index.html":
            errors.append(f"Unexpected HTML filename: {relative.as_posix()}")
            continue
        route = "/" + "/".join(relative.parent.parts)
        pages[route if route == "/" else route + "/"] = Page(path)

    for entry in ENTRIES:
        route = f"/{entry}/" if entry else "/"
        if route not in pages:
            errors.append(f"Missing entry route: {route}")

    base = origin or CHECK_ORIGIN
    for route, page in pages.items():
        if origin and (page.canonicals != [origin + route] or page.noindex):
            errors.append(f"Public index metadata disagrees with route: {route}")
        if not origin and (page.canonicals or not page.noindex):
            errors.append(f"Private preview must declare noindex: {route}")
        for link in page.links:
            target = urlsplit(urljoin(base + route, link))
            if target.scheme != "https":
                errors.append(f"Invalid link scheme on {route}: {link}")
                continue
            if target.netloc != urlsplit(base).netloc:
                continue
            target_path = unquote(target.path)
            if ".." in target_path.split("/"):
                errors.append(f"Invalid local path on {route}: {link}")
                continue
            if target_path.endswith("/"):
                target_page = pages.get(target_path)
                if not target_page or target.fragment and unquote(target.fragment) not in target_page.ids:
                    errors.append(f"Missing local page or fragment on {route}: {link}")
            elif not (root / target_path.lstrip("/")).is_file():
                errors.append(f"Missing local asset on {route}: {link}")

    try:
        robots = (root / "robots.txt").read_text(encoding="utf-8")
        headers = (root / "_headers").read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(str(exc))
    else:
        if "default-src 'none'" not in headers or "X-Content-Type-Options: nosniff" not in headers:
            errors.append("Missing required static response headers")
        if origin and f"Sitemap: {origin}/sitemap.xml" not in robots:
            errors.append("robots.txt is missing the public sitemap")
        if not origin and "Disallow: /" not in robots:
            errors.append("Preview robots.txt must block indexing")

    sitemap = root / "sitemap.xml"
    if origin:
        try:
            locations = [node.text for node in ElementTree.parse(sitemap).findall(".//{*}loc")]
            if sorted(locations) != sorted(origin + route for route in pages):
                errors.append("Sitemap entries do not match the released HTML routes")
        except (OSError, ElementTree.ParseError, TypeError):
            errors.append("Missing or invalid sitemap")
    elif sitemap.exists():
        errors.append("A private preview must not contain a sitemap")

    return len(pages), errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--origin", default="", help="Public HTTPS origin used by the build")
    args = parser.parse_args()
    origin = args.origin.rstrip("/")
    url = urlsplit(origin)
    if origin and (url.scheme != "https" or not url.hostname or url.username
                   or url.password or url.path or url.query or url.fragment):
        parser.error("--origin must be an HTTPS origin with no path")
    if not args.directory.is_dir():
        parser.error("build directory does not exist")
    count, errors = check(args.directory, origin)
    if errors:
        parser.exit(1, "\n".join(errors) + "\n")
    print(f"Verified {count} static pages ({'public candidate' if origin else 'private preview'}).")


if __name__ == "__main__":
    main()
