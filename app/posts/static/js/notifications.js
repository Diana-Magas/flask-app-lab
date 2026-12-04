document.addEventListener("DOMContentLoaded", () => {
  const bellBtn = document.getElementById("notifBellBtn");
  if (!bellBtn) return;

  const badgeEl = document.getElementById("notifBadge");
  const listEl = document.getElementById("notifList");
  const markAllBtn = document.getElementById("notifMarkAllBtn");

  const feedUrl = bellBtn.dataset.feedUrl;
  const readUrl = bellBtn.dataset.readUrl;

  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : null;

  function renderBadge(count) {
    if (!badgeEl) return;
    const n = Number(count) || 0;
    badgeEl.textContent = n;
    badgeEl.classList.toggle("d-none", n <= 0);
  }

  function renderList(items) {
    if (!listEl) return;
    listEl.replaceChildren();

    if (!Array.isArray(items) || items.length === 0) {
      const empty = document.createElement("p");
      empty.className = "text-muted small text-center my-3 mb-0";
      empty.textContent = "Сповіщень поки немає.";
      listEl.appendChild(empty);
      return;
    }

    items.forEach((item) => {
      const link = document.createElement("a");
      link.href = item.url || "#";
      link.className =
        "dropdown-item rounded py-2 px-2 small " +
        (item.is_read ? "text-muted" : "bg-light fw-medium");
      link.dataset.notifId = item.id;

      const textDiv = document.createElement("div");
      textDiv.textContent = item.text;

      const timeDiv = document.createElement("div");
      timeDiv.className = "text-muted";
      timeDiv.style.fontSize = "0.75rem";
      timeDiv.textContent = item.created_at || "";

      link.appendChild(textDiv);
      link.appendChild(timeDiv);

      link.addEventListener("click", async () => {
        if (!item.is_read && readUrl) {
          await markRead({ id: item.id });
        }
      });

      listEl.appendChild(link);
    });
  }

  async function fetchNotifications() {
    if (!feedUrl) return;
    try {
      const res = await fetch(feedUrl, {
        headers: { "X-Requested-With": "XMLHttpRequest" },
      });
      if (!res.ok) return;
      const data = await res.json();
      renderBadge(data.unread_count);
      renderList(data.notifications);
    } catch (err) {
      console.error("Помилка завантаження сповіщень:", err);
    }
  }

  async function markRead(payload = {}) {
    if (!readUrl) return;
    const headers = {
      "Content-Type": "application/json",
      "X-Requested-With": "XMLHttpRequest",
    };
    if (csrfToken) headers["X-CSRFToken"] = csrfToken;

    try {
      const res = await fetch(readUrl, {
        method: "POST",
        headers,
        body: JSON.stringify(payload),
      });
      if (!res.ok) return;
      const data = await res.json();
      renderBadge(data.unread_count);
    } catch (err) {
      console.error("Помилка позначення сповіщень прочитаними:", err);
    }
  }

  if (markAllBtn) {
    markAllBtn.addEventListener("click", async (e) => {
      e.preventDefault();
      e.stopPropagation();
      await markRead({});
      await fetchNotifications();
    });
  }

  bellBtn.addEventListener("show.bs.dropdown", () => {
    fetchNotifications();
  });

  fetchNotifications();
  setInterval(() => {
    if (document.visibilityState === "visible") {
      fetchNotifications();
    }
  }, 25000);
});