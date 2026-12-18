"""多格式抽取与语料库管理。殷泽峰，武汉大学开源软件与技术课程 2026。"""
from __future__ import annotations

import argparse
import math
import re
import unicodedata
from collections import Counter
import base64
import binascii
import csv
import hashlib
import io
import json
import logging
import sqlite3
import zipfile
from datetime import datetime, timezone
from contextlib import contextmanager
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs
from xml.etree import ElementTree
from fastapi import Request

ROOT = Path(__file__).resolve().parent
MAX_FILE = 5 * 1024 * 1024
MAX_REQUEST = 8 * 1024 * 1024
FORMATS = {'.txt', '.md', '.csv', '.json', '.html', '.htm', '.docx', '.pdf'}
LOG = logging.getLogger(__name__)


class Invalid(ValueError):
    """可显示给用户的输入错误。"""


class Missing(LookupError):
    """指定资源不存在。"""


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def clean_name(value, maximum=120):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
        raise Invalid(f'名称不能为空，长度须不超过 {maximum} 字符')
    return value.strip()


def decode_text(raw):
    for encoding in ('utf-8-sig', 'gb18030'):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            pass
    raise Invalid('文本编码不支持，请转换为 UTF-8')


class VisibleHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.hidden += 1
        elif tag in ('p', 'div', 'br', 'h1', 'h2', 'li', 'tr') and not self.hidden:
            self.parts.append('\n')

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.hidden = max(0, self.hidden - 1)
        elif tag in ('p', 'div', 'h1', 'h2', 'li', 'tr') and not self.hidden:
            self.parts.append('\n')

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def extract(filename, raw):
    """按扩展名确定性抽取；不调用模型，也不执行上传内容。"""
    if not raw or len(raw) > MAX_FILE:
        raise Invalid('文件不能为空且不能超过 5 MiB')
    if not isinstance(filename, str) or '/' in filename or '\\' in filename:
        raise Invalid('文件名不能含路径')
    suffix = Path(filename).suffix.lower()
    if suffix not in FORMATS:
        raise Invalid('不支持的格式')
    try:
        if suffix in ('.txt', '.md'):
            text = decode_text(raw)
        elif suffix == '.csv':
            text = '\n'.join('\t'.join(row) for row in csv.reader(io.StringIO(decode_text(raw)), strict=True))
        elif suffix == '.json':
            text = json.dumps(json.loads(decode_text(raw)), ensure_ascii=False, indent=2)
        elif suffix in ('.html', '.htm'):
            parser = VisibleHTML()
            parser.feed(decode_text(raw))
            text = ''.join(parser.parts)
        elif suffix == '.docx':
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                # 不解压到磁盘，限制展开体积，避免压缩炸弹。
                if sum(i.file_size for i in archive.infolist()) > 20 * 1024 * 1024:
                    raise Invalid('DOCX 展开体积超过 20 MiB')
                root = ElementTree.fromstring(archive.read('word/document.xml'))
                ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
                text = '\n'.join(''.join(p.itertext()) for p in root.findall('.//w:p', ns))
        else:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(raw))
            if reader.is_encrypted:
                raise Invalid('不支持加密 PDF')
            if len(reader.pages) > 200:
                raise Invalid('PDF 不能超过 200 页')
            pages = [p.extract_text() or '' for p in reader.pages]
            text = '\n\n'.join(f'[第 {i+1} 页]\n{value}' for i, value in enumerate(pages))
            if not any(value.strip() for value in pages):
                raise Invalid('PDF 无可抽取文本，扫描件需要 OCR，本系统未提供 OCR')
    except Invalid:
        raise
    except Exception as error:
        LOG.info('抽取失败：%s', type(error).__name__)
        raise Invalid('文件内容损坏或格式与扩展名不符') from error
    text = text.replace('\r\n', '\n').replace('\r', '\n').replace('\x00', '').strip()
    if not text:
        raise Invalid('文件中没有可用文本')
    if len(text) > 2_000_000:
        raise Invalid('抽取文本超过 200 万字符')
    return suffix.lstrip('.'), text


class Duplicate(Exception):
    def __init__(self, level, name):
        self.level = level
        super().__init__(('原文件完全相同' if level == 'file' else '标准化正文相同') + '：' + name)


def normalized(kind, text):
    if kind == 'pdf':
        text = re.sub(r'(?m)^\[第 \d+ 页\]\n', '', text)
    return ''.join(unicodedata.normalize('NFC', text).split())


def vector(text):
    counts = Counter(text[i:i+3] for i in range(len(text)-2))
    return counts, math.sqrt(sum(v*v for v in counts.values()))


