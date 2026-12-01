const assert = require('node:assert/strict');
const api = require('../assets/site.js');

// Blog list items, as build.py writes them: tags = rubrique, type = format, year = date without dashes.
const items = [
  { title: 'Numérique et transformation structurelle', search: 'numerique CEDEAO transformation analyse', tags: ['developpement'], type: 'analyse', year: '20261014', index: 0 },
  { title: 'Comment lire un indicateur', search: 'indicateur méthode note', tags: ['donnees'], type: 'note', year: '20261012', index: 1 },
  { title: 'Régression de panel sous Stata', search: 'stata panel tutoriel', tags: ['econometrie'], type: 'tutoriel', year: '20261201', index: 2 }
];
const base = { theme: 'Tous', query: '', type: 'all', sort: 'newest' };
const visible = state => items.filter(item => api.matches(item, { ...base, ...state }));
assert.equal(visible({}).length, 3);
assert.equal(visible({ theme: 'donnees' }).length, 1);
assert.equal(visible({ type: 'tutoriel' }).length, 1);
assert.equal(visible({ theme: 'donnees', type: 'tutoriel' }).length, 0);
assert.equal(visible({ query: 'NUMERIQUE cedeao' }).length, 1);
assert.equal(visible({ query: 'methode' }).length, 1); // accent-insensitive
assert.equal(api.order(items, 'newest', 'fr')[0].index, 2);
assert.equal(api.order(items, 'oldest', 'fr')[0].index, 1);
assert.equal(api.order(items, 'title', 'fr')[0].index, 1);
assert.equal(items[0].index, 0); // Sorting must not mutate source order.
const loaded = api.readState(new URLSearchParams('theme=donnees&q=panel&type=note&sort=oldest'), ['Tous', 'donnees'], ['all', 'note']);
assert.deepEqual(loaded, { theme: 'donnees', query: 'panel', type: 'note', sort: 'oldest' });
assert.deepEqual(api.readState(new URLSearchParams('theme=x&type=y&sort=z'), ['Tous'], ['all']), base);
const written = api.writeState('https://example.test/blog/?campaign=x#main', loaded);
assert.deepEqual(api.readState(new URL(written, 'https://example.test').searchParams, ['Tous', 'donnees'], ['all', 'note']), loaded);
assert.equal(api.writeState('https://example.test/blog/?theme=donnees&q=a&type=note&sort=oldest', base), '/blog/');
const profiles = ['job', 'research', 'reader', 'other'];
assert.deepEqual(api.prefill(new URLSearchParams(''), profiles, false), { profile: 'job', message: '' });
assert.equal(api.prefill(new URLSearchParams('profile=reader'), profiles, false).profile, 'reader');
assert.equal(api.prefill(new URLSearchParams('profile=hack'), profiles, true).profile, 'job');
assert.equal(api.prefill(new URLSearchParams('project=M%C3%A9moire%20CEDEAO'), profiles, false).message, 'Au sujet de : Mémoire CEDEAO\n\n');
console.log('PASS: blog filters, accent-insensitive search, sorting, URL state and contact form prefill.');
