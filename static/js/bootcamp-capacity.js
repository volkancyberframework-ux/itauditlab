(() => {
  const dialog = document.getElementById('bootcamp-capacity');
  if (!dialog || typeof dialog.showModal !== 'function') return;
  // Avoid repeating the announcement on each internal course link.
  const key = 'grc-capacity-april-2027';
  try {
    if (document.referrer.startsWith(location.origin + '/') && sessionStorage.getItem(key)) return;
  } catch {}
  dialog.addEventListener('click', event => {
    if (event.target === dialog) dialog.close();
  });
  dialog.addEventListener('close', () => {
    try { sessionStorage.setItem(key, 'seen'); } catch {}
  });
  dialog.showModal();
})();
