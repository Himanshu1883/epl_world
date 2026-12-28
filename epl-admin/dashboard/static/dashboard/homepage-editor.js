(() => {
  const editor = document.querySelector('.hp');
  if (!editor) return;
  const slug = editor.querySelector('.hp-settings [name="url_slug"]');
  const example = editor.querySelector('#id_url_slug_helptext');
  if (slug && example) {
    const hint = example.textContent;
    const showLinks = () => {
      const value = slug.value.trim().toLowerCase();
      example.textContent = value ? `Section links after saving — /en/${value} and /ar/${value}` : hint;
    };
    slug.addEventListener('input', showLinks);
    showLinks();
  }
  editor.addEventListener('submit', event => {
    const message = event.submitter?.dataset.confirm || event.target.dataset.confirm;
    if (message && !window.confirm(message)) event.preventDefault();
  });
  editor.querySelectorAll('.hp-thumb img').forEach(image => {
    const hide = () => { image.hidden = true; };
    image.addEventListener('error', hide);
    if (image.complete && !image.naturalWidth) hide();
  });

  const all = editor.querySelector('#hp-all');
  const selected = [...editor.querySelectorAll('[form="hp-remove"]')];
  const picker = editor.querySelector('#hp-add');
  const count = editor.querySelector('#hp-count');
  function update() {
    if (all) {
      const n = selected.filter(input => input.checked).length;
      all.checked = n === selected.length;
      all.indeterminate = n > 0 && !all.checked;
      editor.querySelector('#hp-remove button').disabled = !n;
    }
    if (!count) return;
    const n = picker.querySelectorAll('.hp-option input:checked').length;
    const limit = Number(picker.dataset.limit);
    count.textContent = n > limit ? 'Choose up to ' + limit + ' cards' : n + ' selected';
    picker.querySelector('button[name=action]').disabled = n === 0 || n > limit;
    const custom = picker.querySelector('.hp-custom');
    custom.hidden = n > 1;
    custom.querySelectorAll('input').forEach(input => { input.disabled = n > 1; });
  }
  editor.addEventListener('change', event => {
    if (event.target === all) selected.forEach(box => { box.checked = all.checked; });
    update();
  });
  window.addEventListener('pageshow', update);
  update();
})();
