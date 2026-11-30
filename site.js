/* Renders the library from books.json. To add a book, see README.md. */

(function () {
  var yearEl = document.getElementById("year");
  if (yearEl) {
    yearEl.textContent = String(new Date().getFullYear());
  }

  var booksEl = document.getElementById("books");
  if (!booksEl) return;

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
      books.forEach(function (book, index) {
        booksEl.appendChild(renderBook(book, index === 0));
      });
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

  function renderBook(book, isFirst) {
    var article = document.createElement("article");
    article.className = "book";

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

    var title = document.createElement("h3");
    title.textContent = book.title || "Untitled";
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
