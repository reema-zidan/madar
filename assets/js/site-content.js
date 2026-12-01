(function () {
    async function loadSettings(kind) {
        var response = await fetch('/api/settings/' + kind);
        if (!response.ok) throw new Error('Failed to load ' + kind);
        return response.json();
    }

    Promise.all([
        loadSettings('content'),
        loadSettings('sections'),
        loadSettings('media')
    ]).then(function (results) {
        var content = results[0];
        var sections = results[1];
        var media = results[2];

        document.querySelectorAll('[data-cms]').forEach(function (element) {
            var key = element.getAttribute('data-cms');
            if (content[key]) element.textContent = content[key];
        });
        if (content.primaryColor) document.documentElement.style.setProperty('--oxford-blue', content.primaryColor);
        if (content.accentColor) document.documentElement.style.setProperty('--fresh-lime', content.accentColor);
        if (content.backgroundColor) document.documentElement.style.setProperty('--pale-silver', content.backgroundColor);
        if (content.fontFamily) document.body.style.fontFamily = content.fontFamily;

        var sectionSelectors = {
            navbar: '.navbar',
            hero: '#hero',
            about: '#about',
            services: '#services',
            programs: '#programs',
            howWeWork: '#how-we-work',
            whyMadar: '#why-madar',
            footer: 'footer'
        };
        Object.keys(sectionSelectors).forEach(function (key) {
            if (sections[key] === false) {
                document.querySelectorAll(sectionSelectors[key]).forEach(function (element) {
                    element.style.display = 'none';
                });
            }
        });

        if (media.logo) {
            document.querySelectorAll('.brand-logo, .footer-brand-logo, .dashboard-brand-logo').forEach(function (element) {
                element.src = media.logo;
            });
        }
        var heroImages = document.querySelectorAll('.hero-slide-image');
        if (heroImages[0] && media.hero1) heroImages[0].src = media.hero1;
        if (heroImages[1] && media.hero2) heroImages[1].src = media.hero2;
        if (heroImages[2] && media.hero3) heroImages[2].src = media.hero3;
    }).catch(function (error) {
        console.warn('تعذر تحميل إعدادات الموقع من قاعدة البيانات.', error);
    });
})();
