(() => {
  const form = document.querySelector('#blog-actions');
  const all = form?.querySelector('[data-select-page]');
  if (!all) return;
  const boxes = Array.from(form.querySelectorAll('input[name="selected"]'));
  const refresh = () => {
    const chosen = boxes.filter(box => box.checked);
    all.checked = chosen.length === boxes.length;
    all.indeterminate = chosen.length > 0 && !all.checked;
    form.querySelector('[data-count]').textContent = chosen.length + ' selected';
    form.querySelector('button[value="hide"]').disabled = !chosen.some(box => box.dataset.live === '1');
    form.querySelector('button[value="delete"]').disabled = !chosen.length;
  };
  all.parentElement.hidden = false;
  all.addEventListener('change', () => boxes.forEach(box => { box.checked = all.checked; }));
  form.addEventListener('change', refresh);
  window.addEventListener('pageshow', refresh);
  refresh();
})();
