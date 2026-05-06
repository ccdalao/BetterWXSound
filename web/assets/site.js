document.addEventListener('DOMContentLoaded', function () {
    document.querySelectorAll('[data-bs-toggle="collapse"]').forEach(function (button) {
        button.addEventListener('click', function () {
            var targetSelector = button.getAttribute('data-bs-target');
            if (!targetSelector) {
                return;
            }

            var target = document.querySelector(targetSelector);
            if (!target) {
                return;
            }

            var opened = target.classList.toggle('is-open');
            button.setAttribute('aria-expanded', opened ? 'true' : 'false');
        });
    });

    document.addEventListener('click', function (event) {
        var dismissButton = event.target.closest('[data-bs-dismiss="alert"]');
        if (dismissButton) {
            var alertNode = dismissButton.closest('.alert');
            if (alertNode) {
                alertNode.remove();
            }
        }
    });
});
