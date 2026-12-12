"""武汉大学开源软件与技术课程 2026 | 殷泽峰 2026282110160
用随包样例核对导入、检索、修改与原件保留。测试库位于临时目录。
"""
import base64
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from test_app import HTTPTests


def check():
    client = HTTPTests()
    # 浏览器外部为 HTTPS，服务内部为 HTTP，二者共享同一主机名。
    host = 'example-8000.app.github.dev'
    headers = {'Host': host, 'Origin': 'https://' + host}

    def request(path, method='GET', body=None, expected=200):
        status, result = client.req(path, method, body, headers)
        client.assertEqual(status, expected, (path, result))
        return result

    cid = request('/api/corpora', 'POST', {'name': '图书馆资料'}, 201)['id']
    listing = f'/api/corpora/{cid}/documents'
    markers = {
        '.txt': '续借一次', '.md': '鲸类迁徙', '.csv': 'Whales, Dolphins and Porpoises',
        '.json': '东区研讨室', '.html': '储物柜钥匙', '.docx': '季节图例', '.pdf': '馆际互借',
    }
    examples = sorted((ROOT / 'examples').glob('*'))
    client.assertCountEqual([p.suffix for p in examples], markers.keys())
    records = {}
    for path in examples:
        raw = path.read_bytes()
        upload = {'filename': path.name, 'data': base64.b64encode(raw).decode('ascii')}
        row = request(listing, 'POST', upload, 201)
        client.assertIn(markers[path.suffix], row['content'])
        if path.suffix == '.html':
            client.assertNotIn('脚本占位内容', row['content'])
            client.assertNotIn('max-width', row['content'])
        url = f"/api/documents/{row['id']}"
        source = request(url + '/source')
        client.assertEqual(source['sha256'], hashlib.sha256(raw).hexdigest())
        client.assertEqual(base64.b64decode(source['data']), raw)
        records[path.suffix] = (url, upload, row)
        print(f"PASS  {path.name}  HTTP 201  正文 {len(row['content'])} 字符  原件逐字节一致")

    hits = request(listing + '?q=蓝鲸计划')
    client.assertCountEqual([item['format'] for item in hits], ['md', 'docx'])
    print('PASS  蓝鲸计划  仅命中 Markdown、DOCX 两篇正文')
    url, upload, row = records['.docx']
    edit = {'title': '会议纪要（修订）', 'content': row['content'] + '\n已核对页码。'}
    request(url, 'PUT', edit)
    updated = request(url)
    client.assertEqual(updated['content'], edit['content'])
    client.assertEqual(updated['edited'], 1)
    client.assertEqual(request(url + '/source')['data'], upload['data'])
    print('PASS  编辑后重新读取正文成功，原 DOCX 保持不变')
    request(listing, 'POST', upload, 409)
    request(listing, 'POST', {'filename': 'bad.json', 'data': 'ew=='}, 400)
    client.assertEqual(len(request(listing)), 7)
    print('PASS  重复导入 409，损坏 JSON 400，库内仍为 7 篇')
    request(f'/api/corpora/{cid}', 'DELETE')
    request(url, expected=404)
    print('PASS  删除临时语料库后，原文档返回 404')


if __name__ == '__main__':
    HTTPTests.setUpClass()
    try:
        check()
    finally:
        HTTPTests.tearDownClass()
