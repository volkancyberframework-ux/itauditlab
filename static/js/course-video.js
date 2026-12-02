(() => {
  'use strict';
  const players = new WeakMap();
  const frames = new Map();
  const positions = new Map();
  const viewer = document.querySelector('[data-video-viewer]')?.dataset.videoViewer;

  function readPosition(key) {
    if (positions.has(key)) return positions.get(key);
    try {
      const seconds = Number(window.localStorage.getItem(key));
      return Number.isFinite(seconds) && seconds >= 0 ? seconds : 0;
    } catch {
      return 0;
    }
  }

  function savePosition(state) {
    try {
      window.localStorage.setItem(state.key, String(positions.get(state.key) ?? state.resume));
    } catch {
      // The in-memory position remains available for this page.
    }
  }

  function send(state, method, value, listener) {
    state.frame.contentWindow?.postMessage(JSON.stringify({
      context: 'player.js', version: '0.0.11', method, value, listener,
    }), state.origin);
  }

  window.addEventListener('message', event => {
    const state = frames.get(event.source);
    if (!state || event.origin !== state.origin) return;
    let message = event.data;
    if (typeof message === 'string') {
      try { message = JSON.parse(message); } catch { return; }
    }
    if (message?.context !== 'player.js') return;
    if (message.event === 'ready' && !state.ready) {
      state.ready = true;
      send(state, 'addEventListener', 'timeupdate', 'course-timeupdate');
      send(state, 'addEventListener', 'ended', 'course-ended');
    } else if (message.event === 'timeupdate') {
      let timing = message.value;
      if (typeof timing === 'string') {
        try { timing = JSON.parse(timing); } catch { return; }
      }
      const seconds = Number(timing?.seconds);
      if (!Number.isFinite(seconds) || seconds < 0) return;
      if (state.resuming) {
        if (Math.abs(seconds - state.resume) > 2) return;
        state.resuming = false;
      }
      positions.set(state.key, seconds);
      if (Date.now() - state.lastSaved >= 2000) {
        savePosition(state);
        state.lastSaved = Date.now();
      }
    } else if (message.event === 'ended') {
      positions.set(state.key, 0);
      savePosition(state);
    }
  });

  document.getElementById('videoEditionModal')?.addEventListener('click', event => {
    const option = event.target.closest('[data-video-edition-target]');
    if (!option || !window.bootstrap?.Modal) return;
    const chooser = event.currentTarget;
    const playerModal = document.querySelector(option.dataset.videoEditionTarget);
    if (!playerModal) return;
    event.preventDefault();
    if (!chooser.classList.contains('show')) return;
    const cover = document.querySelector('[data-bs-target="#videoEditionModal"]');
    chooser.addEventListener('hidden.bs.modal', () => {
      playerModal.addEventListener('hidden.bs.modal', () => cover?.focus(), {once: true});
      window.bootstrap.Modal.getOrCreateInstance(playerModal).show(option);
    }, {once: true});
    window.bootstrap.Modal.getOrCreateInstance(chooser).hide();
  });
  document.addEventListener('show.bs.modal', event => {
    const modal = event.target;
    if (!modal.matches('.course-video-modal')) return;
    const frame = modal.querySelector('iframe');
    const source = frame?.dataset.src || event.relatedTarget?.getAttribute('data-preview-src');
    if (!frame || !source) return;
    const url = new URL(source, window.location.origin);
    const bunny = ['iframe.mediadelivery.net', 'player.mediadelivery.net'].includes(url.hostname);
    if (bunny) {
      url.hostname = 'player.mediadelivery.net';
      url.pathname = url.pathname.replace(/^\/play\//, '/embed/');
    }
    const key = `course-video-position:${viewer}:${url.origin}${url.pathname}`;
    const resume = readPosition(key);
    url.searchParams.set('autoplay', resume > 0 ? 'true' : 'false');
    if (bunny) {
      url.searchParams.set('rememberPosition', 'true');
      url.searchParams.set('rememberSettings', 'true');
      if (resume > 0) url.searchParams.set('t', String(Math.floor(resume)));
    }
    const state = {
      frame, key, origin: url.origin, resume, resuming: resume > 0, lastSaved: 0, ready: false,
    };
    players.set(modal, state);
    frames.set(frame.contentWindow, state);
    frame.src = url.toString();
  });

  document.addEventListener('hide.bs.modal', event => {
    const state = players.get(event.target);
    if (!state) return;
    savePosition(state);
    frames.delete(state.frame.contentWindow);
    players.delete(event.target);
    // Remove the browsing context even if the remote player ignores pause.
    const placeholder = state.frame.cloneNode(false);
    placeholder.src = 'about:blank';
    state.frame.replaceWith(placeholder);
  });

  window.addEventListener('pagehide', () => {
    for (const state of frames.values()) savePosition(state);
  });
})();
