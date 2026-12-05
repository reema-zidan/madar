(function () {
    var view = document.querySelector('[data-dashboard-view="users"]');
    if (!view) return;

    var workspace = view.querySelector('[data-users-workspace]');
    var authenticatedAs = view.querySelector('[data-authenticated-as]');
    var count = view.querySelector('[data-users-count]');
    var status = view.querySelector('[data-users-status]');
    var error = view.querySelector('[data-users-error]');
    var empty = view.querySelector('[data-users-empty]');
    var list = view.querySelector('[data-users-list]');
    var createForm = view.querySelector('[data-user-create]');
    window.MadarDashboardAuth = window.MadarDashboardAuth || { csrfToken: '' };
    var csrfToken = window.MadarDashboardAuth.csrfToken || '';
    var currentUserId = null;
    var roleLabels = { admin: 'مدير', editor: 'محرر', member: 'عضو' };
    var statusLabels = { active: 'نشط', inactive: 'غير نشط' };
    function request(url, options) {
        options = options || {};
        var headers = Object.assign({}, options.headers || {});
        if (options.body) headers['Content-Type'] = 'application/json';
        if (csrfToken && options.method && options.method !== 'GET') {
            headers['X-CSRF-Token'] = csrfToken;
        }

        return fetch(url, Object.assign({}, options, {
            headers: headers,
            credentials: 'same-origin'
        })).catch(function (error) {
            if (window.MadarDashboardErrors) window.MadarDashboardErrors.handle(error);
            throw error;
        }).then(function (response) {
            return response.json().catch(function () {
                var error = new Error('تعذر الاتصال بخدمة الإدارة. شغّل الخادم عبر py server.py وافتح http://127.0.0.1:3000/dashboard/.');
                error.status = 503;
                if (window.MadarDashboardErrors) window.MadarDashboardErrors.handle(error);
                throw error;
            }).then(function (data) {
                if (!response.ok) {
                    if (window.MadarDashboardErrors) window.MadarDashboardErrors.redirect(response.status);
                    if (response.status === 401) {
                        throw new Error(url === '/api/auth/login'
                            ? 'البريد الإلكتروني أو كلمة المرور غير صحيحين.'
                            : 'انتهت الجلسة. سجّل الدخول مجدداً.');
                    }
                    if (response.status === 403) throw new Error(data.error === 'Current password is incorrect' ? 'كلمة المرور الحالية غير صحيحة.' : 'ليس لديك صلاحية لتنفيذ هذا الإجراء.');
                    if (response.status === 409) {
                        if (data.error === 'Email address is already in use') throw new Error('هذا البريد الإلكتروني مستخدم بالفعل.');
                        if (data.error === 'Administrator setup is already complete') throw new Error('تم إعداد حساب المدير مسبقاً. سجّل الدخول.');
                        throw new Error('تعذر تنفيذ الإجراء. تأكد من وجود مدير نشط آخر قبل تغيير هذا الحساب.');
                    }
                    if (response.status === 429) throw new Error('محاولات كثيرة. انتظر قليلاً ثم حاول مجدداً.');
                    if (response.status === 400) throw new Error(localizeError(data.error));
                    throw new Error('تعذر إكمال الطلب. حاول مجدداً.');
                }
                return data;
            });
        });
    }

    function localizeError(message) {
        if (message && message.indexOf('12-128') !== -1) return 'يجب أن تتكون كلمة المرور من 12 إلى 128 حرفاً.';
        if (message && message.indexOf('email') !== -1) return 'أدخل بريداً إلكترونياً صالحاً.';
        if (message && message.indexOf('Name') !== -1) return 'أدخل اسماً صحيحاً للمستخدم.';
        if (message && message.indexOf('administrator account must have a password') !== -1) return 'عيّن كلمة مرور لهذا الحساب قبل منحه دور المدير.';
        return 'تحقق من البيانات المدخلة ثم حاول مجدداً.';
    }

    function redirectToLogin() {
        window.location.replace('login.html?next=users');
    }

    function startWorkspace(session) {
        csrfToken = session.csrfToken;
        window.MadarDashboardAuth.csrfToken = csrfToken;
        window.MadarDashboardAuth.session = session;
        currentUserId = session.user.id;
        authenticatedAs.textContent = 'مسجّل الدخول: ' + session.user.name;
        workspace.hidden = false;
        loadUsers();
    }

    function checkSession() {
        request('/api/auth/session').then(function (session) {
            if (session.authenticated) {
                if (session.user.role === 'admin') startWorkspace(session);
            } else {
                redirectToLogin();
            }
        }).catch(function (requestError) {
            error.textContent = requestError.message;
            error.hidden = false;
        });
    }

    view.querySelector('[data-logout]').addEventListener('click', function () {
        request('/api/auth/logout', { method: 'POST' }).then(function () {
            window.MadarDashboardAuth.csrfToken = '';
            window.location.replace('login.html');
        }).catch(function (requestError) {
            if (requestError.message.indexOf('انتهت الجلسة') === 0) {
                redirectToLogin();
                return;
            }
            setMessage(status, requestError.message, true);
        });
    });

    view.querySelector('[data-add-user]').addEventListener('click', function () {
        createForm.hidden = !createForm.hidden;
        if (!createForm.hidden) createForm.elements.name.focus();
    });

    view.querySelector('[data-cancel-create]').addEventListener('click', function () {
        createForm.reset();
        createForm.hidden = true;
    });

    createForm.addEventListener('submit', function (event) {
        event.preventDefault();
        var data = new FormData(createForm);
        setBusy(createForm, true);
        request('/api/users', {
            method: 'POST',
            body: JSON.stringify({
                name: data.get('name'),
                email: data.get('email'),
                role: data.get('role'),
                status: data.get('status'),
                password: data.get('password')
            })
        }).then(function () {
            createForm.reset();
            createForm.hidden = true;
            setMessage(status, 'تم إنشاء المستخدم بنجاح.', false);
            return loadUsers();
        }).catch(function (requestError) {
            setMessage(status, requestError.message, true);
        }).finally(function () {
            setBusy(createForm, false);
        });
    });

    function loadUsers() {
        error.hidden = true;
        return request('/api/users').then(function (users) {
            if (!Array.isArray(users)) throw new Error('استجابة المستخدمين غير صالحة.');
            count.textContent = users.length + ' مستخدم';
            empty.hidden = users.length > 0;
            list.replaceChildren();
            users.forEach(function (user) {
                list.appendChild(createUserCard(user));
            });
        }).catch(function (requestError) {
            if (requestError.message.indexOf('انتهت الجلسة') === 0) {
                csrfToken = '';
                redirectToLogin();
                return;
            }
            error.textContent = requestError.message;
            error.hidden = false;
        });
    }

    function createUserCard(user) {
        var card = document.createElement('article');
        card.className = 'user-card';

        var heading = document.createElement('div');
        heading.className = 'user-card-heading';
        var identity = document.createElement('div');
        var badge = document.createElement('span');
        badge.className = 'status-badge';
        badge.textContent = roleLabels[user.role] || user.role;
        var title = document.createElement('h3');
        title.textContent = user.name;
        identity.appendChild(badge);
        identity.appendChild(title);
        var meta = document.createElement('small');
        meta.className = 'user-meta';
        meta.textContent = user.email + ' · أُضيف في ' + formatDate(user.created_at);
        heading.appendChild(identity);
        heading.appendChild(meta);

        var form = document.createElement('form');
        form.className = 'user-form';
        var fields = document.createElement('div');
        fields.className = 'user-form-grid';
        var nameInput = addField(fields, 'الاسم', 'name', 'text', user.name);
        nameInput.required = true;
        nameInput.maxLength = 255;
        var emailInput = addField(fields, 'البريد الإلكتروني', 'email', 'email', user.email);
        emailInput.required = true;
        emailInput.maxLength = 320;
        var roleSelect = addSelect(fields, 'الدور', 'role', roleLabels, user.role);
        var statusSelect = addSelect(fields, 'الحالة', 'status', statusLabels, user.status);
        var passwordInput = addField(fields, 'كلمة مرور جديدة (اختياري، 12 حرفاً على الأقل)', 'password', 'password', '');
        passwordInput.autocomplete = 'new-password';
        passwordInput.minLength = 12;
        passwordInput.maxLength = 128;
        passwordInput.placeholder = 'اتركها فارغة دون تغيير';

        if (user.id === currentUserId) {
            var currentPasswordInput = addField(fields, 'كلمة المرور الحالية لتغيير كلمة مرورك', 'current_password', 'password', '');
            currentPasswordInput.autocomplete = 'current-password';
            currentPasswordInput.maxLength = 128;
        }

        form.appendChild(fields);
        var actions = document.createElement('div');
        actions.className = 'user-card-actions';
        actions.appendChild(makeButton('حفظ البيانات', 'btn btn-primary user-primary-button', 'submit', 'save'));
        actions.appendChild(makeButton('تغيير كلمة المرور', 'btn btn-outline-secondary', 'submit', 'password'));
        var deleteButton = makeButton('حذف', 'btn btn-outline-danger', 'button');
        deleteButton.dataset.deleteUser = '';
        deleteButton.addEventListener('click', function () {
            if (!window.confirm('هل تريد حذف حساب ' + user.name + '؟ لا يمكن التراجع عن هذا الإجراء.')) return;
            deleteButton.disabled = true;
            request('/api/users/' + user.id, { method: 'DELETE' }).then(function () {
                setMessage(status, 'تم حذف المستخدم.', false);
                return loadUsers();
            }).catch(function (requestError) {
                setMessage(status, requestError.message, true);
            }).finally(function () {
                deleteButton.disabled = false;
            });
        });
        actions.appendChild(deleteButton);
        form.appendChild(actions);

        form.addEventListener('submit', function (event) {
            event.preventDefault();
            var action = event.submitter ? event.submitter.value : 'save';
            var password = passwordInput.value;
            if (action === 'password' && !password) {
                setMessage(status, 'أدخل كلمة المرور الجديدة أولاً.', true);
                passwordInput.focus();
                return;
            }
            var payload = {
                name: nameInput.value,
                email: emailInput.value,
                role: roleSelect.value,
                status: statusSelect.value,
                password: action === 'password' ? password : ''
            };
            if (user.id === currentUserId && action === 'password') {
                payload.current_password = form.elements.current_password.value;
            }
            setBusy(form, true);
            request('/api/users/' + user.id, {
                method: 'PUT',
                body: JSON.stringify(payload)
            }).then(function () {
                setMessage(status, action === 'password' ? 'تم تغيير كلمة المرور.' : 'تم حفظ بيانات المستخدم.', false);
                return loadUsers();
            }).catch(function (requestError) {
                setMessage(status, requestError.message, true);
            }).finally(function () {
                setBusy(form, false);
            });
        });

        card.appendChild(heading);
        card.appendChild(form);
        return card;
    }

    function addField(container, labelText, name, type, value) {
        var label = document.createElement('label');
        label.className = 'user-field';
        label.textContent = labelText;
        var input = document.createElement('input');
        input.className = 'form-control';
        input.name = name;
        input.type = type;
        input.value = value;
        label.appendChild(input);
        container.appendChild(label);
        return input;
    }

    function addSelect(container, labelText, name, options, selected) {
        var label = document.createElement('label');
        label.className = 'user-field';
        label.textContent = labelText;
        var select = document.createElement('select');
        select.className = 'form-select';
        select.name = name;
        Object.keys(options).forEach(function (value) {
            var option = document.createElement('option');
            option.value = value;
            option.textContent = options[value];
            option.selected = value === selected;
            select.appendChild(option);
        });
        label.appendChild(select);
        container.appendChild(label);
        return select;
    }

    function makeButton(text, className, type, value) {
        var button = document.createElement('button');
        button.type = type;
        button.className = className;
        button.textContent = text;
        if (value) button.value = value;
        return button;
    }

    function setBusy(element, busy) {
        element.querySelectorAll('button').forEach(function (button) {
            button.disabled = busy;
        });
    }

    function setMessage(element, message, isError) {
        element.textContent = message || '';
        element.classList.toggle('is-error', Boolean(isError));
    }

    function formatDate(value) {
        var date = value ? new Date(value) : null;
        return date && !isNaN(date.getTime()) ? date.toLocaleDateString('ar') : '';
    }

    checkSession();
})();
