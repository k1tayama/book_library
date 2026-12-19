document.addEventListener('DOMContentLoaded', () => {
  const toasts = document.getElementById('toasts');

  function toast(msg, type = 'success') {
    const el = document.createElement('div');
    el.className = 'toast ' + type;
    el.textContent = msg;
    toasts.appendChild(el);
    setTimeout(() => { el.classList.add('out'); setTimeout(() => el.remove(), 300); }, 3200);
  }

  async function api(url, method = 'POST', body = null) {
    const opts = { method, headers: {} };
    if (body !== null) { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
    const res = await fetch(url, opts);
    let data = {};
    try { data = await res.json(); } catch (e) { /* пустой ответ */ }
    if (!res.ok) throw new Error(data.detail || 'Ошибка запроса (' + res.status + ')');
    return data;
  }

  function fmt(container, d) {
    return container.dataset.format === 'list'
      ? `${d.pages_read}/${d.pages_total} · ${d.percent}%`
      : `${d.pages_read} / ${d.pages_total} стр.`;
  }

  function applyUpdate(container, d) {
    container.dataset.read = d.pages_read;
    const fill = container.querySelector('.js-fill');
    if (fill) fill.style.width = d.percent + '%';
    const txt = container.querySelector('.js-progress-text');
    if (txt) txt.textContent = fmt(container, d);
    const sel = container.querySelector('.js-status');
    if (sel) { sel.value = d.status; sel.className = 'js-status status-' + d.status; }
    const badge = container.querySelector('.js-badge');
    if (badge) { badge.textContent = d.status_label; badge.className = 'badge js-badge status-' + d.status; }
    const inp = container.querySelector('.js-pages-input');
    if (inp) inp.value = d.pages_read;
  }

  document.querySelectorAll('.js-status').forEach(sel => {
    sel.addEventListener('change', async () => {
      const c = sel.closest('[data-book]');
      try {
        const d = await api(`/api/books/${c.dataset.book}/status`, 'POST', { status: sel.value });
        applyUpdate(c, d);
        toast('Статус: ' + d.status_label);
      } catch (e) { toast(e.message, 'error'); }
    });
  });

  document.querySelectorAll('.js-progress').forEach(form => {
    form.addEventListener('submit', async ev => {
      ev.preventDefault();
      const c = form.closest('[data-book]');
      const val = parseInt(form.querySelector('.js-pages-input').value || '0', 10);
      try {
        const d = await api(`/api/books/${c.dataset.book}/progress`, 'POST', { pages_read: val });
        applyUpdate(c, d);
        toast('Прогресс сохранён');
      } catch (e) { toast(e.message, 'error'); }
    });
  });

  document.querySelectorAll('.js-add-pages').forEach(btn => {
    btn.addEventListener('click', async () => {
      const c = btn.closest('[data-book]');
      const total = parseInt(c.dataset.total || '0', 10);
      let read = parseInt(c.dataset.read || '0', 10) + parseInt(btn.dataset.add, 10);
      if (total) read = Math.min(read, total);
      try {
        const d = await api(`/api/books/${c.dataset.book}/progress`, 'POST', { pages_read: read });
        applyUpdate(c, d);
        toast(`+${btn.dataset.add} страниц · ${d.percent}%`);
      } catch (e) { toast(e.message, 'error'); }
    });
  });

  document.querySelectorAll('.js-finish').forEach(btn => {
    btn.addEventListener('click', async () => {
      const c = btn.closest('[data-book]');
      try {
        const d = await api(`/api/books/${c.dataset.book}/status`, 'POST', { status: 'finished' });
        applyUpdate(c, d);
        toast('Книга прочитана! 🎉');
      } catch (e) { toast(e.message, 'error'); }
    });
  });

  document.querySelectorAll('.js-del-review').forEach(btn => {
    btn.addEventListener('click', async () => {
      if (!confirm('Удалить отзыв?')) return;
      try {
        await api(`/api/reviews/${btn.dataset.id}`, 'DELETE');
        document.getElementById('review-' + btn.dataset.id).remove();
        const cnt = document.querySelector('.js-review-count');
        if (cnt) {
          const n = parseInt(cnt.textContent.replace(/\D/g, '')) || 0;
          cnt.textContent = `(${Math.max(0, n - 1)})`;
        }
        toast('Отзыв удалён');
      } catch (e) { toast(e.message, 'error'); }
    });
  });

  document.querySelectorAll('form[data-confirm]').forEach(f => {
    f.addEventListener('submit', ev => { if (!confirm(f.dataset.confirm)) ev.preventDefault(); });
  });
});