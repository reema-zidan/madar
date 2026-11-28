(function () {
    var views = new Map();
    document.querySelectorAll('[data-dashboard-view]').forEach(function (view) {
        views.set(view.dataset.dashboardView, view);
    });

    function routeFromHash() {
        var match = window.location.hash.match(/^#view-(.+)$/);
        return match && views.has(match[1]) ? match[1] : 'overview';
    }

    function showView(route) {
        var activeView = views.get(route) || views.get('overview');
        views.forEach(function (view) {
            view.hidden = view !== activeView;
        });
        document.title = activeView.dataset.pageTitle + ' | مدار تك';
    }

    document.addEventListener('click', function (event) {
        var link = event.target.closest('a[data-dashboard-route]');
        if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;

        var route = link.dataset.dashboardRoute;
        if (!views.has(route)) return;

        event.preventDefault();
        window.history.pushState(null, '', '#view-' + route);
        showView(route);
    });

    window.addEventListener('popstate', function () {
        showView(routeFromHash());
    });
    window.addEventListener('hashchange', function () {
        showView(routeFromHash());
    });

    showView(routeFromHash());
})();
