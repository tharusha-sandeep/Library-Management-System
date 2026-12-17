(function () {
    if (window.__librahubUiInitialized) {
        return;
    }
    window.__librahubUiInitialized = true;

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
        document.body.classList.toggle("drawer-open", isOpen);

        if (openBtn) {
            openBtn.setAttribute("aria-expanded", String(isOpen));
        }

        if (isOpen && closeBtn && window.innerWidth <= 960) {
            closeBtn.focus();
        } else if (!isOpen && openBtn && window.innerWidth <= 960 && document.activeElement === closeBtn) {
            openBtn.focus();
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
    const modalIcon = document.getElementById("confirmModalIcon");
    const modalCancel = document.getElementById("confirmModalCancel");
    const modalConfirm = document.getElementById("confirmModalConfirm");
    let pendingForm = null;
    let lastFocusedElement = null;

    function closeModal() {
        if (!modal) {
            return;
        }
        modal.classList.remove("open");
        modal.setAttribute("aria-hidden", "true");
        pendingForm = null;
        if (lastFocusedElement && typeof lastFocusedElement.focus === "function") {
            lastFocusedElement.focus();
        }
        lastFocusedElement = null;
    }

    if (modal && modalMsg && modalCancel && modalConfirm) {
        document.addEventListener("submit", function (event) {
            const form = event.target;
            if (!form || !form.matches("form[data-confirm]")) {
                return;
            }
            event.preventDefault();
            lastFocusedElement = document.activeElement;
            pendingForm = form;
            modalTitle.textContent = form.getAttribute("data-confirm-title") || "Confirm Action";
            modalMsg.textContent = form.getAttribute("data-confirm");

            const isDanger = form.getAttribute("data-confirm-variant") === "danger";
            modalConfirm.className = isDanger ? "delete-button" : "primary-button";
            if (modalIcon) {
                modalIcon.classList.toggle("danger", isDanger);
            }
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
                lastFocusedElement = null;
                closeModal();
                HTMLFormElement.prototype.submit.call(targetForm);
            }
        });
    }

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape") {
            if (modal && modal.classList.contains("open")) {
                closeModal();
            }
            if (sidebar && sidebar.classList.contains("open")) {
                setSidebarOpen(false);
            }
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
            const label = btn.querySelector(".toggle-label");
            if (label) {
                label.textContent = show ? "Hide" : "Show";
            } else {
                btn.textContent = show ? "Hide" : "Show";
            }
            btn.setAttribute("aria-pressed", String(show));
            btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
        });
    });

    // Dismissible flash alerts
    document.addEventListener("click", function (event) {
        const dismissBtn = event.target.closest("[data-dismiss-flash]");
        if (!dismissBtn) {
            return;
        }
        const flashEl = dismissBtn.closest(".flash-message");
        if (flashEl) {
            flashEl.remove();
        }
    });
})();
