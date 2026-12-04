document.addEventListener("DOMContentLoaded", () => {
  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : null;

  async function postAction(url) {
    const headers = { "X-Requested-With": "XMLHttpRequest" };
    if (csrfToken) {
      headers["X-CSRFToken"] = csrfToken;
    }

    const response = await fetch(url, {
      method: "POST",
      headers,
    });

    if (response.status === 401) {
      const data = await response.json().catch(() => ({}));
      window.location.href = data.login_url || "/login";
      return null;
    }

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    return response.json();
  }

  document.addEventListener("click", async (event) => {
    const likeBtn = event.target.closest("[data-like-btn]");
    if (likeBtn && likeBtn.dataset.loading !== "true") {
      likeBtn.dataset.loading = "true";
      try {
        const data = await postAction(likeBtn.dataset.likeUrl);
        if (!data) return;

        const liked = Boolean(data.liked);
        likeBtn.classList.toggle("is-liked", liked);
        likeBtn.setAttribute("aria-pressed", String(liked));

        const iconEl = likeBtn.querySelector(".like-icon");
        const countEl = likeBtn.querySelector("[data-like-count]");
        if (iconEl) iconEl.textContent = liked ? "♥" : "♡";
        if (countEl && typeof data.likes_count !== "undefined") {
          countEl.textContent = data.likes_count;
        }
      } catch (err) {
        console.error("Помилка при перемиканні лайка:", err);
      } finally {
        likeBtn.dataset.loading = "false";
      }
      return;
    }

    const bookmarkBtn = event.target.closest("[data-bookmark-btn]");
    if (bookmarkBtn && bookmarkBtn.dataset.loading !== "true") {
      bookmarkBtn.dataset.loading = "true";
      try {
        const data = await postAction(bookmarkBtn.dataset.bookmarkUrl);
        if (!data) return;

        const bookmarked = Boolean(data.bookmarked);
        bookmarkBtn.classList.toggle("is-bookmarked", bookmarked);
        bookmarkBtn.setAttribute("aria-pressed", String(bookmarked));

        const iconEl = bookmarkBtn.querySelector(".bookmark-icon");
        const labelEl = bookmarkBtn.querySelector("[data-bookmark-label]");
        if (iconEl) iconEl.textContent = bookmarked ? "★" : "☆";
        if (labelEl) labelEl.textContent = bookmarked ? "В обраному" : "В обране";
      } catch (err) {
        console.error("Помилка при перемиканні обраного:", err);
      } finally {
        bookmarkBtn.dataset.loading = "false";
      }
    }
  });
});