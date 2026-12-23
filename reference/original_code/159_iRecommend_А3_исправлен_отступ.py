# Копия А.3 из приложения НИР-2. Исправлен только отступ await asyncio.sleep(3).
# Проверено на одной реальной ссылке iRecommend; остальные ограничения описаны в отчете.
# Пути относительные: запускать в отдельной рабочей папке с irecommend_links.txt.

import asyncio
import aiohttp
import random
import os
import re
import time
from bs4 import BeautifulSoup
from collections import defaultdict
# ===== НАСТРОЙКИ =====
IRECOMMEND_SAVE_DIR = "irecommend_reviews"
IRECOMMEND_HTML_DIR = "irecommend_html_fallback"
IRECOMMEND_LINKS_FILE = "irecommend_links.txt"
PROXIES_FILE = "proxies.txt"
MIN_DELAY = 8
MAX_DELAY = 25
MAX_RETRIES = 4
PROXY_COOLDOWN = 60
os.makedirs(IRECOMMEND_SAVE_DIR, exist_ok=True)
os.makedirs(IRECOMMEND_HTML_DIR, exist_ok=True)
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
]
def load_links(path):
    """
    Загружает список ссылок из текстового файла.
    """
    with open(path, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]

def load_proxies(path=PROXIES_FILE):
    """
    Загружает прокси из файла.
    Формат строки: ip:port:login:password.
    Если файл отсутствует, парсер работает без прокси.
    """
    if not os.path.exists(path):
        return []
    proxies = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                ip, port, user, password = line.split(":")
                proxies.append(f"http://{user}:{password}@{ip}:{port}")
            except ValueError:
                print(f"Некорректный прокси: {line}")
    return proxies
class ProxyManager:
    """
    Менеджер прокси, ограничивающий частоту использования одного прокси.
    """
    def __init__(self, proxies, cooldown=60):
        self.proxies = proxies
        self.cooldown = cooldown
        self.last_used = defaultdict(lambda: 0)
    async def get_proxy(self):
        if not self.proxies:
            return None
        while True:
            now = time.time()
            available = [
                p for p in self.proxies
                if now - self.last_used[p] >= self.cooldown
            ]
            if available:
                proxy = random.choice(available)
                self.last_used[proxy] = time.time()
                return proxy
            await asyncio.sleep(3)
def get_slug_from_url(url):
    """
    Формирует безопасное имя файла на основе URL.
    """
    slug = url.rstrip("/").split("/")[-1]
    slug = slug.replace(".html", "")
    slug = re.sub(r"[^a-zA-Z0-9а-яА-ЯёЁ_.-]+", "_", slug)
    return slug
def get_txt_path(url):
    slug = get_slug_from_url(url)
    return os.path.join(IRECOMMEND_SAVE_DIR, f"{slug}.txt")
def get_html_path(url):
    slug = get_slug_from_url(url)
    return os.path.join(IRECOMMEND_HTML_DIR, f"{slug}.html")
def already_saved(url):
    """
    Проверяет, был ли текст отзыва уже сохранён.
    """
    return os.path.exists(get_txt_path(url))
def save_text(url, text):
    """
    Сохраняет извлечённый текст в TXT-файл.
    """
    path = get_txt_path(url)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text.strip())
    return path
def save_html(url, html):
    """
    Сохраняет HTML-страницу в случае, если текст автоматически не извлечён.
    """
    path = get_html_path(url)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path
def extract_irecommend_reviews(html):
    """
    Извлекает текстовые блоки отзывов из HTML-страницы iRecommend.
    """
    soup = BeautifulSoup(html, "html.parser")
    selectors = [
        "div.reviewBlock",
        "div.review-text",
        "[itemprop='reviewBody']",
    ]
    reviews = []
    for selector in selectors:
        blocks = soup.select(selector)
        if blocks:
            for block in blocks:
                for garbage in block.select("script, style, noscript, iframe"):
                    garbage.decompose()
                text = block.get_text(" ", strip=True)
                text = re.sub(r"\s+", " ", text).strip()
                if len(text) > 80:
                    reviews.append(text)
            break
    unique_reviews = []
    seen = set()
    for text in reviews:
        if text not in seen:
            seen.add(text)
            unique_reviews.append(text)
    return unique_reviews
async def fetch_html(session, url, proxy=None):
    """
    Выполняет HTTP-запрос к странице отзыва.
    """
    headers = {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    try:
        async with session.get(
            url,
            headers=headers,
            proxy=proxy,
            timeout=aiohttp.ClientTimeout(total=45),
            allow_redirects=True,
        ) as response:
            html = await response.text(errors="ignore")
            if response.status != 200:
                return None, f"status_{response.status}"
            return html, None
    except Exception as e:
        return None, repr(e)
async def parse_irecommend_links(links):
    """
    Основная функция парсинга текстов отзывов iRecommend.
    """
    proxies = load_proxies()
    proxy_manager = ProxyManager(proxies, cooldown=PROXY_COOLDOWN)
    failed = []
    async with aiohttp.ClientSession() as session:
        for i, url in enumerate(links, start=1):
            if already_saved(url):
                print(f"[{i}/{len(links)}] skip: {url}")
                continue
            print(f"\n[{i}/{len(links)}] {url}")
            success = False
            for attempt in range(1, MAX_RETRIES + 1):
                delay = random.uniform(MIN_DELAY, MAX_DELAY)
                print(f"sleep {delay:.1f}s")
                await asyncio.sleep(delay)
                proxy = await proxy_manager.get_proxy()
                html, error = await fetch_html(session, url, proxy=proxy)
                if error:
                    print(f"error attempt {attempt}: {error}")
                    continue
                reviews = extract_irecommend_reviews(html)
                if reviews:
                    text = "\n\n--- REVIEW ---\n\n".join(reviews)
                    path = save_text(url, text)
                    print(f"saved {len(reviews)} review blocks: {path}")
                    success = True
                    break
                html_path = save_html(url, html)
                print(f"no text, saved html fallback: {html_path}")
            if not success:
                failed.append(url)
                print(f"FAILED: {url}")
    with open("irecommend_failed_links.txt", "w", encoding="utf-8") as f:
        for url in failed:
            f.write(url + "\n")

    print(f"\nГотово. Не удалось: {len(failed)}")
    return failed
if __name__ == "__main__":
    links = load_links(IRECOMMEND_LINKS_FILE)
    asyncio.run(parse_irecommend_links(links))
