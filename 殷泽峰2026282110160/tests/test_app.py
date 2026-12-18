"""构造样例验证确定性抽取、数据库事务和真实 HTTP 行为。"""
import base64
import io
import json
import tempfile
import threading
import socket
import time
import uvicorn
import unittest
import zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from urllib.parse import quote
from app import Store, Invalid, extract, make_app

def docx_bytes():
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w') as z:
        z.writestr('word/document.xml', '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>中文语料</w:t></w:r></w:p></w:body></w:document>')
    return output.getvalue()

def pdf_bytes(blank=False):
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
    writer = PdfWriter(); page = writer.add_blank_page(width=300, height=200)
    if not blank:
        font = DictionaryObject({NameObject('/Type'): NameObject('/Font'), NameObject('/Subtype'): NameObject('/Type1'), NameObject('/BaseFont'): NameObject('/Helvetica')})
        page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
        stream = DecodedStreamObject(); stream.set_data(b'BT /F1 12 Tf 20 150 Td (Corpus PDF sample) Tj ET')
        page[NameObject('/Contents')] = writer._add_object(stream)
    output = io.BytesIO(); writer.write(output); return output.getvalue()

class ExtractionTests(unittest.TestCase):
    def test_txt_and_md(self):
        for name in ('a.txt', 'a.md'):
            with self.subTest(name=name): self.assertIn('中文', extract(name, '中文\r\n内容'.encode())[1])
    def test_gb18030(self):
        self.assertEqual(extract('gb.txt', '中文测试'.encode('gb18030'))[1], '中文测试')
    def test_csv(self):
        self.assertEqual(extract('a.csv', b'name,value\n"A,B",2')[1], 'name\tvalue\nA,B\t2')
    def test_json(self):
        self.assertEqual(json.loads(extract('a.json', '{"内容":"中文"}'.encode())[1]), {'内容': '中文'})
    def test_html_skips_scripts(self):
        text = extract('a.html', '<h1>标题</h1><script>bad()</script><style>.x{}</style><p>正文&amp;内容</p>'.encode())[1]
        self.assertIn('正文&内容', text); self.assertNotIn('bad', text); self.assertNotIn('.x', text)
    def test_docx(self): self.assertEqual(extract('a.docx', docx_bytes())[1], '中文语料')
    def test_pdf(self): self.assertIn('Corpus PDF sample', extract('a.pdf', pdf_bytes())[1])
    def test_bad_and_unsupported_files(self):
        for name, raw in [('x.exe', b'bad'), ('x.json', b'{'), ('x.docx', b'bad'), ('x.pdf', b'bad'), ('../x.txt', b'bad'), ('empty.txt', b'   ')]:
            with self.subTest(name=name), self.assertRaises(Invalid): extract(name, raw)
    def test_blank_pdf(self):
        with self.assertRaisesRegex(Invalid, 'OCR'): extract('blank.pdf', pdf_bytes(True))
    def test_file_limit(self):
        with self.assertRaises(Invalid): extract('large.txt', b'a' * (5 * 1024 * 1024 + 1))
    def test_docx_expansion_limit(self):
        output = io.BytesIO()
        with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as z: z.writestr('word/document.xml', b'x' * (20 * 1024 * 1024 + 1))
        with self.assertRaisesRegex(Invalid, '展开体积'): extract('bomb.docx', output.getvalue())

