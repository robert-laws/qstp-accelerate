"""Bounded, read-only retrieval of public HTML for the content inventory."""
import ipaddress
import re
import socket
import time
from dataclasses import dataclass
from urllib.parse import quote, urljoin, urlsplit

import certifi
import urllib3
from bs4 import BeautifulSoup
from protego import Protego

AGENT = "MizanContentReview"
LIMIT = 5
MAX_BYTES = 2_000_000
MAX_REQUESTS = 14
SKIP = re.compile(r"/(?:log[-_]?out|sign[-_]?out|login|admin|account|checkout|cart|delete|unsubscribe|wp-admin)(?:/|$)|\.(?:pdf|docx?|xlsx?|jpe?g|gif|webp|svg|png|zip|mp[34]|xml|json|css|js|ics)$", re.I)


class Unavailable(ValueError):
    """Only short, safe messages reach the interface."""


@dataclass
class Page:
    url: str
    title: str
    lines: list[str]
    links: list[str]


def public_url(raw):
    raw = raw.strip()
    if (not raw or len(raw) > 1800 or re.search(r"[\\\x00-\x20\x7f]", raw)
            or raw.startswith("/") or "?" in raw.partition("#")[0]):
        raise Unavailable("Use a public website or page without spaces or query parameters.")
    try:
        parts = urlsplit(raw if "://" in raw else "https://" + raw)
        host = (parts.hostname or "").encode("idna").decode("ascii").lower()
        port = parts.port
    except (ValueError, UnicodeError):
        raise Unavailable("Enter a valid public website address.") from None
    if (parts.scheme not in {"https", "http"} or port not in {None, 443}
            or "@" in parts.netloc or "." not in host or len(host)>253
            or not re.fullmatch(r"[a-z]{2,63}|xn--[a-z0-9-]+", host.split(".")[-1])
            or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", s) for s in host.split("."))
            or host.endswith((".local", ".localhost", ".internal", ".home.arpa", ".onion"))):
        raise Unavailable("Enter a public domain name. Only standard HTTPS pages are supported.")
    path = quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~")
    if SKIP.search(path) or re.search(r"%(?:00|0d|0a|2e|2f|5c)|(?:^|/)\.{1,2}(?:/|$)",path,re.I):
        raise Unavailable("Choose a public information page.")
    return "https://" + host + path


def public_ip(host):
    try:
        ips = [ipaddress.ip_address(x[4][0]) for x in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)]
    except (OSError, ValueError):
        raise Unavailable("Could not resolve this domain.") from None
    for ip in ips:
        if (not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback
                or (ip.version == 6 and (ip.ipv4_mapped or ip.sixtofour or ip.teredo
                                          or ip in ipaddress.ip_network("64:ff9b::/96")))):
            raise Unavailable("Only public website addresses are supported.")
    if not ips:
        raise Unavailable("No public address found.")
    return str(min(ips, key=lambda ip:ip.version))


def fetch(url, end, max_size):
    """Pin the resolved address for the socket while verifying TLS against the hostname."""
    parts = urlsplit(url)
    host = parts.hostname
    ip = public_ip(host)
    if time.monotonic() >= end:
        raise Unavailable("Audit time limit reached.")
    pool = urllib3.HTTPSConnectionPool(
        ip, port=443, server_hostname=host, assert_hostname=host, cert_reqs="CERT_REQUIRED",
        ca_certs=certifi.where(), retries=False,
        timeout=urllib3.Timeout(connect=4, read=5, total=max(1, min(9, end-time.monotonic()))))
    try:
        with pool.urlopen("GET", parts.path, redirect=False, retries=False, preload_content=False,
                          headers={"Host":host, "User-Agent":AGENT+"/1.0", "Accept-Encoding":"identity",
                                   "Accept":"text/html, text/plain, application/xhtml+xml"}) as response:
            if response.status != 200:
                return response.status, response.headers, b""
            if response.headers.get("Content-Encoding","identity").lower() != "identity":
                raise Unavailable("Unsupported transfer encoding.")
            data = bytearray()
            while True:
                if time.monotonic() >= end:
                    raise Unavailable("Audit time limit reached.")
                block = response.read1(32768, decode_content=False)
                if not block:
                    break
                data.extend(block)
                if len(data)>max_size:
                    raise Unavailable("Page exceeds the size limit.")
            return 200, response.headers, bytes(data)
    except (urllib3.exceptions.HTTPError, OSError, ValueError) as exc:
        if isinstance(exc, Unavailable):
            raise
        raise Unavailable("HTTPS request failed or timed out.") from None
    finally:
        pool.close()


def same_site(a, b):
    return urlsplit(a).hostname.removeprefix("www.") == urlsplit(b).hostname.removeprefix("www.")