def compare_import(db, cid, digest, kind, content, keep):
    # 只比较同库首次抽取的文本，不受用户后续修订影响。
    same = db.execute('SELECT filename FROM documents WHERE corpus_id=? AND sha256=?',
                      (cid, digest)).fetchone()
    if same:
        raise Duplicate('file', same['filename'])
    text = normalized(kind, content)
    fingerprint = hashlib.sha256(text.encode()).digest()
    features = None
    best = None
    high = 0.0
    for row in db.execute('SELECT filename,format,original_content FROM documents WHERE corpus_id=? ORDER BY id', (cid,)):
        other = normalized(row['format'], row['original_content'])
        if text and hashlib.sha256(other.encode()).digest() == fingerprint:
            if not keep:
                raise Duplicate('text', row['filename'])
            return '已保留不同原件，标准化正文与「'+row['filename']+'」相同。'
        if min(len(text), len(other)) < 3:
            continue
        if features is None:
            features = vector(text)
        a, na = features
        b, nb = vector(other)
        score = sum(count*b.get(key, 0) for key, count in a.items())/(na*nb)
        if score >= 0.8 and score > high:
            high = score
            best = f"与「{row['filename']}」文字相似度 {min(score,1):.1%}，已保留两份。"
    return best or ''


class Store:
    """SQLite 为唯一持久化源；原文件与抽取结果在同一事务中保存。"""
    def __init__(self, path):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript('''
            CREATE TABLE IF NOT EXISTS corpora (
              id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
              description TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS documents (
              id INTEGER PRIMARY KEY, corpus_id INTEGER NOT NULL REFERENCES corpora(id) ON DELETE CASCADE,
              title TEXT NOT NULL, filename TEXT NOT NULL, format TEXT NOT NULL,
              content TEXT NOT NULL, original_content TEXT NOT NULL,
              source BLOB NOT NULL, sha256 TEXT NOT NULL, edited INTEGER NOT NULL DEFAULT 0,
              created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
              UNIQUE(corpus_id,sha256));
            CREATE INDEX IF NOT EXISTS docs_corpus ON documents(corpus_id);
            ''')

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()

    def corpus(self, db, cid):
        row = db.execute('SELECT * FROM corpora WHERE id=?', (cid,)).fetchone()
        if row is None:
            raise Missing('语料库不存在')
        return row

    def document(self, db, did):
        row = db.execute('SELECT * FROM documents WHERE id=?', (did,)).fetchone()
        if row is None:
            raise Missing('文档不存在')
        return row

    def dispatch(self, method, path, body, query):
        parts = path.strip('/').split('/')
        with self.connect() as db:
            if parts == ['api', 'corpora']:
                if method == 'GET':
                    return [dict(r) for r in db.execute('SELECT c.*, COUNT(d.id) AS document_count FROM corpora c LEFT JOIN documents d ON c.id=d.corpus_id GROUP BY c.id ORDER BY c.id DESC')]
                if method == 'POST':
                    cursor = db.execute('INSERT INTO corpora(name,description,created_at) VALUES(?,?,?)',
                                        (clean_name(body.get('name')), str(body.get('description', ''))[:2000], now()))
                    return dict(self.corpus(db, cursor.lastrowid))
            if len(parts) >= 3 and parts[:2] == ['api', 'corpora']:
                try:
                    cid = int(parts[2])
                except ValueError:
                    raise Invalid('ID 必须为整数')
                self.corpus(db, cid)
                if len(parts) == 3:
                    if method == 'GET':
                        return dict(self.corpus(db, cid))
                    if method == 'PUT':
                        db.execute('UPDATE corpora SET name=?,description=? WHERE id=?', (clean_name(body.get('name')), str(body.get('description', ''))[:2000], cid))
                        return dict(self.corpus(db, cid))
                    if method == 'DELETE':
                        db.execute('DELETE FROM corpora WHERE id=?', (cid,))
                        return {'deleted': cid}
                if len(parts) == 4 and parts[3] == 'documents':
                    if method == 'GET':
                        keyword = query.get('q', [''])[0][:200]
                        # instr 是字面子串匹配，% 和 _ 不作为通配符。
                        rows = db.execute('SELECT id,corpus_id,title,filename,format,sha256,edited,created_at,updated_at,length(content) AS characters FROM documents WHERE corpus_id=? AND (instr(lower(title),lower(?))>0 OR instr(lower(content),lower(?))>0) ORDER BY id DESC', (cid, keyword, keyword))
                        return [dict(r) for r in rows]
                    if method == 'POST':
                        try:
                            raw = base64.b64decode(body.get('data', ''), validate=True)
                        except (ValueError, TypeError, binascii.Error):
                            raise Invalid('文件编码错误')
                        filename = clean_name(body.get('filename'), 240)
                        kind, content = extract(filename, raw)
                        digest = hashlib.sha256(raw).hexdigest()
                        db.execute('BEGIN IMMEDIATE')
                        hint = compare_import(db, cid, digest, kind, content, body.get('keep_text') is True)
                        timestamp = now()
                        cursor = db.execute('INSERT INTO documents(corpus_id,title,filename,format,content,original_content,source,sha256,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)',
                                            (cid, filename, filename, kind, content, content, raw, digest, timestamp, timestamp))
                        return {**self.public(self.document(db, cursor.lastrowid)), 'comparison': hint}
            if len(parts) in (3, 4) and parts[:2] == ['api', 'documents']:
                try:
                    did = int(parts[2])
                except ValueError:
                    raise Invalid('ID 必须为整数')
                row = self.document(db, did)
                if len(parts) == 4 and parts[3] == 'source' and method == 'GET':
                    return {'filename': row['filename'], 'data': base64.b64encode(row['source']).decode(), 'sha256': row['sha256']}
                if len(parts) == 3:
                    if method == 'GET':
                        return self.public(row)
                    if method == 'PUT':
                        title = clean_name(body.get('title'))
                        content = body.get('content')
                        if not isinstance(content, str) or not content.strip() or len(content) > 2_000_000:
                            raise Invalid('正文不能为空且不能超过 200 万字符')
                        db.execute('UPDATE documents SET title=?,content=?,edited=?,updated_at=? WHERE id=?', (title, content, int(content != row['original_content']), now(), did))
                        return self.public(self.document(db, did))
                    if method == 'DELETE':
                        db.execute('DELETE FROM documents WHERE id=?', (did,))
                        return {'deleted': did}
            raise Missing('接口不存在')

    @staticmethod
    def public(row):
        return {key: row[key] for key in row.keys() if key not in ('source', 'original_content')}


