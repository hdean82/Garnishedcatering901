# Site Addresses

- `/` is the site, `/contact` the request form, `/?client=1` the client area, `/?team=1` the Studio.
- Any other address shows `404.html` with a real not-found status (`not_found_handling` in `wrangler.jsonc`).
- A new address needs its own file in `dist`, the way `prepare-cloudflare-release.py` makes `contact.html`.
