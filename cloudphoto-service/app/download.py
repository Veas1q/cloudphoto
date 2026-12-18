import ipaddress
import socket
import ssl
from urllib.parse import quote, urljoin, urlsplit

import urllib3


class DownloadError(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


def download(url):
    for _ in range(5):
        try:
            parsed = urlsplit(url)
            host = parsed.hostname
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
            if (not host or parsed.scheme not in ("http", "https") or parsed.username is not None
                    or any(c.isspace() or ord(c) < 32 for c in url) or "\\" in url):
                raise ValueError
            host = host.encode("idna").decode("ascii")
        except (ValueError, UnicodeError) as exc:
            raise DownloadError(400, "Некорректный URL") from exc
        try:
            addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
            ips = [ipaddress.ip_address(entry[4][0]) for entry in addresses]
            if not ips or any(not ip.is_global or ip.is_multicast for ip in ips):
                raise DownloadError(400, "Требуется публичный адрес")
            ip = str(next((i for i in ips if i.version == 4), ips[0]))
            if parsed.scheme == "https":
                pool = urllib3.HTTPSConnectionPool(ip, port, server_hostname=host,
                          assert_hostname=host, ssl_context=ssl.create_default_context())
            else:
                pool = urllib3.HTTPConnectionPool(ip, port)
            path = quote(parsed.path or "/", safe="/%:@!$&'()*+,;=-._~")
            if parsed.query:
                path += "?" + quote(parsed.query, safe="&=+/%?:@,;!$'()*-._~")
            with pool, pool.urlopen("GET", path, headers={"Host": parsed.netloc.encode("idna").decode("ascii"),
                        "Accept-Encoding": "identity"}, redirect=False, retries=False, preload_content=False,
                        timeout=urllib3.Timeout(connect=4, read=10)) as response:
                if response.status in (301, 302, 303, 307, 308) and response.headers.get("Location"):
                    url = urljoin(url, response.headers["Location"])
                    continue
                if response.status != 200:
                    raise DownloadError(502, "Не удалось скачать изображение")
                if response.headers.get("Content-Type", "").split(";")[0].strip().lower() != "image/jpeg":
                    raise DownloadError(415, "Требуется изображение JPEG")
                limit = 20 * 1024 * 1024
                data = response.read(limit + 1, decode_content=False)
                if len(data) > limit:
                    raise DownloadError(400, "Размер изображения превышает 20 МиБ")
                if not data.startswith(b"\xff\xd8\xff"):
                    raise DownloadError(415, "Файл не является JPEG")
                return data
        except (OSError, urllib3.exceptions.HTTPError) as exc:
            raise DownloadError(502, "Не удалось скачать изображение") from exc
    raise DownloadError(502, "Слишком много перенаправлений")