def parse_page(url, body):
    soup = BeautifulSoup(body, "html.parser", from_encoding="utf-8")
    title = soup.title.get_text(" ",strip=True)[:150] if soup.title else urlsplit(url).path
    if re.search(r"just a moment|access denied|verify you are human|establishing a secure connection|attention required", title, re.I):
        raise Unavailable("The site requires a browser check.")
    for node in soup.select('script,style,noscript,template,svg,iframe,form,[hidden],[aria-hidden="true"]'):
        node.decompose()
    links = []
    for a in soup.select('a[href], link[hreflang][href]')[:800]:
        href = a["href"].strip()
        if not href or href.startswith(("#","?")) or a.has_attr("download") or "nofollow" in a.get("rel",[]):
            continue
        try:
            link = public_url(urljoin(url, href))
        except ValueError:
            continue
        if same_site(url,link) and link!=url and link not in links:
            links.append(link)
    if soup.find("meta",attrs={"name":re.compile("^robots$",re.I),"content":re.compile("nofollow|none",re.I)}):
        links=[]
    links.sort(key=lambda u: 0 if re.search(r"/(ar|en)/|contact|fees|hours|visit|tuition|admission|faq|policy|service",u,re.I) else 1)
    for node in soup.select("nav,[role=navigation]"):
        node.decompose()
    root = soup.body or soup
    for node in root.find_all(["p","li","div","tr","h1","h2","h3","h4","br","section","address","footer","article","dt","dd"]):
        node.insert_before("\n")
        node.insert_after("\n")
    lines = []
    seen = set()
    for fragment in root.get_text(" ").splitlines():
        line = " ".join(fragment.split())
        if len(line)<4 or line in seen:
            continue
        seen.add(line)
        for pos in range(0,min(2400,len(line)),480):
            lines.append(line[pos:pos+480])
        if len(lines)>=600:
            break
    if len(" ".join(lines))<30:
        raise Unavailable("No readable HTML content. The page may require JavaScript.")
    return Page(url,title,lines,links[:80])


def crawl(start, limit=LIMIT, progress=None):
    start=public_url(start)
    queue=[start]
    end=time.monotonic()+36
    rules, pages, skipped, visited = {}, [], [], set()
    requests=0
    last=0

    def get(url, size=MAX_BYTES, delay=.35):
        nonlocal requests,last
        wait=max(0, last+delay-time.monotonic())
        if time.monotonic()+wait>=end or requests>=MAX_REQUESTS:
            raise Unavailable("Audit request or time limit reached.")
        time.sleep(wait)
        requests+=1
        try:
            return fetch(url,end,size)
        finally:
            last=time.monotonic()

    def permission(url):
        host=urlsplit(url).hostname
        if host not in rules:
            rule_url="https://"+host+"/robots.txt"
            for _ in range(3):
                status, headers, body=get(rule_url,512_000)
                if status not in (301,302,303,307,308):
                    break
                rule_url=public_url(urljoin(rule_url,headers.get("Location","")))
                if not same_site(start,rule_url):
                    raise Unavailable("Crawl instructions redirect off site.")
            if status not in (200,404,410) or (status==200 and b"<html" in body[:1024].lower()):
                raise Unavailable("The site blocked access or its crawl instructions were unavailable.")
            rules[host]=Protego.parse(body.decode("utf-8-sig","replace"))
        policy=rules[host]
        if not policy.can_fetch(url,AGENT):
            raise Unavailable("The site’s crawl instructions exclude this page.")
        return max(.35,policy.crawl_delay(AGENT) or 0)

    while queue and len(pages)<min(limit,LIMIT) and len(skipped)<7:
        url=queue.pop(0)
        if url in visited:
            continue
        if progress:
            progress(len(pages),url)
        try:
            for _ in range(4):
                if url in visited:
                    raise Unavailable("Page already visited.")
                visited.add(url)
                status,headers,body=get(url,delay=permission(url))
                if status not in (301,302,303,307,308):
                    break
                url=public_url(urljoin(url,headers.get("Location","")))
                if not same_site(start,url):
                    raise Unavailable("Redirect to another website was skipped.")
            if status!=200:
                raise Unavailable(f"Website returned HTTP {status}.")
            if headers.get("Content-Type","").split(";")[0].strip().lower() not in ("text/html","application/xhtml+xml"):
                raise Unavailable("Only HTML pages are supported.")
            page=parse_page(url,body)
            pages.append(page)
            queue.extend(l for l in page.links if l not in visited and l not in queue)
        except Unavailable as exc:
            skipped.append((url,str(exc)))
            if not pages or time.monotonic()>=end or requests>=MAX_REQUESTS:
                break
        except (ValueError, RecursionError, UnicodeError, AssertionError):
            skipped.append((url,"This page could not be processed."))
    return pages,skipped
