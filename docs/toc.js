(() => {
  const toc = document.querySelector("#TOC");

  if (!toc) {
    return;
  }

  const links = Array.from(toc.querySelectorAll('a.nav-link[href^="#"]'));
  const items = links
    .map((link) => {
      const id = decodeURIComponent(link.getAttribute("href").slice(1));
      const target = document.getElementById(id);
      return target ? { id, link, target } : null;
    })
    .filter(Boolean);

  if (items.length === 0) {
    return;
  }

  const navHeight = () => {
    const navbar = document.querySelector(".navbar");
    return navbar ? navbar.getBoundingClientRect().height : 0;
  };

  const scrollOffset = () => navHeight() + 24;

  const setActive = (id) => {
    links.forEach((link) => {
      const linkId = decodeURIComponent(link.getAttribute("href").slice(1));
      link.classList.toggle("active", linkId === id);
    });
  };

  const scrollToTarget = (target) => {
    const top = target.getBoundingClientRect().top + window.pageYOffset - scrollOffset();
    window.scrollTo({ top, behavior: "smooth" });
  };

  links.forEach((link) => {
    link.addEventListener("click", (event) => {
      const id = decodeURIComponent(link.getAttribute("href").slice(1));
      const target = document.getElementById(id);

      if (!target) {
        return;
      }

      event.preventDefault();
      setActive(id);
      scrollToTarget(target);
      history.replaceState(null, "", `#${id}`);
    });
  });

  let ticking = false;

  const updateActive = () => {
    const marker = scrollOffset() + 12;
    let active = items[0];

    items.forEach((item) => {
      if (item.target.getBoundingClientRect().top <= marker) {
        active = item;
      }
    });

    if (window.innerHeight + window.pageYOffset >= document.body.scrollHeight - 4) {
      active = items[items.length - 1];
    }

    setActive(active.id);
    ticking = false;
  };

  const keepHeaderPinned = () => {
    const header = document.getElementById("quarto-header");

    if (header) {
      header.classList.remove("headroom--unpinned");
      header.classList.add("headroom--pinned");
    }

    document.querySelectorAll(".sidebar, .headroom-target").forEach((element) => {
      element.classList.remove("sidebar-unpinned");
    });
  };

  const requestUpdate = () => {
    keepHeaderPinned();

    if (!ticking) {
      window.requestAnimationFrame(updateActive);
      ticking = true;
    }

    window.setTimeout(() => {
      keepHeaderPinned();
      updateActive();
    }, 80);
  };

  window.addEventListener("scroll", requestUpdate, { passive: true });
  window.addEventListener("resize", requestUpdate);
  window.addEventListener("load", requestUpdate);
  requestUpdate();
})();
