document.addEventListener("DOMContentLoaded", () => {
  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : null;

  const form = document.getElementById("comment-form");
  const listEl = document.getElementById("comments-list");
  const errorEl = document.getElementById("comment-error");
  const submitBtn = document.getElementById("comment-submit");
  const countEls = document.querySelectorAll("[data-comments-count]");

  function setError(msg) {
    if (!errorEl) return;
    if (!msg) {
      errorEl.textContent = "";
      errorEl.classList.add("d-none");
    } else {
      errorEl.textContent = msg;
      errorEl.classList.remove("d-none");
    }
  }

  function updateCount(val) {
    if (typeof val === "undefined") return;
    countEls.forEach((el) => {
      el.textContent = val;
    });
  }

  function removeEmptyMessage() {
    const emptyMsg = document.getElementById("no-comments-msg");
    if (emptyMsg) emptyMsg.remove();
  }

  function renderCommentElement(comment) {
    const card = document.createElement("div");
    card.className = "border rounded p-3 bg-white";
    card.dataset.commentId = comment.id;

    const header = document.createElement("div");
    header.className = "d-flex justify-content-between align-items-center mb-1 small text-muted";

    const metaLeft = document.createElement("div");
    if (comment.author_url) {
      const link = document.createElement("a");
      link.href = comment.author_url;
      link.className = "fw-medium text-decoration-none";
      link.textContent = `@${comment.author_username}`;
      metaLeft.appendChild(link);
    } else {
      const span = document.createElement("span");
      span.textContent = comment.author_username || "Користувач";
      metaLeft.appendChild(span);
    }

    const timeSpan = document.createElement("span");
    timeSpan.textContent = ` · ${comment.created_at || ""}`;
    metaLeft.appendChild(timeSpan);

    header.appendChild(metaLeft);

    if (comment.delete_url) {
      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn btn-link text-danger p-0 small text-decoration-none";
      delBtn.dataset.deleteCommentUrl = comment.delete_url;
      delBtn.textContent = "Видалити";
      header.appendChild(delBtn);
    }

    const bodyP = document.createElement("p");
    bodyP.className = "mb-0";
    bodyP.style.whiteSpace = "pre-line";
    bodyP.textContent = comment.body;

    card.appendChild(header);
    card.appendChild(bodyP);
    return card;
  }

  if (form && listEl) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      setError("");

      const textarea = form.querySelector('textarea[name="body"]');
      if (!textarea) return;

      const bodyVal = textarea.value.trim();
      if (!bodyVal) {
        setError("Коментар не може бути порожнім.");
        return;
      }

      if (submitBtn) submitBtn.disabled = true;

      const headers = { "X-Requested-With": "XMLHttpRequest" };
      if (csrfToken) headers["X-CSRFToken"] = csrfToken;

      try {
        const formData = new FormData(form);
        const response = await fetch(form.action, {
          method: "POST",
          headers,
          body: formData,
        });

        if (response.status === 401) {
          const data = await response.json().catch(() => ({}));
          window.location.href = data.login_url || "/login";
          return;
        }

        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
          setError(data.error || "Не вдалося додати коментар.");
          return;
        }

        removeEmptyMessage();
        if (data.comment) {
          listEl.appendChild(renderCommentElement(data.comment));
        }
        updateCount(data.comments_count);
        textarea.value = "";
      } catch (err) {
        console.error("Помилка при додаванні коментаря:", err);
        setError("Помилка мережі. Спробуйте ще раз.");
      } finally {
        if (submitBtn) submitBtn.disabled = false;
      }
    });
  }

  if (listEl) {
    listEl.addEventListener("click", async (event) => {
      const delBtn = event.target.closest("[data-delete-comment-url]");
      if (!delBtn || delBtn.dataset.loading === "true") return;

      delBtn.dataset.loading = "true";
      const headers = { "X-Requested-With": "XMLHttpRequest" };
      if (csrfToken) headers["X-CSRFToken"] = csrfToken;

      try {
        const response = await fetch(delBtn.dataset.deleteCommentUrl, {
          method: "POST",
          headers,
        });

        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }

        const data = await response.json();
        const item = delBtn.closest("[data-comment-id]");
        if (item) item.remove();
        updateCount(data.comments_count);

        if (!listEl.querySelector("[data-comment-id]") && !document.getElementById("no-comments-msg")) {
          const emptyP = document.createElement("p");
          emptyP.id = "no-comments-msg";
          emptyP.className = "text-muted small mb-0";
          emptyP.textContent = "Коментарів ще немає.";
          listEl.appendChild(emptyP);
        }
      } catch (err) {
        console.error("Помилка при видаленні коментаря:", err);
      } finally {
        delBtn.dataset.loading = "false";
      }
    });
  }
});