import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';

// Both hosts serve the same files, so every page names its address on the main site.
const site = 'https://anatomystudio.org/';
const read = (path) => readFileSync(new URL('../' + path, import.meta.url), 'utf8');
const only = (page, pattern, name) => {
  const found = [...page.matchAll(pattern)];
  assert.equal(found.length, 1, `Expected one ${name}`);
  return found[0][1];
};

const sitemap = read('public/sitemap.xml');
const listed = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1]);
assert.equal(new Set(listed).size, listed.length, 'Duplicate sitemap address');
assert(listed.includes(site), 'The sitemap needs the home page');
for (const url of listed) {
  assert(url.startsWith(site) && !/[?#]/.test(url), `${url}: use a plain address on the main site`);
  const path = url.slice(site.length);
  const file = path ? `public/${path}index.html` : 'web/index.html';
  assert(existsSync(new URL('../' + file, import.meta.url)), `${url}: missing ${file}`);
  const canonical = only(read(file), /<link rel="canonical" href="([^"]+)"/g, `canonical address in ${file}`);
  assert.equal(canonical, url, `${file}: canonical address differs from the sitemap`);
}

// Viewer pages: a unique description, a real picture and links back into the 3D view.
const descriptions = new Set();
for (const slug of ['cross-section-anatomy', 'pull-apart-anatomy', 'female-anatomy']) {
  const page = read(`public/${slug}/index.html`);
  assert(listed.includes(`${site}${slug}/`), `${slug}: missing from the sitemap`);
  descriptions.add(only(page, /<meta name="description" content="([^"]+)"/g, `description in ${slug}`));
  const picture = only(page, /<meta property="og:image" content="([^"]+)"/g, `share picture in ${slug}`);
  assert(existsSync(new URL('../public/' + picture.slice(site.length), import.meta.url)), `${slug}: missing picture`);
  assert.match(page, /href="\.\.\/\?[^"]*(?:section|layout)=/, `${slug}: link to a 3D view`);
  assert.match(page, /No anatomist has reviewed|no anatomist has reviewed/, `${slug}: state the review limit`);
  assert.doesNotMatch(page, /<script|style=/, `${slug}: keep the page static`);
}
assert.equal(descriptions.size, 3, 'Each viewer page needs its own description');

const robots = read('public/robots.txt');
assert.match(robots, /^User-agent: \*\r?\nAllow: \/$/m);
assert.doesNotMatch(robots, /^Disallow: \S/m, 'Do not block search engines');
assert(robots.includes(`Sitemap: ${site}sitemap.xml`));

const home = read('web/index.html');
const title = only(home, /<title>([^<]+)<\/title>/g, 'title');
const share = (name) => only(home, new RegExp(`<meta property="og:${name}" content="([^"]+)"`, 'g'), `og:${name}`);
assert(title.startsWith('Anatomy Studio: ') && title.length <= 60, 'Use a short, descriptive title');
assert.equal(share('title'), title);
assert.equal(share('url'), site);
assert.equal(share('site_name'), 'Anatomy Studio');
assert.doesNotMatch(share('description'), /\d+ (?:free )?labs/, 'Lab counts in the share card go out of date');
console.log(`Search tags validated: ${listed.length} addresses in the sitemap.`);
