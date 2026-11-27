import io
import os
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
    
    results = []
    
    for result in data['results']:
        results.append({
            'url': result['url'],
            'title': result['title'],
            'content': result['content']
        })

    return results

def _extract_pdf_text(pdf_bytes: bytes) -> str:
    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    pages = []
    
    for i, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ''
        
        if text.strip():
            pages.append(f'--- Page {i} ---\n{text.strip()}')
    
    return '\n\n'.join(pages)


def _is_pdf_response(url: str, response: requests.Response) -> bool:
    content_type = response.headers.get('Content-Type', '').lower()
    
    if 'application/pdf' in content_type or 'application/x-pdf' in content_type:
        return True
    
    if response.content.startswith(b'%PDF'):
        return True
    
    if url.lower().split('?')[0].endswith('.pdf'):
        return True
    
    return False

def web_fetch(url: str):
    headers = {
        "User-Agent": "MyCoolBot/1.0 (https://example.org/my-tool/; contact@example.org)",
        "Accept-Encoding": "gzip",
    }

    try:
        r = requests.get(url, headers=headers, timeout=15)
        status_code = r.status_code

        if status_code == 429:
            retry_after = r.headers.get("Retry-After", "unknown")
            return {
                "content": f"Error: Rate limited (429). Retry after {retry_after} seconds.",
                "status_code": status_code,
            }

        r.raise_for_status()
    except RequestException as e:
        status_code = e.response.status_code if e.response is not None else None
        return {
            "content": f"Error fetching {url}: {str(e)}",
            "status_code": status_code,
        }

    if _is_pdf_response(url, r):
        try:
            content = _extract_pdf_text(r.content)
            if not content:
                content = "PDF fetched, but no extractable text was found (it may be scanned/image-based)."
        except Exception as e:
            content = f"Error parsing PDF from {url}: {str(e)}"

        return {
            "content": content,
            "status_code": status_code,
        }

    soup = BeautifulSoup(r.text, "html.parser")

    for element in soup(["script", "style", "noscript"]):
        element.decompose()

    content = soup.get_text(" ", strip=True)

    return {
        "content": content,
        "status_code": status_code,
    }