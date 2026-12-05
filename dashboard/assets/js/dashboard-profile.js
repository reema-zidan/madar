(function () {
    var form = document.getElementById('profileForm');
    if (!form) return;

    var status = document.querySelector('[data-profile-status]');
    var role = document.querySelector('[data-profile-role]');
    var roleLabels = { admin: 'مدير', editor: 'محرر', member: 'عضو' };

    function showMessage(message, isError) {
        status.textContent = message;
        status.classList.toggle('is-error', Boolean(isError));
    }

    function handleError(error) {
        if (window.MadarDashboardErrors) window.MadarDashboardErrors.handle(error);
    }

    function loadProfile() {
        var auth = window.MadarDashboardAuth;
        if (!auth) return;
        fetch('/api/users/me', { credentials: 'same-origin', cache: 'no-store' })
            .then(function (response) {
                if (!response.ok) {
                    var error = new Error('تعذر تحميل بيانات الحساب.');
                    error.status = response.status;
                    throw error;
                }
                return response.json();
            })
            .then(function (user) {
                form.elements.name.value = user.name;
                form.elements.email.value = user.email;
                role.textContent = roleLabels[user.role] || user.role;
            })
            .catch(function (error) {
                handleError(error);
                showMessage(error.message, true);
            });
    }

    window.addEventListener('madar:authenticated', loadProfile);
    if (window.MadarDashboardAuth) loadProfile();

    form.addEventListener('submit', function (event) {
        event.preventDefault();
        var auth = window.MadarDashboardAuth;
        var password = form.elements.password.value;
        var currentPassword = form.elements.current_password.value;
        if (password && !currentPassword) {
            showMessage('أدخل كلمة المرور الحالية لتغيير كلمة المرور.', true);
            return;
        }

        var submit = form.querySelector('[type="submit"]');
        submit.disabled = true;
        showMessage('', false);
        fetch('/api/users/me', {
            method: 'PUT',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRF-Token': auth ? auth.csrfToken : ''
            },
            body: JSON.stringify({
                name: form.elements.name.value,
                email: form.elements.email.value,
                current_password: currentPassword,
                password: password
            })
        }).then(function (response) {
            return response.json().catch(function () {
                throw new Error('تعذر الاتصال بخدمة الحساب.');
            }).then(function (data) {
                if (!response.ok) {
                    var error = new Error(data.error || 'تعذر حفظ بيانات الحساب.');
                    error.status = response.status;
                    throw error;
                }
                return data;
            });
        }).then(function (result) {
            if (auth && auth.session.user) {
                auth.session.user.name = result.user.name;
                auth.session.user.email = result.user.email;
            }
            document.querySelectorAll('.sidebar-footer strong').forEach(function (name) {
                name.textContent = result.user.name;
            });
            form.elements.current_password.value = '';
            form.elements.password.value = '';
            if (result.passwordChanged) {
                showMessage('تم تغيير كلمة المرور. سجّل الدخول مجدداً.', false);
                window.setTimeout(function () {
                    window.location.replace('login.html');
                }, 700);
            } else {
                showMessage('تم حفظ بيانات الحساب بنجاح.', false);
            }
        }).catch(function (error) {
            handleError(error);
            showMessage(error.message, true);
        }).finally(function () {
            submit.disabled = false;
        });
    });

    document.querySelector('[data-profile-logout]').addEventListener('click', function (event) {
        var auth = window.MadarDashboardAuth;
        var button = event.currentTarget;
        button.disabled = true;
        fetch('/api/auth/logout', {
            method: 'POST',
            credentials: 'same-origin',
            headers: { 'X-CSRF-Token': auth ? auth.csrfToken : '' }
        }).then(function (response) {
            if (!response.ok) {
                var error = new Error('تعذر تسجيل الخروج. حاول مجدداً.');
                error.status = response.status;
                throw error;
            }
            window.location.replace('login.html');
        }).catch(function (error) {
            button.disabled = false;
            handleError(error);
            showMessage(error.message, true);
        });
    });
})();
