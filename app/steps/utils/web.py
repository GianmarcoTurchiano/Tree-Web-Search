import io
import re
import logging

import requests
import pypdf
from bs4 import BeautifulSoup
from requests import RequestException

logging.getLogger('pypdf').setLevel(logging.ERROR)

def web_search(query: str, searxng_host: str, language='all'):
    response = requests.get(f'{searxng_host}/search', params={
        'q': query,
        'format': 'json',
        'language': language
    })
    
    response.raise_for_status()
    
    data = response.json()

    return [
        {
            'url': result['url'],
            'title': result['title'],
            'content': result['content']
        }
        for result in data['results']
    ]

def _is_pdf_response(url: str, response: requests.Response) -> bool:
    content_type = response.headers.get('Content-Type', '').lower()
    
    if 'application/pdf' in content_type or 'application/x-pdf' in content_type:
        return True
    
    if response.content.startswith(b'%PDF'):
        return True
    
    if url.lower().split('?')[0].endswith('.pdf'):
        return True
    
    return False

def _is_html_response(response: requests.Response) -> bool:
    html_sniff_re = re.compile(r"^\s*(?:<!doctype\s+html|<html[\s>])", re.IGNORECASE)

    content_type = response.headers.get("Content-Type", "").lower()
    mime_type = content_type.split(";", 1)[0].strip()

    if mime_type in ("text/html", "application/xhtml+xml"):
        return True

    snippet = response.content[:512].decode("utf-8", errors="ignore")
    if html_sniff_re.search(snippet):
        return True

    return False

def parse_html_lines(text: str):
    soup = BeautifulSoup(text, 'html.parser')
    page = soup.body or soup

    for element in soup(['script', 'style', 'noscript']):
        element.decompose()

    lines = page.get_text().splitlines()
    lines = [line.strip() for line in lines if line.strip()]
    
    return lines

def parse_pdf_lines(content: bytes) -> list[str]:
    reader = pypdf.PdfReader(io.BytesIO(content))
    lines: list[str] = []

    for page in reader.pages:
        page_text = page.extract_text() or ''
        lines.extend(line.strip() for line in page_text.splitlines() if line.strip())

    return lines

def web_fetch(url: str):
    headers = {
        'User-Agent': 'MyCoolBot/1.0 (https://example.org/my-tool/; contact@example.org)',
        'Accept-Encoding': 'gzip',
    }

    response = requests.get(url, headers=headers, timeout=15)
    response.raise_for_status()

    if _is_pdf_response(url, response):
        lines = parse_pdf_lines(response.content)
    elif _is_html_response(response):
        lines = parse_html_lines(response.text)
    else:
        raise Exception('Unsupported content type.')

    return '\n'.join(lines)