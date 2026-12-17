(function () {
    // Mobile sidebar drawer
    const sidebar = document.getElementById("appSidebar");
    const openBtn = document.getElementById("sidebarOpenBtn");
    const closeBtn = document.getElementById("sidebarCloseBtn");
    const backdrop = document.getElementById("sidebarBackdrop");

    function setSidebarOpen(isOpen) {
        if (!sidebar || !backdrop) {
            return;
        }
        sidebar.classList.toggle("open", isOpen);
        backdrop.classList.toggle("open", isOpen);
        if (openBtn) {
            openBtn.setAttribute("aria-expanded", String(isOpen));
        }
    }

    if (openBtn) {
        openBtn.addEventListener("click", function () {
            setSidebarOpen(true);
        });
    }

    if (closeBtn) {
        closeBtn.addEventListener("click", function () {
            setSidebarOpen(false);
        });
    }

    if (backdrop) {
        backdrop.addEventListener("click", function () {
            setSidebarOpen(false);
        });
    }

    // Accessible confirmation modal for forms with data-confirm
    const modal = document.getElementById("confirmModal");
    const modalTitle = document.getElementById("confirmModalTitle");
    const modalMsg = document.getElementById("confirmModalMessage");
    const modalCancel = document.getElementById("confirmModalCancel");
    const modalConfirm = document.getElementById("confirmModalConfirm");
    let pendingForm = null;

    function closeModal() {
        if (!modal) {
            return;
        }
        modal.classList.remove("open");
        modal.setAttribute("aria-hidden", "true");
        pendingForm = null;
    }

    if (modal && modalMsg && modalCancel && modalConfirm) {
        document.addEventListener("submit", function (event) {
            const form = event.target;
            if (!form || !form.matches("form[data-confirm]")) {
                return;
            }
            event.preventDefault();
            pendingForm = form;
            modalTitle.textContent = form.getAttribute("data-confirm-title") || "Confirm Action";
            modalMsg.textContent = form.getAttribute("data-confirm");

            const isDanger = form.getAttribute("data-confirm-variant") === "danger";
            modalConfirm.className = isDanger ? "delete-button" : "primary-button";
            modalConfirm.textContent = form.getAttribute("data-confirm-label") || "Confirm";

            modal.classList.add("open");
            modal.setAttribute("aria-hidden", "false");
            modalCancel.focus();
        });

        modalCancel.addEventListener("click", closeModal);

        modal.addEventListener("click", function (event) {
            if (event.target === modal) {
                closeModal();
            }
        });

        modalConfirm.addEventListener("click", function () {
            if (pendingForm) {
                const targetForm = pendingForm;
                closeModal();
                HTMLFormElement.prototype.submit.call(targetForm);
            }
        });
    }

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape") {
            setSidebarOpen(false);
            closeModal();
        }
    });

    // Password visibility toggles
    document.querySelectorAll("[data-toggle-password]").forEach(function (btn) {
        btn.addEventListener("click", function () {
            const inputId = btn.getAttribute("data-toggle-password");
            const input = document.getElementById(inputId);
            if (!input) {
                return;
            }
            const show = input.type === "password";
            input.type = show ? "text" : "password";
            btn.textContent = show ? "Hide" : "Show";
            btn.setAttribute("aria-pressed", String(show));
        });
    });
})();
