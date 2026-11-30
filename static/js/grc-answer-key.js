(() => {
  const modal = document.getElementById('grcAnswerKeyModal');
  if (!modal) return;

  if (window.location.hash === '#grc-answer-key') {
    const openLegacyLink = () => {
      document.getElementById('description-tab')?.click();
      modal.ownerDocument.querySelector('[data-bs-target="#grcAnswerKeyModal"]')?.click();
    };
    window.addEventListener('load', openLegacyLink, { once: true });
  }

  const form = modal.querySelector('form[data-grc-action]');
  if (!form) return;
  const download = form.dataset.grcAction === 'download';
  const button = form.querySelector('button[type="submit"]');
  const error = modal.querySelector('[data-grc-error]');
  const field = form.elements.namedItem('confirmation');
  const phrase = modal.querySelector('#grcAnswerPhrase')?.textContent.trim();
  let busy = false;

  const updateButton = () => {
    button.disabled = busy || (download && field.value.trim() !== phrase);
  };
  field?.addEventListener('input', updateButton);
  modal.addEventListener('hidden.bs.modal', () => {
    if (field) field.value = '';
    error.hidden = true;
    updateButton();
  });
  updateButton();

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (button.disabled) return;
    busy = true;
    updateButton();
    error.hidden = true;
    try {
      const response = await fetch(form.getAttribute('action'), {
        method: 'POST',
        body: new FormData(form),
        redirect: 'error',
      });
      if (!download && response.status === 204) {
        form.hidden = true;
        modal.querySelector('[data-grc-pending]').hidden = false;
        return;
      }
      if (!download || !response.ok || !response.headers.get('Content-Type')?.startsWith('application/pdf')) {
        throw new Error('Unexpected answer-key response');
      }

      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement('a');
      link.href = url;
      link.download = form.dataset.filename;
      modal.append(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      field.value = '';
    } catch {
      error.textContent = 'İşlem tamamlanamadı. Ders sayfasını yenileyip tekrar deneyin.';
      error.hidden = false;
    } finally {
      busy = false;
      updateButton();
    }
  });
})();