def make_app(store):
    from fastapi import FastAPI
    from fastapi.responses import JSONResponse, FileResponse
    from starlette.concurrency import run_in_threadpool
    web = FastAPI(title='多格式数据抽取与语料库管理', docs_url=None, redoc_url=None, openapi_url=None)
    headers = {'X-Content-Type-Options': 'nosniff', 'Content-Security-Policy': "default-src 'self'; style-src 'self'; script-src 'self'; object-src 'none'; frame-ancestors 'none'"}

    @web.api_route('/{route:path}', methods=['GET', 'POST', 'PUT', 'DELETE'])
    async def endpoint(request: Request, route: str):
        path = '/' + route
        if request.method == 'GET' and path in ('/', '/app.js', '/style.css'):
            name, mime = {'/': ('index.html', 'text/html'), '/app.js': ('app.js', 'text/javascript'), '/style.css': ('style.css', 'text/css')}[path]
            return FileResponse(ROOT / 'static' / name, media_type=mime, headers=headers)
        def response(code, data):
            return JSONResponse(data, status_code=code, headers=headers)
        try:
            length = int(request.headers.get('content-length', '0'))
            if length < 0 or length > MAX_REQUEST:
                return response(413, {'error': '请求体积超限'})
            chunks, total = [], 0
            async for chunk in request.stream():
                total += len(chunk)
                if total > MAX_REQUEST:
                    return response(413, {'error': '请求体积超限'})
                chunks.append(chunk)
            raw = b''.join(chunks)
            # 在限额内读完请求再拒绝来源，避免残留请求体导致连接被重置。
            origin = request.headers.get('origin')
            # Codespaces 等代理在外部使用 HTTPS，内部仍可能使用 HTTP。
            # 保持主机和端口一致，允许两种协议；不据任意转发头扩大允许来源。
            host = request.headers.get('host', '')
            if origin and origin not in ('http://' + host, 'https://' + host):
                return response(403, {'error': '拒绝跨来源请求'})
            body = json.loads(raw) if raw else {}
            if not isinstance(body, dict):
                raise Invalid('请求须为 JSON 对象')
            payload = await run_in_threadpool(store.dispatch, request.method, path, body, parse_qs(request.url.query))
            return response(201 if request.method == 'POST' else 200, payload)
        except Duplicate as error:
            return response(409, {'error': str(error), 'duplicate': error.level})
        except Missing as error:
            return response(404, {'error': str(error)})
        except sqlite3.IntegrityError:
            return response(409, {'error': '语料库名称重复，或同库已存在相同原文件'})
        except (Invalid, ValueError, TypeError) as error:
            return response(400, {'error': str(error)})
        except Exception:
            LOG.exception('请求失败')
            return response(500, {'error': '服务器内部错误，请查看日志'})
    return web


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--db', default=str(ROOT / 'data' / 'corpus.db'))
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    import uvicorn
    uvicorn.run(make_app(Store(args.db)), host=args.host, port=args.port)


if __name__ == '__main__':
    main()
