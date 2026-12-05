(function () {
    function handleError(error) {
        if (window.MadarDashboardErrors) window.MadarDashboardErrors.handle(error);
    }

    function readResponse(response) {
        if (!response.ok) {
            var error = new Error('Dashboard request failed');
            error.status = response.status;
            throw error;
        }
        return response.json();
    }

    function read(kind) {
        return fetch('/api/settings/' + kind).then(function (response) {
            if (!response.ok) {
                var error = new Error('Settings request failed');
                error.status = response.status;
                throw error;
            }
            return response.json();
        });
    }

    function save(kind, value) {
        var headers = { 'Content-Type': 'application/json' };
        if (window.MadarDashboardAuth) {
            headers['X-CSRF-Token'] = window.MadarDashboardAuth.csrfToken;
        }
        return fetch('/api/settings/' + kind, {
            method: 'PUT',
            headers: headers,
            body: JSON.stringify(value)
        }).then(function (response) {
            if (!response.ok) {
                var error = new Error('Save failed');
                error.status = response.status;
                throw error;
            }
            return response.json();
        });
    }

    var contentForm = document.getElementById('contentWorkspace');
    if (contentForm) {
        read('content').then(function (content) {
            Array.from(contentForm.elements).forEach(function (element) {
                if (element.name && content[element.name] !== undefined) element.value = content[element.name];
            });
        }).catch(handleError);
        contentForm.addEventListener('submit', function (event) {
            event.preventDefault();
            read('content').then(function (content) {
                var next = Object.assign({}, content);
                Array.from(contentForm.elements).forEach(function (element) {
                    if (element.name) next[element.name] = element.value.trim();
                });
                return save('content', next);
            }).then(function () {
                contentForm.querySelector('.workspace-status').textContent = 'تم حفظ محتوى الصفحة في قاعدة البيانات بنجاح.';
            }).catch(function (error) {
                handleError(error);
                contentForm.querySelector('.workspace-status').textContent = 'تعذر حفظ محتوى الصفحة في قاعدة البيانات.';
            });
        });
    }

    var sectionsForm = document.getElementById('sectionsWorkspace');
    if (sectionsForm) {
        read('sections').then(function (sections) {
            Array.from(sectionsForm.elements).forEach(function (element) {
                if (element.name) {
                    element.checked = sections[element.name] === undefined ? true : sections[element.name] !== false;
                }
            });
        }).catch(handleError);
        sectionsForm.addEventListener('submit', function (event) {
            event.preventDefault();
            var next = {};
            Array.from(sectionsForm.elements).forEach(function (element) {
                if (element.name) next[element.name] = element.checked;
            });
            save('sections', next).then(function () {
                sectionsForm.querySelector('.workspace-status').textContent = 'تم حفظ إعدادات الأقسام في قاعدة البيانات بنجاح.';
            }).catch(function (error) {
                handleError(error);
                sectionsForm.querySelector('.workspace-status').textContent = 'تعذر حفظ إعدادات الأقسام.';
            });
        });
    }

    var appearanceForm = document.getElementById('appearanceWorkspace');
    if (appearanceForm) {
        read('content').then(function (appearance) {
            Array.from(appearanceForm.elements).forEach(function (element) {
                if (element.name && appearance[element.name] !== undefined) element.value = appearance[element.name];
            });
        }).catch(handleError);
        appearanceForm.addEventListener('submit', function (event) {
            event.preventDefault();
            read('content').then(function (appearance) {
                var next = Object.assign({}, appearance);
                Array.from(appearanceForm.elements).forEach(function (element) {
                    if (element.name) next[element.name] = element.value;
                });
                return save('content', next);
            }).then(function () {
                appearanceForm.querySelector('.workspace-status').textContent = 'تم حفظ الألوان ونمط الخط في قاعدة البيانات بنجاح.';
            }).catch(function (error) {
                handleError(error);
                appearanceForm.querySelector('.workspace-status').textContent = 'تعذر حفظ الألوان ونمط الخط.';
            });
        });
    }

    var mediaForm = document.getElementById('mediaWorkspace');
    if (mediaForm) {
        read('media').then(function (media) {
            Array.from(mediaForm.elements).forEach(function (element) {
                if (element.name && media[element.name] !== undefined) element.value = media[element.name];
            });
        }).catch(handleError);
        mediaForm.addEventListener('submit', function (event) {
            event.preventDefault();
            var next = {};
            Array.from(mediaForm.elements).forEach(function (element) {
                if (element.name) next[element.name] = element.value.trim();
            });
            save('media', next).then(function () {
                mediaForm.querySelector('.workspace-status').textContent = 'تم حفظ روابط الصور والوسائط في قاعدة البيانات بنجاح.';
            }).catch(function (error) {
                handleError(error);
                mediaForm.querySelector('.workspace-status').textContent = 'تعذر حفظ روابط الوسائط.';
            });
        });
    }

    fetch('/api/courses')
        .then(readResponse)
        .then(function (courses) {
            var courseViews = document.querySelectorAll('[data-dashboard-view="courses"], [data-dashboard-view="admin"]');
            courseViews.forEach(function (view) {
                var count = view.querySelector('.count-label');
                if (count) count.textContent = courses.length + ' برامج';
            });
        })
        .catch(handleError);

    function loadInquiries() {
        fetch('/api/inquiries')
        .then(readResponse)
        .then(function (inquiries) {
            var view = document.querySelector('[data-dashboard-view="inquiries"]');
            if (!view) return;
            var count = view.querySelector('.count-label');
            if (count) count.textContent = inquiries.length + ' استفسار';
            var empty = view.querySelector('.empty-state');
            if (empty) empty.style.display = inquiries.length ? 'none' : '';
            var tbody = view.querySelector('tbody');
            if (!tbody) return;
            tbody.innerHTML = inquiries.length ? inquiries.map(function (item) {
                var date = item.created_at ? new Date(item.created_at).toLocaleDateString('ar') : '';
                return '<tr><td>' + escapeHtml(item.name) + '</td><td>' + escapeHtml(item.email) + '</td><td>' + escapeHtml(item.phone) + '</td><td>' + escapeHtml(item.message) + '</td><td>' + date + '</td></tr>';
            }).join('') : '<tr><td colspan="5" class="text-center text-muted py-4">لا توجد بيانات حالياً</td></tr>';
        })
        .catch(handleError);
    }

    window.addEventListener('madar:authenticated', function () {
        if (window.MadarDashboardAuth &&
            window.MadarDashboardAuth.session.user.role === 'admin') {
            loadInquiries();
        }
    });

    function escapeHtml(value) {
        var div = document.createElement('div');
        div.textContent = value == null ? '' : String(value);
        return div.innerHTML;
    }
})();