class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(); cls.store = Store(Path(cls.temp.name) / 'test.db')
        cls.sock = socket.socket(); cls.sock.bind(('127.0.0.1', 0))
        port = cls.sock.getsockname()[1]
        cls.server = uvicorn.Server(uvicorn.Config(make_app(cls.store), log_level='warning'))
        cls.thread = threading.Thread(target=lambda: cls.server.run(sockets=[cls.sock]), daemon=True); cls.thread.start()
        for _ in range(100):
            if cls.server.started: break
            time.sleep(0.02)
        if not cls.server.started: raise RuntimeError('测试服务未启动')
        cls.base = f'http://127.0.0.1:{port}'
    @classmethod
    def tearDownClass(cls):
        cls.server.should_exit = True; cls.thread.join(timeout=5); cls.sock.close(); cls.temp.cleanup()
    def req(self, path, method='GET', body=None, headers=None):
        request = Request(self.base + quote(path, safe='/?=&%'), data=json.dumps(body).encode() if body is not None else None, method=method, headers=headers or {})
        try:
            with urlopen(request, timeout=5) as r: return r.status, json.load(r)
        except HTTPError as e:
            with e:
                return e.code, json.load(e)
    def create(self, name):
        code, row = self.req('/api/corpora', 'POST', {'name': name}); self.assertEqual(code, 201); return row['id']
    def upload(self, cid, text=b'hello corpus', name='a.txt'):
        return self.req(f'/api/corpora/{cid}/documents', 'POST', {'filename': name, 'data': base64.b64encode(text).decode()})
    def test_full_crud_search_source_and_cascade(self):
        cid = self.create('全流程')
        self.assertEqual(self.req(f'/api/corpora/{cid}', 'PUT', {'name': '已修改', 'description': '描述'})[0], 200)
        code, doc = self.upload(cid, '中文检索内容'.encode()); self.assertEqual(code, 201); did = doc['id']
        self.assertEqual(len(self.req(f'/api/corpora/{cid}/documents?q=中文')[1]), 1)
        self.assertEqual(self.req(f'/api/corpora/{cid}/documents?q=%25')[1], [])
        self.assertEqual(self.req(f'/api/documents/{did}', 'PUT', {'title': '修订', 'content': '更正正文'})[1]['edited'], 1)
        source = self.req(f'/api/documents/{did}/source')[1]
        self.assertEqual(base64.b64decode(source['data']).decode(), '中文检索内容')
        self.assertEqual(self.req(f'/api/documents/{did}', 'DELETE')[0], 200)
        self.assertEqual(self.req(f'/api/documents/{did}')[0], 404)
        _, second = self.upload(cid, b'second')
        self.assertEqual(self.req(f'/api/corpora/{cid}', 'DELETE')[0], 200)
        self.assertEqual(self.req(f'/api/documents/{second["id"]}')[0], 404)
    def test_multilevel(self):
        cid = self.create('多级查重')
        original = '图书馆开放时间为周一至周六上午八点至下午五点，请携带有效证件入馆。'
        raw = original.encode()
        self.assertEqual(self.upload(cid,raw)[0],201)
        self.assertEqual(self.upload(cid,raw,'renamed.txt')[1]['duplicate'],'file')
        html = ('<p>'+original+' </p>').encode()
        self.assertEqual(self.upload(cid,html,'a.html')[1]['duplicate'],'text')
        status, row = self.req(f'/api/corpora/{cid}/documents','POST',
            {'filename':'a.html','data':base64.b64encode(html).decode(),'keep_text':True})
        self.assertEqual(status,201)
        self.assertIn('正文',row['comparison'])
        self.assertIn('相似度',self.upload(cid,original.replace('五点','六点').encode())[1]['comparison'])
        self.assertEqual(self.upload(cid,b'unrelated content')[1]['comparison'],'')
        self.assertEqual(self.upload(self.create('other'),raw)[0],201)

    def test_duplicates_and_rollback(self):
        cid = self.create('去重')
        self.assertEqual(self.req('/api/corpora', 'POST', {'name': '去重'})[0], 409)
        self.assertEqual(self.upload(cid)[0], 201); self.assertEqual(self.upload(cid)[0], 409)
        self.assertEqual(len(self.req(f'/api/corpora/{cid}/documents')[1]), 1)
    def test_failed_import_has_no_partial_row(self):
        cid = self.create('坏文件'); self.assertEqual(self.upload(cid, b'{', 'bad.json')[0], 400)
        self.assertEqual(self.req(f'/api/corpora/{cid}/documents')[1], [])
    def test_reopen_preserves_data(self):
        cid = self.create('持久化'); self.upload(cid)
        reopened = Store(Path(self.temp.name) / 'test.db')
        self.assertEqual(reopened.dispatch('GET', f'/api/corpora/{cid}/documents', {}, {})[0]['title'], 'a.txt')
    def test_invalid_input_origin_and_missing(self):
        for path, method, body, expected in [('/api/corpora', 'POST', {'name': ' '}, 400), ('/api/corpora/abc', 'GET', None, 400), ('/api/documents/999999', 'GET', None, 404), ('/unknown', 'GET', None, 404), ('/api/corpora', 'POST', [], 400)]:
            with self.subTest(path=path, body=body): self.assertEqual(self.req(path, method, body)[0], expected)
        self.assertEqual(self.req('/api/corpora', 'POST', {'name': '跨域'}, {'Origin': 'http://other.test'})[0], 403)
    def test_https_origin_behind_proxy(self):
        host = 'example-8000.app.github.dev'
        self.assertEqual(self.req('/api/corpora', 'POST', {'name': 'HTTPS转发'}, {'Host': host, 'Origin': 'https://' + host})[0], 201)
        self.assertEqual(self.req('/api/corpora', 'POST', {'name': '其他HTTPS来源'}, {'Host': host, 'Origin': 'https://other.test'})[0], 403)
        self.assertEqual(self.req('/api/corpora', 'POST', {'name': '伪造转发头'}, {'Host': host, 'Origin': 'https://other.test', 'X-Forwarded-Host': 'other.test'})[0], 403)
        self.assertEqual(self.req('/api/corpora', 'POST', {'name': '其他端口'}, {'Host': host, 'Origin': 'https://' + host + ':1234'})[0], 403)
        self.assertEqual(self.req('/api/corpora', 'POST', {'name': '空来源'}, {'Host': host, 'Origin': 'null'})[0], 403)
    def test_static_assets(self):
        for path in ('/', '/app.js', '/style.css'):
            with urlopen(self.base + path) as r:
                self.assertEqual(r.status, 200); self.assertTrue(r.read()); self.assertIn("default-src 'self'", r.headers['Content-Security-Policy'])

if __name__ == '__main__': unittest.main(verbosity=2)
