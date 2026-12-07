'use strict';

const filter = document.querySelector('#question-filter');
if (filter) {
    const cards = [...document.querySelectorAll('#question-bank details')];
    [...new Set(cards.map(card => card.dataset.domain))].sort((a, b) => a.localeCompare(b, 'tr'))
        .forEach(domain => filter.add(new Option(domain, domain)));
    const updateFilter = () => {
        cards.forEach(card => { card.hidden = Boolean(filter.value && card.dataset.domain !== filter.value); });
    };
    filter.addEventListener('change', updateFilter);
    if (location.hash === '#ot-guvenligi') {
        filter.value = 'OT güvenliği';
        updateFilter();
    }
}

const roles = {
    audit: ['BT denetimi', ['Bir kullanıcı erişim sürecini çiz.', 'Beş kurgu erişim kaydını politika ölçütüne göre değerlendir.', 'Bir bulgu yaz ve başka bir kişiye incelet.'], '/bt-denetimi-egitimi/'],
    risk: ['GRC ve risk', ['Bir iş sürecinin hedefi, sahibi ve bağımlılıklarını yaz.', 'Üç risk kaydı için etki ve işleme seçeneği belirle.', 'Yönetim için karar ve takip tarihi içeren bir özet hazırla.'], '/grc-egitimi/'],
    manager: ['Güvenlik yönetimi', ['İş hedefiyle ilişkili iki güvenlik hedefi yaz.', 'Bir güvenlik yatırımını alternatifleri ve kalan riskiyle karşılaştır.', 'Olay kararlarını ve eskalasyonu içeren masa başı egzersizi tasarla.'], '/cism-egitimi/'],
    ot: ['OT güvenliği', ['Bir üretim hattının işlev ve varlık envanterini kurgula.', 'Bakım erişimi için sorumlular ve geri alma ölçütü belirle.', 'Bir üretim kesintisi senaryosunu bakım ve işletme ekipleri açısından değerlendir.'], '/ot-guvenligi-bootcamp/']
};
const form = document.querySelector('[data-knowledge-tool]');
const result = document.querySelector('#tool-result');
const questionData = document.querySelector('#knowledge-questions');

function add(tag, text, parent = result) {
    const element = document.createElement(tag);
    element.textContent = text;
    parent.append(element);
    return element;
}

function training(role) {
    const link = add('a', roles[role][0] + ' için ilgili eğitim');
    link.href = roles[role][2];
    link.dataset.training = role;
}

function quiz(answers) {
    const questions = JSON.parse(questionData.textContent);
    const totals = new Map();
    const review = [];
    let score = 0;
    questions.forEach((q, index) => {
        const correct = Number(answers.get('q' + (index + 1))) === q.answer;
        const row = totals.get(q.domain) || {correct: 0, total: 0};
        row.total++;
        if (correct) { row.correct++; score++; }
        totals.set(q.domain, row);
        review.push(q.prompt + ' ' + (correct ? 'Doğru.' : 'Tekrar çalışın.') + ' ' + q.explanation);
    });
    add('h2', score + ' / ' + questions.length + ' doğru');
    const summary = add('ul', '');
    totals.forEach((row, domain) => add('li', domain + ' · ' + row.correct + '/' + row.total, summary));
    const detail = add('ol', '');
    review.forEach(line => add('li', line, detail));
}

form?.addEventListener('submit', event => {
    event.preventDefault();
    const data = new FormData(form);
    result.replaceChildren();
    if (questionData) {
        quiz(data);
        const course = document.querySelector('#tool-training-link');
        const link = add('a', course.textContent);
        link.href = course.href;
        link.dataset.training = form.dataset.knowledgeTool;
    } else if (form.dataset.knowledgeTool === 'kariyer-yol-haritasi') {
        const role = data.get('goal');
        const hours = Number(data.get('hours'));
        const weeks = Math.ceil(6 / hours);
        add('h2', roles[role][0] + ' · ' + (weeks * 3) + ' haftalık plan');
        add('p', data.get('level') === 'start'
            ? 'Her aşamanın başında terimleri bir sayfada özetleyin ve bir örnek üzerinden çalışın.'
            : 'Her çıktıyı mevcut deneyiminizle karşılaştırın ve varsayımlarınızı bir akranla gözden geçirin.');
        const steps = add('ol', '');
        roles[role][1].forEach((step, index) => add('li', 'Hafta ' + (1 + index * weeks) + (weeks > 1 ? '–' + ((index + 1) * weeks) : '') + ' · ' + step, steps));
        add('p', 'Haftalık ' + hours + ' saatin yarısını uygulamaya, kalanını okumaya ve geri bildirime ayırın.');
        training(role);
    } else {
        const scores = Object.keys(roles).map(role =>
            [role, data.getAll(role).reduce((sum, value) => sum + Number(value), 0)]
        ).sort((a, b) => b[1] - a[1]);
        add('h2', 'Rol tercihlerinize göre keşif önerileri');
        const list = add('ul', '');
        scores.forEach(([role, score]) => add('li', roles[role][0] + ' · ' + score + '/10', list));
        scores.filter(row => row[1] === scores[0][1]).forEach(([role]) => {
            add('p', roles[role][0] + ' için ilk uygulama. ' + roles[role][1][0]);
            training(role);
        });
        add('p', 'Bu öz değerlendirme ilginizi yansıtır. Rolü tanımak için önerilen uygulamaları deneyebilirsiniz.');
    }
    result.hidden = false;
    result.focus();
});
