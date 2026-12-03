/* Renders the library from books.json. To add a book, see README.md. */

(function () {
  var yearEl = document.getElementById("year");
  if (yearEl) {
    yearEl.textContent = String(new Date().getFullYear());
  }

  var booksEl = document.getElementById("books");
  if (!booksEl) return;

  /* The fragment is read before any book exists, so the browser cannot scroll
     to it yet. Keep that scroll ourselves until the book has been rendered. */
  var anchorY = null;

  booksEl.setAttribute("aria-busy", "true");
  booksEl.textContent = "";
  var loading = document.createElement("p");
  loading.className = "status";
  loading.textContent = "Loading the library.";
  booksEl.appendChild(loading);

  fetch("books.json")
    .then(function (response) {
      if (!response.ok) throw new Error("Could not load books.json");
      return response.json();
    })
    .then(function (books) {
      booksEl.textContent = "";
      if (!Array.isArray(books) || books.length === 0) {
        var empty = document.createElement("p");
        empty.className = "status";
        empty.textContent = "New volumes will be added here.";
        booksEl.appendChild(empty);
        return;
      }
      renderLibrary(books);
      placeLinkedBook(true);
      if (document.fonts && document.fonts.ready) {
        document.fonts.ready.then(function () {
          placeLinkedBook(false);
        });
      }
    })
    .catch(function () {
      booksEl.textContent = "";
      var error = document.createElement("p");
      error.className = "status";
      error.textContent = "The library could not be loaded.";
      booksEl.appendChild(error);
    })
    .finally(function () {
      booksEl.removeAttribute("aria-busy");
    });

  window.addEventListener("hashchange", function () {
    placeLinkedBook(true);
  });
  window.addEventListener("popstate", function () {
    placeLinkedBook(true);
  });
  window.addEventListener("load", function () {
    placeLinkedBook(false);
  });

  var usedSlugs = Object.create(null);

  function renderLibrary(books) {
    usedSlugs = Object.create(null);
    var groups = [];
    books.forEach(function (book) {
      var series = book.series ? String(book.series).trim() : "";
      var part = book.part ? String(book.part).trim() : "";
      var group = groups[groups.length - 1];
      if (!group || group.series !== series) {
        group = { series: series, parts: [] };
        groups.push(group);
      }
      var partGroup = group.parts[group.parts.length - 1];
      if (!partGroup || partGroup.name !== part) {
        partGroup = { name: part, books: [] };
        group.parts.push(partGroup);
      }
      partGroup.books.push(book);
    });

    var seenFirst = false;
    groups.forEach(function (group) {
      if (!group.series) {
        group.parts.forEach(function (partGroup) {
          partGroup.books.forEach(function (book) {
            booksEl.appendChild(renderBook(book, !seenFirst));
            seenFirst = true;
          });
        });
        return;
      }

      var section = document.createElement("section");
      section.className = "series";
      var heading = document.createElement("h2");
      heading.className = "series-heading";
      var headingText = document.createElement("span");
      headingText.textContent = group.series;
      heading.appendChild(headingText);
      section.appendChild(heading);

      var namedParts = group.parts.some(function (partGroup) {
        return partGroup.name;
      });
      group.parts.forEach(function (partGroup) {
        var parent = section;
        var level = "h3";
        if (namedParts && partGroup.name) {
          var partEl = document.createElement("section");
          partEl.className = "part";
          var partHeading = document.createElement("h3");
          partHeading.className = "part-heading";
          partHeading.textContent = partGroup.name;
          partEl.appendChild(partHeading);
          section.appendChild(partEl);
          parent = partEl;
          level = "h4";
        }
        partGroup.books.forEach(function (book) {
          parent.appendChild(renderBook(book, !seenFirst, level));
          seenFirst = true;
        });
      });
      booksEl.appendChild(section);
    });
  }

  function renderBook(book, isFirst, headingLevel) {
    var article = document.createElement("article");
    article.className = "book";
    var slug = claimSlug(book);
    if (slug) article.id = slug;

    var figure = document.createElement("figure");
    if (book.cover) {
      var picture = document.createElement("picture");
      if (book.coverWebp) {
        var source = document.createElement("source");
        source.type = "image/webp";
        source.srcset = book.coverWebp;
        picture.appendChild(source);
      }
      var img = document.createElement("img");
      img.src = book.cover;
      img.alt = book.coverAlt || coverAlt(book);
      img.width = 840;
      img.height = 1260;
      if (isFirst) img.setAttribute("fetchpriority", "high");
      img.decoding = "async";
      picture.appendChild(img);
      figure.appendChild(picture);
    }
    article.appendChild(figure);

    var body = document.createElement("div");
    body.className = "book-body";

    var title = document.createElement(headingLevel || "h3");
    var titleText = book.title || "Untitled";
    if (slug) {
      var link = document.createElement("a");
      link.className = "permalink";
      link.href = "#" + slug;
      link.textContent = titleText;
      link.addEventListener("click", function (event) {
        if (event.defaultPrevented || event.button !== 0) return;
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        if (window.location.hash !== link.hash) history.pushState(null, "", link.hash);
        placeLinkedBook(true, true);
      });
      title.appendChild(link);
    } else {
      title.textContent = titleText;
    }
    body.appendChild(title);

    if (book.subtitle) {
      var subtitle = document.createElement("p");
      subtitle.className = "subtitle";
      subtitle.textContent = book.subtitle;
      body.appendChild(subtitle);
    }

    var byline = document.createElement("p");
    byline.className = "byline";
    if (book.author) {
      var author = document.createElement("span");
      author.className = "author";
      author.textContent = book.author;
      byline.appendChild(author);
    }
    if (book.year !== undefined && book.year !== null && String(book.year) !== "") {
      if (book.author) {
        var sep = document.createElement("span");
        sep.className = "sep";
        sep.setAttribute("aria-hidden", "true");
        sep.textContent = "·";
        byline.appendChild(sep);
      }
      var year = document.createElement("span");
      year.className = "year";
      year.textContent = String(book.year);
      byline.appendChild(year);
    }
    if (byline.childNodes.length) body.appendChild(byline);

    if (book.description) {
      var blurb = document.createElement("div");
      blurb.className = "blurb";
      String(book.description)
        .split(/\n\s*\n/)
        .forEach(function (paragraph) {
          var text = paragraph.trim();
          if (!text) return;
          var p = document.createElement("p");
          appendRich(p, text);
          blurb.appendChild(p);
        });
      body.appendChild(blurb);
    }

    body.appendChild(buyOrSoon(book));
    article.appendChild(body);
    return article;
  }

  /* Explicit slug from books.json. Not derived from the title. */
  function claimSlug(book) {
    var slug = book.slug == null ? "" : String(book.slug).trim();
    if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slug)) return "";
    if (usedSlugs[slug] || document.getElementById(slug)) return "";
    usedSlugs[slug] = true;
    return slug;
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
        if (!force && anchorY === null) return;
        if (!force && Math.abs(window.scrollY - anchorY) > 48) return;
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

  function coverAlt(book) {
    var title = book.title || "this book";
    return book.author ? "Cover of " + title + " by " + book.author : "Cover of " + title;
  }

  function buyOrSoon(book) {
    var url = String(book.amazon || "").trim();
    if (/^https?:\/\//i.test(url)) {
      var link = document.createElement("a");
      link.className = "buy";
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "Buy on Amazon";
      var name = book.title ? "Buy " + book.title + " on Amazon" : "Buy on Amazon";
      link.setAttribute("aria-label", name);
      return link;
    }
    var soon = document.createElement("p");
    soon.className = "soon";
    soon.textContent = "Coming soon";
    return soon;
  }

  /* Asterisks mark italics: *like this*. Everything else is plain text. */
  function appendRich(parent, text) {
    var pattern = /\*([^*]+)\*/g;
    var last = 0;
    var match;
    while ((match = pattern.exec(text))) {
      if (match.index > last) {
        parent.appendChild(document.createTextNode(text.slice(last, match.index)));
      }
      var em = document.createElement("em");
      em.textContent = match[1];
      parent.appendChild(em);
      last = match.index + match[0].length;
    }
    if (last < text.length) {
      parent.appendChild(document.createTextNode(text.slice(last)));
    }
  }
})();
