import requests, csv, time
from bs4 import BeautifulSoup
from urllib.parse import urljoin



BASE_URL = "https://xian.qinfeng.gov.cn"
START_PAGE = 0          # 0 代表首页（pgt.htm）
STEP = 1               # 翻页步长
SLEEP = 1               # 礼貌停顿（秒）

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36'
}

def build_url(offset: int) -> str:
    """根据偏移量构造 URL"""
    if offset == 0:                 # 第一页
        return f"{BASE_URL}/jdpg/pgt.htm"
    return f"{BASE_URL}/jdpg/pgt/{offset}.htm"

def parse_one_page(url: str):
    """解析单个页面，返回该页所有<a>列表"""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=30)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding
    except Exception as e:
        print(f"[ERROR] 请求失败 {url}  -> {e}")
        return []

    soup = BeautifulSoup(resp.text, 'html.parser')
    ul = soup.select_one('body > div:nth-of-type(5) > div > div > '
                         'div:nth-of-type(2) > div:nth-of-type(2) > '
                         'div:nth-of-type(2) > ul')
    if ul is None:
        return []

    links = []
    for a in ul.find_all('a', href=True):
        href = a['href'].strip()
        text = a.get_text(strip=True)

        # 拼绝对地址
        if href.startswith('http'):
            full = href
        elif href.startswith('/'):
            full = urljoin(url, href) 
        else:
            full = urljoin(url, href)

        links.append({'page_url': url, 'text': text, 'url': full})
    return links

def main():
    offset = START_PAGE
    grand_total = 0
    while True:
        url = build_url(offset)
        print(f'[PAGE] {url}')
        data = parse_one_page(url)
        if not data:
            print('[INFO] 已到最后一页，抓取结束。')
            break
        # 写本页单独文件
        page_csv = f"E:\\workcode\\school_jjjc\\school_jjjc\\Data\\page_{offset}.csv"
        with open(page_csv, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=['page_url', 'text', 'url'])
            writer.writeheader()
            writer.writerows(data)
        grand_total += len(data)
        print(f'  └— 本页 {len(data)} 条 -> {page_csv}，累计 {grand_total} 条')
        offset += STEP
        time.sleep(SLEEP)
    print(f'[DONE] 全部完成，共抓取 {grand_total} 条链接，分页文件已保存在 pages/ 目录')

if __name__ == '__main__':
    main()