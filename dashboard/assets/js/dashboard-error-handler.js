(function () {
    window.MadarDashboardErrors = {
        redirect: function (status, returnTo) {
            var code = String(status);
            if (!/^(400|401|403|404|409|413|429|500|503)$/.test(code)) {
                code = '500';
            }
            var query = new URLSearchParams({ code: code });
            if (returnTo === 'login') query.set('return', 'login');
            window.location.assign('error.html?' + query.toString());
        },
        handle: function (error, returnTo) {
            var status = error && error.status;
            this.redirect(status || 503, returnTo);
        }
    };
})();
