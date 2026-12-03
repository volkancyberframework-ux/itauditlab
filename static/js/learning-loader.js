(() => {
  const loader = document.getElementById('learning-loader');
  if (!loader || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  try {
    if (sessionStorage.getItem('grc-landing-opened')) return;
    sessionStorage.setItem('grc-landing-opened', '1');
  } catch {
    return;
  }
  loader.hidden = false;
  const dismiss = () => {
    loader.classList.add('learning-loader--ready');
    loader.addEventListener('transitionend', () => loader.remove(), { once: true });
  };
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', dismiss, { once: true });
  } else {
    dismiss();
  }
})();
