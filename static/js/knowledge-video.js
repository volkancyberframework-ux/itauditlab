document.querySelector('[data-embed]')?.addEventListener('click', event => {
    const container = event.currentTarget.parentElement;
    const id = container.dataset.video;
    if (!/^[\w-]{11}$/.test(id)) return;
    const frame = document.createElement('iframe');
    frame.title = 'İlgili YouTube videosu';
    frame.src = 'https://www.youtube-nocookie.com/embed/' + id;
    frame.allowFullscreen = true;
    container.replaceWith(frame);
    frame.focus();
});
