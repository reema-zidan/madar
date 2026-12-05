(function () {
    var permissions = {
        admin: ['admin', 'overview', 'content', 'sections', 'appearance', 'media', 'courses', 'inquiries', 'users', 'profile'],
        editor: ['admin', 'overview', 'content', 'sections', 'media', 'courses', 'profile'],
        member: ['admin', 'overview', 'content', 'courses', 'profile']
    };
    var match = window.location.hash.match(/^#view-(.+)$/);
    var requestedRoute = match ? match[1] : 'overview';
    var route = Object.keys(permissions).some(function (role) {
        return permissions[role].indexOf(requestedRoute) !== -1;
    }) ? requestedRoute : 'overview';

    function redirectToLogin() {
        window.location.replace('login.html?next=' + encodeURIComponent(route));
    }

    function showUnavailableError(status) {
        if (window.MadarDashboardErrors) {
            window.MadarDashboardErrors.redirect(status || 503);
        } else {
            window.location.replace('error.html?code=' + (status || 503));
        }
    }

    function applyRole(session) {
        var role = session.user.role;
        var allowed = permissions[role] || [];
        var current = window.location.hash.match(/^#view-(.+)$/);
        if (current && allowed.indexOf(current[1]) === -1) {
            window.history.replaceState(null, '', '#view-overview');
        }

        document.querySelectorAll('.dashboard-nav').forEach(function (nav) {
            if (!nav.querySelector('[data-dashboard-route="profile"]')) {
                var profileLink = document.createElement('a');
                profileLink.className = 'dashboard-nav-link';
                profileLink.href = '#view-profile';
                profileLink.dataset.dashboardRoute = 'profile';
                profileLink.innerHTML = '<i class="fa-solid fa-user" aria-hidden="true"></i><span>حسابي</span>';
                nav.appendChild(profileLink);
            }
        });

        document.querySelectorAll('[data-dashboard-route]').forEach(function (link) {
            if (allowed.indexOf(link.dataset.dashboardRoute) === -1) link.hidden = true;
        });
        document.querySelectorAll('[data-dashboard-view]').forEach(function (view) {
            if (allowed.indexOf(view.dataset.dashboardView) === -1) view.hidden = true;
        });

        document.querySelectorAll('.sidebar-footer').forEach(function (footer) {
            var name = footer.querySelector('strong');
            var detail = footer.querySelector('small');
            var avatar = footer.querySelector('.admin-avatar');
            if (name) name.textContent = session.user.name;
            if (detail) detail.textContent = { admin: 'مدير', editor: 'محرر', member: 'عضو' }[role] || '';
            if (avatar) avatar.textContent = session.user.name.slice(0, 1);
        });

        if (role === 'member') {
            document.querySelectorAll('#contentEditor, #contentWorkspace, #sectionsWorkspace').forEach(function (form) {
                Array.from(form.elements).forEach(function (element) {
                    element.disabled = true;
                });
            });
            document.querySelectorAll('#contentEditor .editor-actions, #contentWorkspace .workspace-actions, #sectionsWorkspace .workspace-actions').forEach(function (actions) {
                actions.hidden = true;
            });
        }
    }

    document.addEventListener('click', function (event) {
        var link = event.target.closest('a[data-dashboard-route]');
        if (!link || !window.MadarDashboardAuth) return;
        var allowed = permissions[window.MadarDashboardAuth.session.user.role] || [];
        if (allowed.indexOf(link.dataset.dashboardRoute) === -1) {
            event.preventDefault();
        }
    }, true);

    window.addEventListener('hashchange', function () {
        if (!window.MadarDashboardAuth) return;
        var current = window.location.hash.match(/^#view-(.+)$/);
        var allowed = permissions[window.MadarDashboardAuth.session.user.role] || [];
        if (!current || allowed.indexOf(current[1]) === -1) {
            window.history.replaceState(null, '', '#view-overview');
        }
    });

    fetch('/api/auth/session', { credentials: 'same-origin', cache: 'no-store' })
        .then(function (response) {
            if (!response.ok) {
                if (response.status === 401) {
                    redirectToLogin();
                    return null;
                }
                showUnavailableError(response.status);
                return null;
            }
            return response.json();
        })
        .then(function (session) {
            if (!session) return;
            if (!session.authenticated) {
                redirectToLogin();
                return;
            }
            window.MadarDashboardAuth = {
                csrfToken: session.csrfToken,
                session: session
            };
            applyRole(session);
            document.documentElement.classList.remove('dashboard-auth-pending');
            window.dispatchEvent(new Event('madar:authenticated'));
        })
        .catch(function () {
            showUnavailableError(503);
        });
})();
