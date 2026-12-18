// 殷泽峰，武汉大学开源软件与技术课程 2026。用户内容仅通过 textContent/value 显示。
'use strict';
const $ = id => document.getElementById(id);
let corpus = null, selected = null;
function status(message, error = false) { $('status').textContent = message; $('status').className = error ? 'error' : ''; }
async function api(path, method = 'GET', data) {
  const response = await fetch('/api/' + path, {method, headers: {'Content-Type': 'application/json'}, body: data === undefined ? undefined : JSON.stringify(data)});
  const result = await response.json();
  if (result.duplicate === 'text' && !data.keep_text) {
    if (confirm(data.filename+' · '+result.error+'。原文件不同。\n确定：保留两份原件\n取消：跳过本次导入'))
      return api(path,method,{...data,keep_text:true});
    throw new Error('正文重复，已跳过');
  }
  if (!response.ok) throw new Error(result.error || '请求失败');
  return result;
}
function guard(fn) { return async event => { try { await fn(event); } catch (e) { status(e.message, true); } }; }
function node(tag, value, cls) { const n = document.createElement(tag); if (value !== undefined) n.textContent = value; if (cls) n.className = cls; return n; }
async function loadCorpora() {
  const rows = await api('corpora'); $('corpora').replaceChildren();
  for (const row of rows) {
    const button = node('button', `${row.name} · ${row.document_count} 篇`, corpus && corpus.id === row.id ? 'active' : '');
    button.onclick = guard(() => openCorpus(row)); $('corpora').append(button);
  }
}
async function openCorpus(row) {
  corpus = row; selected = null;
  $('active-name').textContent = row.name; $('active-description').textContent = row.description;
  $('workspace').hidden = false; $('edit-corpus').disabled = $('delete-corpus').disabled = false;
  $('editor').replaceChildren(node('p', '选择文档查看抽取结果与来源信息。', 'empty'));
  await loadCorpora(); await loadDocuments();
}
async function loadDocuments() {
  if (!corpus) return;
  const rows = await api(`corpora/${corpus.id}/documents?q=${encodeURIComponent($('search').value)}`);
  $('documents').replaceChildren();
  for (const row of rows) {
    const button = node('button', row.title, selected === row.id ? 'active' : '');
    button.append(node('small', `${row.format.toUpperCase()} · ${row.characters} 字符${row.edited ? ' · 已编辑' : ''}`));
    button.onclick = guard(() => openDocument(row.id)); $('documents').append(button);
  }
  if (!rows.length) $('documents').append(node('p', '暂无匹配文档。', 'empty'));
}
async function openDocument(id) {
  const row = await api(`documents/${id}`); selected = id;
  const titleLabel = node('label', '文档标题'), title = node('input'); title.value = row.title; title.maxLength = 120; titleLabel.append(title);
  const contentLabel = node('label', '抽取文本'), content = node('textarea'); content.value = row.content; content.rows = 12; contentLabel.append(content);
  const meta = node('div', `来源：${row.filename}\n格式：${row.format} | 正文${row.edited ? '已人工修改' : '与初始抽取一致'}\nSHA-256：${row.sha256}\n导入时间（UTC）：${row.created_at}\n更新时间（UTC）：${row.updated_at}`, 'meta');
  meta.style.whiteSpace = 'pre-wrap';
  const actions = node('div', undefined, 'actions');
  const save = node('button', '保存修改'); save.onclick = guard(async () => { await api(`documents/${id}`, 'PUT', {title: title.value, content: content.value}); status('文档已保存，原始文件保持可下载。'); await openDocument(id); });
  const download = node('button', '下载原文件', 'secondary'); download.onclick = guard(async () => {
    const source = await api(`documents/${id}/source`), bytes = Uint8Array.from(atob(source.data), c => c.charCodeAt(0));
    const url = URL.createObjectURL(new Blob([bytes])), a = node('a'); a.href = url; a.download = source.filename; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); status('已下载原文件。');
  });
  const remove = node('button', '删除文档', 'danger'); remove.onclick = guard(async () => {
    if (!confirm('删除此文档及其原文件？')) return;
    await api(`documents/${id}`, 'DELETE'); selected = null; $('editor').replaceChildren(node('p', '文档已删除。', 'empty')); await loadDocuments(); await loadCorpora(); status('文档已删除。');
  });
  actions.append(save, download, remove); $('editor').replaceChildren(titleLabel, contentLabel, meta, actions); await loadDocuments();
}
$('create-corpus').onsubmit = guard(async e => { e.preventDefault(); const row = await api('corpora', 'POST', {name: $('corpus-name').value, description: $('corpus-description').value}); $('create-corpus').reset(); await openCorpus(row); status('语料库已创建。'); });
$('edit-corpus').onclick = guard(async () => {
  const name = prompt('语料库名称', corpus.name); if (name === null) return;
  const description = prompt('语料库描述', corpus.description); if (description === null) return;
  const row = await api(`corpora/${corpus.id}`, 'PUT', {name, description}); await openCorpus(row); status('语料库已更新。');
});
$('delete-corpus').onclick = guard(async () => {
  if (!confirm('删除语料库及其全部文档？此操作不可撤销。')) return;
  await api(`corpora/${corpus.id}`, 'DELETE'); corpus = selected = null; $('workspace').hidden = true; $('active-name').textContent = '请选择或创建语料库'; $('active-description').textContent = ''; $('edit-corpus').disabled = $('delete-corpus').disabled = true; await loadCorpora(); status('语料库及其文档已删除。');
});
$('search-form').onsubmit = guard(async e => { e.preventDefault(); await loadDocuments(); });
$('upload').onchange = guard(async e => {
  const file = e.target.files[0]; if (!file || !corpus) return;
  try {
    if (file.size > 5 * 1024 * 1024) throw new Error('文件不能超过 5 MiB');
    const targetId = corpus.id; status('正在抽取并导入…');
    const bytes = new Uint8Array(await file.arrayBuffer()); let binary = '';
    for (let i = 0; i < bytes.length; i += 32768) binary += String.fromCharCode(...bytes.subarray(i, i + 32768));
    const row = await api(`corpora/${targetId}/documents`, 'POST', {filename: file.name, data: btoa(binary)});
    if (corpus && corpus.id === targetId) { await loadCorpora(); await openDocument(row.id); }
    status('导入成功。'+(row.comparison||'已保存原文件及抽取文本。'));
  } finally { e.target.value = ''; }
});
loadCorpora().catch(e => status(e.message, true));
