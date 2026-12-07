(() => {
    'use strict';
    const {measurementId: id, analyticsConsent} = document.currentScript.dataset;
    const disable = 'ga-disable-' + id;
    let allowed = false;
    let tagLoaded = false;
    const locationUrl = new URL(location.pathname, location.origin);
    let referrer = '';
    try { referrer = new URL(document.referrer).origin + '/'; } catch {}
    const viewed = new Set();
    const trainingIds = ['bootcamp', 'grc-yogun-egitim', 'cisa-bootcamp', 'cism-bootcamp', 'ot-guvenligi-bootcamp'];
    let observer;

    function gtag() { window.dataLayer.push(arguments); }

    function send(name, values = {}) {
        if (!allowed) return;
        gtag('event', name, {...values, send_to: id, page_location: locationUrl.href,
            page_referrer: referrer, page_title: document.title});
    }

    function trackTraining(program) {
        if (!allowed || viewed.has(program)) return;
        viewed.add(program);
        send('training_view', {program_id: program});
    }

    function applyConsent(analytics) {
        if (allowed === analytics) return;
        allowed = analytics;
        window[disable] = !allowed;
        if (!allowed) {
            observer?.disconnect();
            gtag('consent', 'update', {analytics_storage: 'denied'});
            return;
        }
        window.dataLayer ||= [];
        if (!tagLoaded) {
            gtag('consent', 'default', {analytics_storage: 'granted', ad_storage: 'denied',
                ad_user_data: 'denied', ad_personalization: 'denied'});
            gtag('js', new Date());
            gtag('config', id, {send_page_view: false, allow_google_signals: false,
                allow_ad_personalization_signals: false, page_location: locationUrl.href,
                page_referrer: referrer});
            const script = document.createElement('script');
            script.async = true;
            script.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(id);
            document.head.append(script);
            tagLoaded = true;
            send('page_view');
        } else {
            gtag('consent', 'update', {analytics_storage: 'granted'});
        }
        if (location.pathname === '/ot-guvenligi-bootcamp/') trackTraining('ot-guvenligi-bootcamp');
        const sections = trainingIds.map(key => document.getElementById(key)).filter(Boolean);
        if ('IntersectionObserver' in window) {
            observer = new IntersectionObserver(entries => entries.forEach(entry => {
                if (!entry.isIntersecting) return;
                trackTraining(entry.target.id);
                observer.unobserve(entry.target);
            }), {rootMargin: '0px 0px -35% 0px'});
            sections.forEach(section => observer.observe(section));
        }
    }

    document.addEventListener('grc:cookie-choice', event => applyConsent(event.detail.analytics === true));
    document.addEventListener('click', event => {
        const link = event.target.closest('a[href]');
        if (!link) return;
        const target = new URL(link.href, location.origin);
        if (['skool.com', 'www.skool.com'].includes(target.hostname)) send('skool_click');
        const fragment = target.hash.slice(1);
        if (link.hasAttribute('data-training') || (target.origin === location.origin && trainingIds.includes(fragment))) {
            send('training_click', {program_id: link.dataset.training || fragment || 'ot-guvenligi-bootcamp'});
        }
    });
    applyConsent(analyticsConsent === 'true');
})();
