(function () {
    var scenarios = {
        '400': {
            title: 'البيانات المدخلة غير صالحة',
            message: 'راجع الحقول المطلوبة وصيغة البيانات ثم أعد المحاولة.',
            example: 'إرسال نموذج ناقص أو بريد إلكتروني غير صالح.'
        },
        '401': {
            title: 'يلزم تسجيل الدخول',
            message: 'انتهت الجلسة أو لم يتم تسجيل الدخول. سجّل الدخول للمتابعة.',
            example: 'فتح صفحة محمية بعد انتهاء الجلسة.'
        },
        '403': {
            title: 'ليس لديك صلاحية',
            message: 'حسابك لا يملك الإذن لتنفيذ هذا الإجراء.',
            example: 'محاولة عضو فتح إدارة المستخدمين أو حفظ إعدادات الموقع.'
        },
        '404': {
            title: 'الصفحة غير موجودة',
            message: 'تعذر العثور على الصفحة المطلوبة. تحقق من الرابط.',
            example: 'فتح dashboard/missing-page.html.'
        },
        '409': {
            title: 'تعارض في البيانات',
            message: 'يتعارض هذا الإجراء مع بيانات موجودة أو مع قواعد النظام.',
            example: 'إنشاء مستخدم ببريد مستخدم مسبقاً أو حذف آخر مدير نشط.'
        },
        '413': {
            title: 'حجم الطلب أكبر من المسموح',
            message: 'قلّل حجم البيانات المرسلة ثم حاول مرة أخرى.',
            example: 'إرسال طلب JSON يتجاوز الحد المسموح به.'
        },
        '429': {
            title: 'محاولات كثيرة',
            message: 'تم إيقاف الطلبات مؤقتاً. انتظر قليلاً ثم أعد المحاولة.',
            example: 'إجراء محاولات تسجيل دخول فاشلة أكثر من الحد المسموح.'
        },
        '500': {
            title: 'حدث خطأ داخلي',
            message: 'واجه الخادم مشكلة أثناء معالجة الطلب. حاول مجدداً بعد قليل.',
            example: 'فشل غير متوقع أثناء تنفيذ طلب في الخادم.'
        },
        '503': {
            title: 'الخدمة غير متاحة',
            message: 'تعذر الاتصال بالخادم. تحقق من تشغيل py server.py واتصال الشبكة.',
            example: 'إيقاف الخادم أو فصل الشبكة أثناء تحميل لوحة التحكم.'
        }
    };

    var params = new URLSearchParams(window.location.search);
    var isPreview = params.has('preview');
    var requestedCode = isPreview ? params.get('preview') : params.get('code');
    var code = Object.prototype.hasOwnProperty.call(scenarios, requestedCode) ? requestedCode : '404';
    var scenario = scenarios[code];
    var details = document.querySelector('.dashboard-error-scenarios');
    var scenarioSelect = document.querySelector('[data-error-scenario]');
    var previewLink = document.querySelector('[data-error-preview-link]');
    var retryButton = document.querySelector('[data-error-retry]');
    var loginLink = document.querySelector('[data-error-login]');
    var dashboardLink = document.querySelector('[data-error-dashboard]');

    document.title = scenario.title + ' | مدار تك';
    document.querySelector('[data-error-code]').textContent = 'HTTP ' + code;
    document.querySelector('[data-error-title]').textContent = scenario.title;
    document.querySelector('[data-error-message]').textContent = scenario.message;

    Object.keys(scenarios).forEach(function (status) {
        var option = document.createElement('option');
        option.value = status;
        option.textContent = status + ' — ' + scenarios[status].title;
        option.selected = status === code;
        scenarioSelect.appendChild(option);

        var item = document.createElement('li');
        item.textContent = status + ': ' + scenarios[status].example;
        document.querySelector('[data-error-scenario-list]').appendChild(item);
    });

    if (isPreview) {
        details.open = true;
        retryButton.hidden = true;
    } else {
        previewLink.hidden = true;
    }

    if (code === '401') {
        loginLink.hidden = false;
        dashboardLink.hidden = true;
    }

    scenarioSelect.addEventListener('change', function () {
        previewLink.href = '?preview=' + encodeURIComponent(scenarioSelect.value);
    });

    retryButton.addEventListener('click', function () {
        window.history.back();
    });

    if (params.get('return') === 'login') {
        loginLink.hidden = false;
        dashboardLink.hidden = true;
    }
})();
