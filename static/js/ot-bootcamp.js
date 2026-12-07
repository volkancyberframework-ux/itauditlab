(() => {
  'use strict';
  const dialog = document.getElementById('ot-bootcamp-modal');
  if (!dialog || typeof dialog.showModal !== 'function') return;
  const close = () => dialog.close();
  dialog.querySelector('.ot-modal-close').addEventListener('click', close);
  dialog.querySelector('.ot-modal-dismiss').addEventListener('click', close);
  dialog.querySelectorAll('a').forEach(link => link.addEventListener('click', close));
  const scenarioButtons = dialog.querySelectorAll('[data-risk-scenario]');
  const otFooter = dialog.querySelectorAll('[data-ot-scenario-footer]');
  scenarioButtons.forEach(button => button.addEventListener('click', () => {
    scenarioButtons.forEach(option => {
      const selected = option === button;
      option.setAttribute('aria-pressed', String(selected));
      document.getElementById(option.dataset.riskScenario).hidden = !selected;
    });
    otFooter.forEach(element => { element.hidden = button.dataset.riskScenario === 'risk-bank'; });
  }));
  dialog.addEventListener('click', event => { if (event.target === dialog) {
    const rect = dialog.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) close();
  }});
  dialog.addEventListener('close', () => document.body.classList.remove('ot-offer-open'));
  document.querySelectorAll('[data-ot-announcement]').forEach(button => button.addEventListener('click', () => { dialog.showModal(); document.body.classList.add('ot-offer-open'); }));
})();
