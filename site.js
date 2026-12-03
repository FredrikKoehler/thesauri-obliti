/* Permalinks and the footer year. The books are written into index.html
   by build.py. To add a book, see README.md. Do not empty #books. */

(function () {
  var yearEl = document.getElementById("year");
  if (yearEl) {
    yearEl.textContent = String(new Date().getFullYear());
  }

  var booksEl = document.getElementById("books");
  if (!booksEl) return;

  /* Remember where a hash was placed, so a later font or load event can
     correct it without dragging a reader who has scrolled away. */
  var anchorY = null;

  var links = booksEl.querySelectorAll("a.permalink");
  for (var i = 0; i < links.length; i++) {
    links[i].addEventListener("click", onPermalinkClick);
  }

  window.addEventListener("hashchange", function () {
    placeLinkedBook(true);
  });
  window.addEventListener("popstate", function () {
    placeLinkedBook(true);
  });
  window.addEventListener("load", function () {
    placeLinkedBook(false);
  });
  window.addEventListener("pageshow", function () {
    placeLinkedBook(false);
  });

  placeLinkedBook(true);
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(function () {
      placeLinkedBook(false);
    });
  }
  /* The book is in the HTML, so the browser also scrolls to the hash.
     That can land after load and cover the series or part label. Correct
     it while the page is still on that placement. */
  window.setTimeout(function () { placeLinkedBook(false); }, 0);
  window.setTimeout(function () { placeLinkedBook(false); }, 150);

  function onPermalinkClick(event) {
    if (event.defaultPrevented || event.button !== 0) return;
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    var link = event.currentTarget;
    event.preventDefault();
    if (window.location.hash !== link.hash) history.pushState(null, "", link.hash);
    placeLinkedBook(true, true);
  }

  function hashId() {
    var raw = window.location.hash;
    if (raw.length < 2) return "";
    try {
      return decodeURIComponent(raw.slice(1));
    } catch (err) {
      return "";
    }
  }

  function bookFromHash() {
    var id = hashId();
    if (!id) return null;
    var el = document.getElementById(id);
    if (!el || !el.classList.contains("book")) return null;
    return el;
  }

  function markLinkedBook() {
    var marked = document.querySelectorAll(".book.is-linked");
    for (var i = 0; i < marked.length; i++) {
      marked[i].classList.remove("is-linked");
      marked[i].removeAttribute("aria-current");
    }
    var el = bookFromHash();
    if (el) {
      el.classList.add("is-linked");
      el.setAttribute("aria-current", "true");
    }
    return el;
  }

  /* The series or part label sits directly above its first book. Scrolling
     only the book slices that label. Land on the label when nothing else is
     between it and the book. */
  function scrollAnchor(book) {
    var node = book;
    var anchor = book;
    while (node) {
      var previous = node.previousElementSibling;
      if (previous && (previous.classList.contains("series-heading") || previous.classList.contains("part-heading"))) {
        anchor = previous;
        node = previous;
        continue;
      }
      var parent = node.parentElement;
      if (!parent || parent.id === "books") break;
      if ((parent.classList.contains("part") || parent.classList.contains("series")) && parent.firstElementChild === node) {
        node = parent;
        continue;
      }
      break;
    }
    return anchor;
  }

  /* The browser's own hash scroll lands on the book. That is still the
     placement we own, even when the label we want sits further up than
     the 48px rest check. A reader who has moved elsewhere is left alone. */
  function stillOurs(book) {
    if (anchorY === null) return false;
    var y = window.scrollY;
    if (Math.abs(y - anchorY) <= 48) return true;
    var margin = parseFloat(window.getComputedStyle(book).scrollMarginTop) || 0;
    var bookY = book.getBoundingClientRect().top + y - margin;
    return Math.abs(y - bookY) <= 48;
  }

  /* force is the first placement, before the reader has a scroll position.
     Later calls (fonts, load) only correct that placement, and only if the
     page is still resting on it. An unknown fragment does nothing.
     smooth follows the page’s own scroll setting, including reduced motion. */
  function placeLinkedBook(force, smooth) {
    var el = markLinkedBook();
    if (!el) return;
    var anchor = scrollAnchor(el);
    window.requestAnimationFrame(function () {
      window.requestAnimationFrame(function () {
        if (!el.isConnected || bookFromHash() !== el) return;
        if (!force && !stillOurs(el)) return;
        var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        var root = document.documentElement;
        var previous = root.style.scrollBehavior;
        if (!smooth || reduce) root.style.scrollBehavior = "auto";
        anchor.scrollIntoView({ block: "start" });
        if (!smooth || reduce) root.style.scrollBehavior = previous;
        anchorY = window.scrollY;
      });
    });
  }
})();
