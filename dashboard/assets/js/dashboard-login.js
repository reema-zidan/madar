(function () {
    var title = document.querySelector('[data-auth-title]');
    var description = document.querySelector('[data-auth-description]');
    var loginForm = document.querySelector('[data-login-form]');
    var setupForm = document.querySelector('[data-setup-form]');
    var setupNotice = document.querySelector('[data-setup-notice]');
    var status = document.querySelector('[data-auth-status]');
    var permissions = {
        admin: ['admin', 'overview', 'content', 'sections', 'appearance', 'media', 'courses', 'inquiries', 'users', 'profile'],
        editor: ['admin', 'overview', 'content', 'sections', 'media', 'courses', 'profile'],
        member: ['admin', 'overview', 'content', 'courses', 'profile']
    };

    function destination(user) {
        var requested = new URLSearchParams(window.location.search).get('next');
        var allowed = permissions[user && user.role] || permissions.admin;
        var route = allowed.indexOf(requested) !== -1 ? requested : 'overview';
        return 'index.html#view-' + route;
    }

    function showError(message, statusCode) {
        status.textContent = message;
        status.classList.add('is-error');
        var exampleLink = document.querySelector('.dashboard-error-examples');
        exampleLink.href = 'error.html?preview=' + (statusCode || '400');
        exampleLink.hidden = false;
    }

    function request(url, body) {
        return fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'same-origin',
            body: JSON.stringify(body)
        }).then(function (response) {
            return response.json().catch(function () {
                var error = new Error('تعذر الاتصال بالخادم. شغّل المشروع عبر py server.py.');
                error.status = 503;
                throw error;
            }).then(function (data) {
                function fail(message) {
                    var error = new Error(message);
                    error.status = response.status;
                    throw error;
                }
                if (!response.ok) {
                    if (response.status === 401) fail('البريد الإلكتروني أو كلمة المرور غير صحيحين.');
                    if (response.status === 403) fail('الإعداد الأول متاح من هذا الجهاز فقط.');
                    if (response.status === 409) {
                        if (data.error === 'Email address is already in use') fail('هذا البريد الإلكتروني مستخدم بالفعل.');
                        fail('تم إعداد حساب المدير مسبقاً. سجّل الدخول.');
                    }
                    if (response.status === 429) fail('محاولات كثيرة. انتظر قليلاً ثم حاول مجدداً.');
                    if (response.status === 400 && data.error && data.error.indexOf('12-128') !== -1) {
                        fail('يجب أن تتكون كلمة المرور من 12 إلى 128 حرفاً.');
                    }
                    fail('تحقق من البيانات المدخلة ثم حاول مجدداً.');
                }
                return data;
            });
        });
    }

    function redirectToDashboard(session) {
        window.location.replace(destination(session && session.user));
    }

    function showLogin(setupRequired) {
        title.textContent = 'تسجيل الدخول';
        description.textContent = 'أدخل بيانات حسابك للمتابعة.';
        loginForm.hidden = false;
        setupForm.hidden = !setupRequired;
        setupNotice.hidden = !setupRequired;
    }

    loginForm.addEventListener('submit', function (event) {
        event.preventDefault();
        status.textContent = '';
        status.classList.remove('is-error');
        var form = new FormData(loginForm);
        request('/api/auth/login', {
            email: form.get('email'),
            password: form.get('password')
        }).then(redirectToDashboard).catch(function (error) {
            if (error.status >= 500 || !error.status) {
                window.location.assign('error.html?code=503&return=login');
                return;
            }
            showError(error.message, error.status || '401');
        });
    });

    setupForm.addEventListener('submit', function (event) {
        event.preventDefault();
        status.textContent = '';
        status.classList.remove('is-error');
        var form = new FormData(setupForm);
        request('/api/auth/setup', {
            name: form.get('name'),
            email: form.get('email'),
            password: form.get('password')
        }).then(redirectToDashboard).catch(function (error) {
            if (error.status >= 500 || !error.status) {
                window.location.assign('error.html?code=503&return=login');
                return;
            }
            showError(error.message, error.status || '400');
        });
    });

    fetch('/api/auth/session', { credentials: 'same-origin', cache: 'no-store' })
        .then(function (response) {
            if (!response.ok) {
                var error = new Error('تعذر تحميل حالة تسجيل الدخول.');
                error.status = response.status;
                throw error;
            }
            return response.json();
        })
        .then(function (session) {
            if (session.authenticated) {
                redirectToDashboard(session);
            } else {
                showLogin(session.setupRequired);
            }
        })
        .catch(function (error) {
            if (window.MadarDashboardErrors) {
                window.MadarDashboardErrors.redirect(error.status || 503, 'login');
            } else {
                title.textContent = 'تعذر الاتصال بالخادم';
                description.textContent = '';
                showError(error.message, '503');
            }
        });
})();
