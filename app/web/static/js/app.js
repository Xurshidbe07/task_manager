/* TaskFlow UZ UI — dependency-free interactions. */
(() => {
  "use strict";

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  const STATUS = {
    todo: {
      label: "Rejada",
      badge: "bg-amber-50 text-amber-700 ring-amber-600/15",
      dot: "bg-amber-500",
      bar: "bg-amber-400",
      soft: "bg-amber-50 text-amber-600",
    },
    in_progress: {
      label: "Jarayonda",
      badge: "bg-sky-50 text-sky-700 ring-sky-600/15",
      dot: "bg-sky-500",
      bar: "bg-sky-400",
      soft: "bg-sky-50 text-sky-600",
    },
    done: {
      label: "Bajarildi",
      badge: "bg-emerald-50 text-emerald-700 ring-emerald-600/15",
      dot: "bg-emerald-500",
      bar: "bg-emerald-400",
      soft: "bg-emerald-50 text-emerald-600",
    },
  };

  let bodyLocks = 0;
  const lockBody = () => {
    bodyLocks += 1;
    document.body.classList.add("overflow-hidden");
  };
  const unlockBody = () => {
    bodyLocks = Math.max(0, bodyLocks - 1);
    if (bodyLocks === 0) document.body.classList.remove("overflow-hidden");
  };

  /* ---------------------------------------------------------------- toasts */

  const toastRoot = $("#toast-root");

  function toast(message, type = "success") {
    if (!toastRoot) return;

    const icons = { success: "check-circle", error: "alert", info: "sparkles" };
    const element = document.createElement("div");
    element.className = `toast toast-${type}`;
    element.setAttribute("role", type === "error" ? "alert" : "status");
    element.innerHTML = `
      <svg class="toast-icon" aria-hidden="true"><use href="#i-${icons[type] || "sparkles"}"></use></svg>
      <p class="toast-text"></p>
      <button type="button" class="toast-close" aria-label="Yopish">
        <svg aria-hidden="true"><use href="#i-x"></use></svg>
      </button>`;
    $(".toast-text", element).textContent = message;

    const remove = () => {
      element.classList.add("toast-out");
      window.setTimeout(() => element.remove(), 160);
    };
    $(".toast-close", element).addEventListener("click", remove);
    toastRoot.appendChild(element);
    window.setTimeout(remove, 4200);
  }

  function setFlash(message, type = "success") {
    try {
      sessionStorage.setItem("tm_flash", JSON.stringify({ message, type }));
    } catch (_) {
      /* sessionStorage mavjud bo'lmasa jim o'tamiz */
    }
  }

  function showPendingFlash() {
    try {
      const raw = sessionStorage.getItem("tm_flash");
      if (!raw) return;
      sessionStorage.removeItem("tm_flash");
      const flash = JSON.parse(raw);
      if (flash && flash.message) toast(flash.message, flash.type || "success");
    } catch (_) {
      /* buzilgan qiymatni e'tiborsiz qoldiramiz */
    }
  }

  /* -------------------------------------------------------------- fetch API */

  function detailMessage(data, status) {
    const detail = data && data.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      const messages = detail.map((item) => (item && item.msg) || "").filter(Boolean);
      if (messages.length) return messages.join("; ");
    }
    return `Xatolik yuz berdi (${status})`;
  }

  async function api(path, options = {}) {
    const headers = new Headers(options.headers || {});
    if (options.body && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }

    const response = await fetch(path, {
      credentials: "same-origin",
      ...options,
      headers,
    });

    if (response.status === 401) {
      window.location.assign("/login");
      throw new Error("Sessiya muddati tugagan. Qayta kiring.");
    }

    let data = null;
    if (response.status !== 204) {
      try {
        data = await response.json();
      } catch (_) {
        data = null;
      }
    }

    if (!response.ok) {
      throw new Error(detailMessage(data, response.status));
    }
    return data;
  }

  /* --------------------------------------------------------------- modals */

  const openModals = new Set();
  let lastFocus = null;

  function openModal(id) {
    const modal = typeof id === "string" ? document.getElementById(id) : id;
    if (!modal || !modal.classList.contains("hidden")) return;

    lastFocus = document.activeElement;
    modal.classList.remove("hidden");
    modal.setAttribute("aria-hidden", "false");
    openModals.add(modal.id);
    lockBody();

    window.setTimeout(() => {
      const field = $(
        "input:not([type=hidden]):not([disabled]), textarea:not([disabled]), select:not([disabled])",
        modal,
      );
      const target = field || $("button:not([disabled])", modal);
      if (target) target.focus();
    }, 40);
  }

  function closeModal(id) {
    const modal = typeof id === "string" ? document.getElementById(id) : id;
    if (!modal || modal.classList.contains("hidden")) return;

    modal.classList.add("hidden");
    modal.setAttribute("aria-hidden", "true");
    openModals.delete(modal.id);
    unlockBody();

    if (lastFocus && typeof lastFocus.focus === "function") {
      lastFocus.focus();
      lastFocus = null;
    }
  }

  function closeTopModal() {
    const visible = $$("[data-modal]").filter((modal) => !modal.classList.contains("hidden"));
    if (visible.length) closeModal(visible[visible.length - 1]);
  }

  /* ----------------------------------------------------------- task modal */

  function setLoading(button, loading) {
    if (!button) return;
    button.disabled = loading;
    const spinner = $("svg.animate-spin", button);
    if (spinner) {
      spinner.classList.toggle("hidden", !loading);
      spinner.classList.toggle("inline-block", loading);
    }
  }

  function resetTaskForm(status = "todo") {
    const form = $("#task-form");
    if (!form) return;

    form.reset();
    form.dataset.taskId = "";
    const title = $("#task-title", form);
    const description = $("#task-description", form);
    const select = $("#task-status", form);

    if (title) title.value = "";
    if (description) description.value = "";
    if (select && STATUS[status]) select.value = status;

    const heading = $("#task-modal-title");
    const subtitle = $("[data-modal-subtitle]");
    const submitLabel = $("[data-submit-label]");

    if (heading) heading.textContent = "Yangi vazifa";
    if (subtitle) subtitle.textContent = "Vazifa nomi va holatini belgilang.";
    if (submitLabel) submitLabel.textContent = "Yaratish";
  }

  function fillTaskForm(data) {
    const form = $("#task-form");
    if (!form) return;

    form.reset();
    form.dataset.taskId = data.id || "";
    const title = $("#task-title", form);
    const description = $("#task-description", form);
    const select = $("#task-status", form);

    if (title) title.value = data.title || "";
    if (description) description.value = data.description || "";
    if (select && STATUS[data.status]) select.value = data.status;

    const heading = $("#task-modal-title");
    const subtitle = $("[data-modal-subtitle]");
    const submitLabel = $("[data-submit-label]");

    if (heading) heading.textContent = "Vazifani tahrirlash";
    if (subtitle) subtitle.textContent = "Vazifa ma'lumotlarini yangilang.";
    if (submitLabel) submitLabel.textContent = "Saqlash";
  }

  document.addEventListener("click", (event) => {
    const opener = event.target.closest("[data-modal-open]");
    if (opener) {
      event.preventDefault();
      if (opener.dataset.modalOpen === "task-modal") {
        resetTaskForm(opener.dataset.status || "todo");
      }
      openModal(opener.dataset.modalOpen);
      return;
    }

    const edit = event.target.closest("[data-task-edit]");
    if (edit) {
      event.preventDefault();
      fillTaskForm(edit.dataset);
      openModal("task-modal");
      return;
    }

    const closer = event.target.closest("[data-modal-close]");
    if (closer) {
      event.preventDefault();
      const modal = closer.closest("[data-modal]");
      if (modal) closeModal(modal);
    }
  });

  const taskForm = $("#task-form");
  if (taskForm) {
    taskForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const titleInput = $("#task-title", taskForm);
      const title = titleInput ? titleInput.value.trim() : "";

      if (!title) {
        toast("Vazifa sarlavhasini kiriting.", "error");
        if (titleInput) titleInput.focus();
        return;
      }

      const id = taskForm.dataset.taskId;
      const description = $("#task-description", taskForm);
      const status = $("#task-status", taskForm);
      const payload = {
        title,
        description: description && description.value.trim() ? description.value.trim() : null,
        status: status ? status.value : "todo",
      };

      const submit = $("[data-submit]", taskForm);
      setLoading(submit, true);
      try {
        if (id) {
          await api(`/web/api/tasks/${id}`, { method: "PATCH", body: JSON.stringify(payload) });
        } else {
          await api("/web/api/tasks", { method: "POST", body: JSON.stringify(payload) });
        }
        closeModal("task-modal");
        setFlash(id ? "Vazifa yangilandi." : "Yangi vazifa yaratildi.");
        window.location.reload();
      } catch (error) {
        toast(error.message, "error");
      } finally {
        setLoading(submit, false);
      }
    });
  }

  /* ---------------------------------------------------------- confirm modal */

  let confirmHandler = null;

  function openConfirm({ title, message, label = "Tasdiqlash", tone = "danger", onConfirm }) {
    const modal = $("#confirm-modal");
    if (!modal) return;

    const titleNode = $("[data-confirm-title]", modal);
    const messageNode = $("[data-confirm-message]", modal);
    const labelNode = $("[data-confirm-label]", modal);
    const accept = $("[data-confirm-accept]", modal);

    if (titleNode) titleNode.textContent = title;
    if (messageNode) messageNode.textContent = message;
    if (labelNode) labelNode.textContent = label;
    if (accept) {
      accept.classList.toggle("btn-danger", tone === "danger");
      accept.classList.toggle("btn-primary", tone !== "danger");
    }

    confirmHandler = onConfirm;
    openModal(modal);
  }

  const confirmAccept = $("[data-confirm-accept]");
  if (confirmAccept) {
    confirmAccept.addEventListener("click", async () => {
      if (!confirmHandler) return;
      setLoading(confirmAccept, true);
      try {
        await confirmHandler();
        closeModal("confirm-modal");
      } catch (error) {
        toast(error.message, "error");
      } finally {
        setLoading(confirmAccept, false);
        confirmHandler = null;
      }
    });
  }

  const confirmModal = $("#confirm-modal");
  if (confirmModal) {
    confirmModal.addEventListener("click", (event) => {
      if (event.target.closest("[data-modal-close]")) confirmHandler = null;
    });
  }

  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-task-delete]");
    if (!button) return;

    event.preventDefault();
    openConfirm({
      title: "Vazifani o'chirish",
      message: `"${button.dataset.title}" vazifasi butunlay o'chiriladi. Bu amalni ortga qaytarib bo'lmaydi.`,
      label: "O'chirish",
      onConfirm: async () => {
        await api(`/web/api/tasks/${button.dataset.id}`, { method: "DELETE" });
        setFlash("Vazifa o'chirildi.");
        window.location.reload();
      },
    });
  });

  /* --------------------------------------------------------- kanban board */

  const columns = $$("[data-column]");
  let draggedCard = null;

  function applyStatus(card, status) {
    const meta = STATUS[status];
    if (!meta) return;

    const chip = $("[data-card-status]", card);
    const dot = $("[data-card-dot]", card);
    const label = $("[data-card-label]", card);

    if (chip) {
      chip.className = `inline-flex items-center gap-1.5 rounded-md px-1.5 py-0.5 text-[10px] font-medium ring-1 ring-inset ${meta.badge}`;
    }
    if (dot) dot.className = `h-1.5 w-1.5 rounded-full ${meta.dot}`;
    if (label) label.textContent = meta.label;
  }

  function updateColumnCounts() {
    columns.forEach((column) => {
      const count = $$(".kanban-card", column).length;
      const counter = $("[data-count]", column);
      const empty = $("[data-empty]", column);
      if (counter) counter.textContent = String(count);
      if (empty) empty.classList.toggle("hidden", count > 0);
    });
  }

  function clearDropHighlights() {
    $$("[data-dropzone]").forEach((zone) => zone.classList.remove("drop-active"));
  }

  function insertCard(zone, card) {
    const empty = $("[data-empty]", zone);
    zone.insertBefore(card, empty);
  }

  if (columns.length) {
    $$(".kanban-card").forEach((card) => {
      $$("button", card).forEach((button) => {
        button.addEventListener("dragstart", (event) => event.stopPropagation());
      });

      card.addEventListener("dragstart", (event) => {
        draggedCard = card;
        card.classList.add("dragging");
        if (event.dataTransfer) {
          event.dataTransfer.effectAllowed = "move";
          event.dataTransfer.setData("text/plain", card.dataset.taskId || "");
        }
      });

      card.addEventListener("dragend", () => {
        card.classList.remove("dragging");
        draggedCard = null;
        clearDropHighlights();
      });
    });

    columns.forEach((column) => {
      const zone = $("[data-dropzone]", column);
      if (!zone) return;

      column.addEventListener("dragover", (event) => {
        if (!draggedCard) return;
        event.preventDefault();
        if (event.dataTransfer) event.dataTransfer.dropEffect = "move";
        zone.classList.add("drop-active");
      });

      column.addEventListener("dragleave", (event) => {
        if (!column.contains(event.relatedTarget)) {
          zone.classList.remove("drop-active");
        }
      });

      column.addEventListener("drop", async (event) => {
        event.preventDefault();
        zone.classList.remove("drop-active");
        if (!draggedCard) return;

        const card = draggedCard;
        const fromStatus = card.dataset.status;
        const toStatus = column.dataset.column;
        if (!fromStatus || !toStatus || fromStatus === toStatus) return;

        const fromColumn = document.querySelector(`[data-column="${fromStatus}"]`);
        const fromZone = fromColumn ? $("[data-dropzone]", fromColumn) : null;

        insertCard(zone, card);
        card.dataset.status = toStatus;
        applyStatus(card, toStatus);
        updateColumnCounts();

        try {
          await api(`/web/api/tasks/${card.dataset.taskId}`, {
            method: "PATCH",
            body: JSON.stringify({ status: toStatus }),
          });
          toast(`Vazifa "${STATUS[toStatus].label}" ustuniga ko'chirildi.`);
        } catch (error) {
          if (fromZone) insertCard(fromZone, card);
          card.dataset.status = fromStatus;
          applyStatus(card, fromStatus);
          updateColumnCounts();
          toast(error.message, "error");
        }
      });
    });

    updateColumnCounts();
  }

  /* ------------------------------------------------------------- admin page */

  $$("[data-user-role]").forEach((select) => {
    select.dataset.previous = select.value;
  });

  document.addEventListener("change", async (event) => {
    const select = event.target.closest("[data-user-role]");
    if (!select || select.disabled) return;

    const id = select.dataset.userRole;
    const previous = select.dataset.previous || select.value;
    const role = select.value;

    try {
      await api(`/web/api/users/${id}/role`, {
        method: "PATCH",
        body: JSON.stringify({ role }),
      });
      select.dataset.previous = role;
      const row = select.closest("tr");
      const badge = row && $("[data-role-badge]", row);
      if (badge) {
        badge.textContent = role === "admin" ? "Admin" : "User";
        badge.className = `badge ${role === "admin" ? "bg-amber-50 text-amber-700 ring-amber-600/15" : "bg-ink-50 text-ink-500 ring-line"}`;
      }
      toast(`Rol "${role === "admin" ? "Administrator" : "Foydalanuvchi"}" ga o'zgartirildi.`);
    } catch (error) {
      select.value = previous;
      toast(error.message, "error");
    }
  });

  function applyUserStatus(button, active) {
    button.dataset.active = active ? "true" : "false";
    button.setAttribute("aria-checked", active ? "true" : "false");
    button.classList.toggle("bg-emerald-500", active);
    button.classList.toggle("bg-ink-200", !active);

    const knob = $("[data-switch-knob]", button);
    if (knob) {
      knob.classList.toggle("translate-x-[18px]", active);
      knob.classList.toggle("translate-x-[3px]", !active);
    }

    const label = button.parentElement ? $("[data-status-label]", button.parentElement) : null;
    if (label) {
      label.textContent = active ? "Faol" : "Bloklangan";
      label.classList.toggle("text-emerald-600", active);
      label.classList.toggle("text-ink-400", !active);
    }
  }

  document.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-user-status]");
    if (!button || button.disabled) return;

    const active = button.dataset.active === "true";
    const next = !active;
    applyUserStatus(button, next);

    try {
      await api(`/web/api/users/${button.dataset.userStatus}/status`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: next }),
      });
      toast(next ? "Hisob faollashtirildi." : "Hisob bloklandi.");
    } catch (error) {
      applyUserStatus(button, active);
      toast(error.message, "error");
    }
  });

  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-user-delete]");
    if (!button || button.disabled) return;

    event.preventDefault();
    openConfirm({
      title: "Foydalanuvchini o'chirish",
      message: `"${button.dataset.username}" hisobi va unga tegishli barcha vazifalar o'chiriladi. Bu amalni ortga qaytarib bo'lmaydi.`,
      label: "O'chirish",
      onConfirm: async () => {
        await api(`/web/api/users/${button.dataset.userDelete}`, { method: "DELETE" });
        setFlash("Foydalanuvchi o'chirildi.");
        window.location.reload();
      },
    });
  });

  /* ---------------------------------------------------------- auth toggles */

  function switchAuth(mode, updateUrl = true) {
    $$("[data-auth-panel]").forEach((panel) => {
      panel.classList.toggle("hidden", panel.dataset.authPanel !== mode);
    });
    $$("[data-auth-tab]").forEach((tab) => {
      const active = tab.dataset.authTab === mode;
      tab.classList.toggle("auth-tab-active", active);
      tab.setAttribute("aria-selected", active ? "true" : "false");
    });

    if (updateUrl) {
      const url = new URL(window.location.href);
      if (mode === "register") url.searchParams.set("mode", "register");
      else url.searchParams.delete("mode");
      window.history.replaceState({}, "", url);

      const appName = document.title.split(" · ")[1] || "TaskFlow UZ";
      document.title = `${mode === "register" ? "Ro'yxatdan o'tish" : "Kirish"} · ${appName}`;
    }

    const panel = document.querySelector(`[data-auth-panel="${mode}"]`);
    const firstInput = panel ? $("input:not([type=hidden])", panel) : null;
    if (firstInput) firstInput.focus();
  }

  $$("[data-auth-tab]").forEach((tab) => {
    tab.addEventListener("click", () => switchAuth(tab.dataset.authTab));
  });
  $$("[data-auth-switch]").forEach((button) => {
    button.addEventListener("click", () => switchAuth(button.dataset.authSwitch));
  });

  /* ------------------------------------------------------- password toggle */

  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-toggle-password]");
    if (!button) return;

    const input = document.getElementById(button.dataset.togglePassword);
    if (!input) return;

    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.setAttribute("aria-label", show ? "Parolni yashirish" : "Parolni ko'rsatish");

    const eyeOpen = $("[data-eye-open]", button);
    const eyeClosed = $("[data-eye-closed]", button);
    if (eyeOpen) eyeOpen.classList.toggle("hidden", show);
    if (eyeClosed) eyeClosed.classList.toggle("hidden", !show);
  });

  /* ---------------------------------------------------------------- sidebar */

  const sidebar = $("#sidebar");
  const sidebarOverlay = $("#sidebar-overlay");
  let sidebarOpen = false;

  function openSidebar() {
    if (!sidebar || sidebarOpen) return;
    sidebarOpen = true;
    sidebar.classList.remove("-translate-x-full");
    if (sidebarOverlay) sidebarOverlay.classList.remove("hidden");
    lockBody();
  }

  function closeSidebar() {
    if (!sidebar || !sidebarOpen) return;
    sidebarOpen = false;
    sidebar.classList.add("-translate-x-full");
    if (sidebarOverlay) sidebarOverlay.classList.add("hidden");
    unlockBody();
  }

  document.addEventListener("click", (event) => {
    if (event.target.closest("[data-sidebar-toggle]")) openSidebar();
    if (event.target.closest("[data-sidebar-close]")) closeSidebar();
  });

  window.addEventListener("resize", () => {
    if (window.innerWidth >= 1024) closeSidebar();
  });

  /* --------------------------------------------------------------- popovers */

  document.addEventListener("click", (event) => {
    const toggle = event.target.closest("[data-popover-toggle]");
    const popover = document.getElementById("notifications-popover");
    const bell = $("[data-popover-toggle]");

    if (toggle && popover) {
      const opening = popover.classList.contains("hidden");
      popover.classList.toggle("hidden", !opening);
      toggle.setAttribute("aria-expanded", opening ? "true" : "false");
      return;
    }

    if (popover && !popover.classList.contains("hidden") && !event.target.closest("#notifications-popover")) {
      popover.classList.add("hidden");
      if (bell) bell.setAttribute("aria-expanded", "false");
    }
  });

  /* -------------------------------------------------------------- shortcuts */

  document.addEventListener("keydown", (event) => {
    const target = event.target;
    const typing =
      target instanceof HTMLElement &&
      (target.matches("input, textarea, select") || target.isContentEditable);

    if (event.key === "Escape") {
      closeTopModal();
      closeSidebar();
      const popover = document.getElementById("notifications-popover");
      if (popover) popover.classList.add("hidden");
      return;
    }

    if (typing) return;

    if ((event.key === "n" || event.key === "N") && !event.ctrlKey && !event.metaKey && !event.altKey) {
      if ($("#task-modal")) {
        event.preventDefault();
        resetTaskForm("todo");
        openModal("task-modal");
      }
    }

    if (event.key === "/" && !event.ctrlKey && !event.metaKey && !event.altKey) {
      const search = $("[data-search-input]");
      if (search) {
        event.preventDefault();
        search.focus();
        search.select();
      }
    }
  });

  showPendingFlash();
})();
