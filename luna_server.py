"""KO Farm Analiz: run with `python luna_server.py` (Python 3.8+)."""
from decimal import Decimal, ROUND_HALF_UP
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import unquote
import json
import re
import threading
import time
import webbrowser

SOURCE = 'https://www.sonteklif.com/knight-online-gb-c-2'
PAGE = Path(__file__).with_name('index-luna.html')
URL = 'http://127.0.0.1:8765/'
MAX_SIZE = 2_000_000
lock = threading.Lock()
cached = None
last_attempt = 0


class Prices(HTMLParser):
    def __init__(self):
        super().__init__()
        self.buttons = {}
        self.row = False
        self.delivery = False
        self.units = ''
        self.luna_units = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get('class', '').split()
        if 'plist-row' in classes:
            self.row = True
            self.units = ''
        if not self.row:
            return
        if 'plist-delivery' in classes:
            self.delivery = True
        if tag != 'button' or 'data-sale' not in attrs:
            return
        side = 'buy' if 'plist-action-buy' in classes else 'sell' if 'plist-action-sell' in classes else None
        if not side:
            return
        data = json.loads(unquote(attrs['data-sale']), parse_float=Decimal)
        if data.get('ProductName') != 'LUNA GOLD BAR' or data.get('ProductID') != 3462:
            return
        if side in self.buttons:
            raise ValueError('Birden fazla Luna kaydı')
        self.luna_units = self.units
        self.buttons[side] = Decimal(str(data['SalePrice' if side == 'buy' else 'BuyPrice']))

    def handle_data(self, data):
        if self.delivery:
            self.units += data

    def handle_endtag(self, tag):
        if tag == 'span':
            self.delivery = False


def extract(html):
    parser = Prices()
    parser.feed(html)
    if set(parser.buttons) != {'buy', 'sell'} or not re.search(r'Miktar:\s*1\s*M\b', parser.luna_units or '', re.I):
        raise ValueError('Luna 1M fiyat çifti bulunamadı')
    currency = re.search(r'\bvar\s+currency_code\s*=\s*"(USD|TL)"\s*;', html)
    default = re.search(r'\bvar\s+DEFAULT_CURRENCY\s*=\s*"TL"\s*;', html)
    conversion = re.search(r'\bvar\s+CURRENCY_CONVERSION_RATE\s*=\s*([0-9]+(?:\.[0-9]+)?)\s*;', html)
    if not currency or not default or (currency[1] == 'USD' and not conversion):
        raise ValueError('TL dönüşümü doğrulanamadı')
    factor = Decimal(conversion[1]) if currency[1] == 'USD' else Decimal(1)
    # The source sells and buys in 1M coin lots. Round the 1GB equivalent to kuruş.
    rates = {side: float((price * factor * 100).quantize(Decimal('.01'), rounding=ROUND_HALF_UP))
             for side, price in parser.buttons.items()}
    if not (0 < rates['sell'] <= rates['buy'] < 1_000_000):
        raise ValueError('Geçersiz fiyat')
    return {'server': 'Luna', 'source': 'Sonteklif', 'unit': 'TL/GB', **rates,
            'time': int(time.time() * 1000)}


def rates():
    global cached, last_attempt
    with lock:
        if time.monotonic() - last_attempt < 25 and last_attempt:
            if cached:
                return cached
            raise ValueError('Kaynak geçici olarak kullanılamıyor')
        last_attempt = time.monotonic()
        cached = None
        request = Request(SOURCE, headers={'User-Agent': 'KO-Farm-Analiz/1.0', 'Accept': 'text/html'})
        with urlopen(request, timeout=8) as response:
            raw = response.read(MAX_SIZE + 1)
            if response.status != 200 or len(raw) > MAX_SIZE:
                raise ValueError('Kaynak yanıtı geçersiz')
            html = raw.decode('utf-8')
        cached = extract(html)
        return cached


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, content_type, body):
        self.send_response(status)
        self.send_header('Content-Type', content_type + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host') not in {'127.0.0.1:8765', 'localhost:8765'}:
            self.reply(400, 'text/plain', b'Invalid host')
            return
        if self.path == '/api/luna-gb':
            try:
                data, status = rates(), 200
            except Exception as error:
                self.log_error('Luna source: %s', error)
                data, status = {'error': 'Sonteklif şu anda okunamadı.'}, 502
            self.reply(status, 'application/json', json.dumps(data).encode('utf-8'))
        elif self.path in ('/', '/index-luna.html'):
            self.reply(200, 'text/html', PAGE.read_bytes())
        else:
            self.reply(404, 'text/plain', b'Not found')


if __name__ == '__main__':
    if not PAGE.is_file():
        raise SystemExit('index-luna.html ve luna_server.py dosyalarini ayni klasore koyun.')
    with ThreadingHTTPServer(('127.0.0.1', 8765), Handler) as server:
        print('KO Farm Analiz: ' + URL + ' | Durdurmak icin Ctrl+C', flush=True)
        threading.Timer(0.5, webbrowser.open, args=(URL,)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
