# Thesauri Obliti

A static landing page for **Thesauri Obliti** (“forgotten treasures”), a small imprint of public-domain fantasy, science fiction, and gothic classics. GitHub Pages serves this repository from the root of `main` at [thesauriobliti.com](https://thesauriobliti.com).

There is no build step. The page is plain HTML, CSS, and one small script that reads `books.json`.

## Preview locally

`books.json` is loaded with `fetch`, so open the site through a local server rather than as a file.

```bash
python3 -m http.server
```

Then visit `http://localhost:8000`.

## Add a book

1. Export a cover about **800 pixels wide** (anywhere from 600 to 900 is fine), as both JPG and WebP, and put the files in `images/`. The painting on the current cover is `images/after-london.jpg` (840×1260) and `images/after-london.webp`.
2. Add an object to the array in `books.json`. The page lists books in that order. Books with the same `series` are grouped under that heading. A `part` adds a label inside the series, including when the part has only one book. Leave both out for the main list, which stays under The Library with no series name. Give the book a `slug` so it has a stable link.
3. Commit and push to `main`. GitHub Pages will publish the change. Nothing else has to be rebuilt.

A cover can be resized with ImageMagick:

```bash
magick original.png -resize 840x -strip -quality 82 images/my-book.jpg
magick original.png -resize 840x -strip -quality 78 images/my-book.webp
```

### Fields

| Field | Required | What to put |
| --- | --- | --- |
| `title` | yes | The title, as it should read on the page. The title is also the link to that book. |
| `slug` | yes | Stable id for the permalink. Lowercase letters, numbers, and hyphens only, such as `lilith`. The link is `/#lilith`, for example `https://thesauriobliti.com/#lilith`. Use the cover filename without its extension (`images/lilith.jpg` → `lilith`). It must be unique. Do not derive it from the title, and do not change it when the title is edited, or a link already shared will miss. |
| `subtitle` | no | Shown in italics under the title. Leave it out if the book has none. |
| `author` | yes | The author’s name. |
| `year` | yes | Year of first publication, as a number. |
| `series` | no | Series heading, exactly as it should read. Current series are `Svenska samlingen` and `Thesauri Obliti Junior`. Leave it out for the main list. |
| `part` | no | Part label inside a series, such as `English` or `Swedish`. Shown even when that part has one book. Leave it out when the series has no parts. |
| `cover` | yes | Path to the JPG, relative to `index.html`, such as `images/my-book.jpg`. |
| `coverWebp` | no | Path to the WebP. Browsers that understand it will use this and fall back to `cover`. |
| `coverAlt` | no | A short description of the cover image. If you leave it out, the page uses “Cover of {title} by {author}”. |
| `description` | yes | The blurb. See italics and paragraphs below. |
| `amazon` | yes | The full Amazon URL, starting with `https://`. Use `""` until the book is for sale. An empty URL is shown as **Coming soon**, not as a link. |

Example:

```json
{
  "title": "After London",
  "slug": "after-london",
  "subtitle": "or, Wild England",
  "author": "Richard Jefferies",
  "year": 1885,
  "cover": "images/after-london.jpg",
  "coverWebp": "images/after-london.webp",
  "coverAlt": "Cover of After London: a sunset over a wide lake, with a small boat, willows, and reeds.",
  "description": "First paragraph.\n\nWritten in 1885, *After London* is the title in italics.\n\nA Thesauri Obliti edition, with a new foreword.",
  "amazon": ""
}
```

When the book has a product page, replace `amazon` with the real link, for example `"https://www.amazon.com/dp/XXXXXXXXXX"`. The card then shows a **Buy on Amazon** button instead of “Coming soon”.

Opening `https://thesauriobliti.com/#after-london` scrolls to that book. A fragment that matches no slug does not change the library.

### Italics and paragraphs

`description` is plain text, not HTML.

- A blank line starts a new paragraph.
- Wrap a word or phrase in asterisks for italics: `*After London*`.

That is the same notation as the back-cover blurb. Do not put tags such as `<em>` in the file; the page escapes the text and only turns the asterisks into italics.

## GitHub Pages

This repository is a **project site**. It is separate from the user site `fredrikkoehler.github.io`, which already has its own custom domain. A project site can have a different domain. That does not move or replace the user site.

After this is merged to `main`, in the repository on GitHub:

1. Open **Settings → Pages**.
2. Under **Build and deployment**, set **Source** to **Deploy from a branch**.
3. Set the branch to **main** and the folder to **/ (root)**, then save.
4. Under **Custom domain**, enter `thesauriobliti.com` and save. The `CNAME` file in the repository root is that same domain. Confirm the field shows `thesauriobliti.com`.
5. Set the DNS records below at the registrar. Do this **after** the custom domain is saved on GitHub, so the name is already attached to this repository.
6. Wait until the Pages DNS check succeeds. Then turn on **Enforce HTTPS**. The checkbox can stay disabled for a while; GitHub says the certificate may take up to 24 hours. DNS itself can also take up to 24 hours to propagate, though it is often sooner.
7. Recommended: verify the domain so no other GitHub account can claim it. On the Pages screen, use the domain verification prompt. It asks for a TXT record whose hostname is `_github-pages-challenge-fredrikkoehler`. Copy the value from GitHub. It is unique to the account, so it is not listed here.

`.nojekyll` is in the repository root so Pages serves these files as they are and does not run Jekyll.

## DNS at Simply.com

Checked against [GitHub’s custom-domain documentation](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site) on 30 November 2026. The four A addresses and four AAAA addresses below are the ones GitHub publishes for GitHub Pages.

In the Simply.com control panel, open the domain and click **DNS**. Each record has a type, a hostname (`hostnavn`), and a value (`værdi`). For the apex, the hostname is `@`. If the panel shows the full name `thesauriobliti.com` instead of `@`, use that. Leave the TTL at the panel’s default, or use 3600.

### Apex `thesauriobliti.com`

Create one A record for each address:

| Type | Hostname | Value |
| --- | --- | --- |
| A | `@` | `185.199.108.153` |
| A | `@` | `185.199.109.153` |
| A | `@` | `185.199.110.153` |
| A | `@` | `185.199.111.153` |

AAAA records are optional. GitHub recommends them alongside the A records when the registrar supports IPv6. Simply.com does.

| Type | Hostname | Value |
| --- | --- | --- |
| AAAA | `@` | `2606:50c0:8000::153` |
| AAAA | `@` | `2606:50c0:8001::153` |
| AAAA | `@` | `2606:50c0:8002::153` |
| AAAA | `@` | `2606:50c0:8003::153` |

### `www.thesauriobliti.com`

| Type | Hostname | Value |
| --- | --- | --- |
| CNAME | `www` | `fredrikkoehler.github.io` |

The value is the account’s Pages host only. Do not append the repository name, and do not use the `*.pages.github.io` host shown in the repository settings. Pointing `www` at `fredrikkoehler.github.io` does not change the user site. GitHub looks at the name in the request and serves this repository, because this repository’s custom domain is `thesauriobliti.com`.

With the apex saved as the custom domain, GitHub redirects `www.thesauriobliti.com` to `thesauriobliti.com` once both records are in place.

### What not to change

- Replace any existing apex A or AAAA record that points at Simply’s web hosting or a parking page. Do not leave those in place next to the GitHub addresses.
- Replace a `www` CNAME that points somewhere other than `fredrikkoehler.github.io`.
- Do not create a CNAME on the apex. GitHub Pages wants A (and AAAA) records there. Do not point `www` at `thesauriobliti.com`; GitHub warns that a subdomain pointed at the apex will not get a working HTTPS certificate.
- Do not add a wildcard such as `*.thesauriobliti.com`.
- Leave MX records, and the TXT records used for mail, as they are if the domain should keep receiving email.

To check from a terminal, after the records have propagated:

```bash
dig thesauriobliti.com +noall +answer -t A
dig thesauriobliti.com +noall +answer -t AAAA
dig www.thesauriobliti.com +nostats +nocomments +nocmd
```

The A and AAAA answers should be the addresses in the tables. The `www` answer should be a CNAME to `fredrikkoehler.github.io`.
