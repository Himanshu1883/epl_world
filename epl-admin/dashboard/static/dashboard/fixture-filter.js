document.querySelector('[data-fixture-filter]')?.addEventListener('input', event => {
  const term = event.target.value.trim().toLowerCase();
  for (const row of document.querySelectorAll('[data-fixture-row]')) {
    row.hidden = !row.textContent.toLowerCase().includes(term);
  }
});
