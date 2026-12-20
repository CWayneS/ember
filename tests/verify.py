#!/usr/bin/env python3
"""Live verification of the running app in headless Chromium.

Serves the repo root on a local port, boots Ember with a fresh browser
profile (fresh OPFS, so first run seeds core.db + translations), drives it
with Playwright, and reports pass/fail per check plus any console errors.

Usage (from the repo root):
   python3 tests/verify.py popovers      # every ?/⚙ popover + bookmark prompt/dropdown
   python3 tests/verify.py smoke         # notes, tags, bookmarks, markups, all reference
                                         #   tabs, search, plans, template bar, templates,
                                         #   translation switch, split view, global settings
   python3 tests/verify.py indicators    # note/bookmark dots on a titled Psalm (verse=0 row)
   python3 tests/verify.py info          # Info tab: selection levels and the sections they open, the chapter
                                         #   title, hidden empty fields, split view's active pane, placeholders,
                                         #   people and places from context.db, and without it
   python3 tests/verify.py notes         # removing tags and verse anchors from a note, long anchors,
                                         #   a 300-note study: scrolling, find, autocomplete, in-place edits
   python3 tests/verify.py sw            # service worker installs and precaches every js/ file
   python3 tests/verify.py hebrew        # Hebrew word anatomy: TEHMC decode, pieces, affixes, Ketiv
   python3 tests/verify.py export        # readable export: one study and all studies, verse quotes,
                                         #   note text kept as text, unsaved typing included
   python3 tests/verify.py lexicon       # Hebrew lexicon: the spec's test words, safe rendering, every stored
                                         #   entry rendered, lazy open, offline message, single download
   python3 tests/verify.py offline       # language.db background download, offline use, failure and
                                         #   recovery states, single request, interrupted downloads
   python3 tests/verify.py storage       # search index after edits and its one-time repair, restoring deleted
                                         #   bundled plans, anchor lookups
                                         #   against a plain scan, empty and damaged core.db, persistent
                                         #   storage request and settings line
   python3 tests/verify.py controls      # reader and panel controls: side-by-side default, Keep and the
                                         #   remembered reference tab, verse per line, "KJV Genesis 1" nav
                                         #   row, the phone notice; each saved across a reload
   python3 tests/verify.py translations  # translation add-ons: catalog against the files, Add and Remove through
                                         #   the shelf, bad downloads, offline, orphans, restoring a backup
                                         #   from a machine with a different set, user tables keyed by verse
   python3 tests/verify.py updates       # installed data files replaced when the catalog's sha256 changes: hashed
                                         #   once, then never again; bad downloads, removed translations, offline
                                         #   (EMBER_BROWSER=firefox runs any browser scenario in Firefox)
   python3 tests/verify.py help          # help guide: every popover's link, sections and contents, rendering,
                                         #   closing leaves the app as it was, Help in search, offline
   python3 tests/verify.py fallback      # without full OPFS (none, no createWritable, refused): core.db and the
                                         #   translations in IndexedDB, restore, Add/Remove, updates, offline,
                                         #   backups moving between IndexedDB and OPFS
   python3 tests/verify.py boots         # warm-boot time to "app live": prints samples and the median
   python3 tests/verify.py dbsnapshot out.json          # results of ~36 db.js calls as JSON
   python3 tests/verify.py dbcompare before.json after.json

Use dbsnapshot before and after a db.js change and dbcompare the two files:
every key should be identical except the creation timestamps on seeded
user rows, which differ between runs.

Requires: python3, playwright (pip install playwright && playwright install chromium).
"""
import json, os, random, re, sqlite3, statistics, struct, subprocess, sys, time
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8765
URL  = f'http://localhost:{PORT}/'
SW_URL = URL.replace('localhost', '127.0.0.1')  # app.js registers the worker everywhere but 'localhost'

# Console errors matching any of these are not failures. (The FTS5→LIKE
# fallback used to log an error per search; it is a one-time warning now,
# and warnings are never collected — kept here in case an old build is run.)
KNOWN_ERRORS = ('FTS verse search failed',)


def start_server():
    p = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'],
                         cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.8)
    return p


class App:
    def __init__(self, page, ignore=lambda message: False):
        self.page = page
        self.errors = []
        page.on('pageerror', lambda e: self.errors.append(f'pageerror: {e}'))
        page.on('console', lambda m: self.errors.append(f'console.error: {m.text}')
                if m.type == 'error' and not ignore(m) and not any(k in m.text for k in KNOWN_ERRORS) else None)

    def boot(self, url=URL):
        self.page.goto(url)
        self.page.wait_for_selector('#loading.hidden', state='attached', timeout=180_000)
        self.page.wait_for_selector('#reader-pane-a .verse', timeout=30_000)

    def visible(self, sel):
        return self.page.evaluate(f"!document.querySelector('{sel}').classList.contains('hidden')")

    def open_popovers(self):
        return self.page.evaluate(
            "[...document.querySelectorAll('.help-popover')].filter(p => !p.classList.contains('hidden')).map(p => p.id)")

    def select_verse(self, verse_id):
        self.page.click(f'.verse[data-verse-id="{verse_id}"]')
        self.page.wait_for_timeout(100)

    def navigate(self, book, chapter):
        self.page.evaluate(f"import('./js/reader.js').then(m => m.navigateTo({book}, {chapter}))")
        self.page.wait_for_timeout(300)


FAILURES = []

def check(cond, msg):
    print(('  ok   ' if cond else '  FAIL ') + msg)
    if not cond:
        FAILURES.append(msg)


# ---------------------------------------------------------------- popovers
def scenario_popovers(app):
    p = app.page
    pairs = [
        ('#reader-help-btn', 'reader-help-popover'),
        ('#notes-panel .panel-help-btn', 'notes-help-popover'),
        ('#reference-panel .panel-help-btn', 'reference-help-popover'),
        ('#global-help-btn', 'global-help-popover'),
        ('#reader-settings-btn', 'reader-settings-popover'),
        ('#notes-panel .panel-settings-btn', 'notes-settings-popover'),
        ('#reference-panel .panel-settings-btn', 'reference-settings-popover'),
        ('#global-settings-btn', 'global-settings-popover'),
    ]
    for btn, pop in pairs:
        p.click(btn)
        check(app.open_popovers() == [pop], f'{btn} opens only {pop}')
        # positioned
        top = p.evaluate(f"document.getElementById('{pop}').style.top")
        check(top.endswith('px') and float(top[:-2]) > 0, f'{pop} positioned (top={top})')
        # click inside keeps it open
        p.click(f'#{pop}', position={'x': 5, 'y': 5})
        check(app.open_popovers() == [pop], f'click inside {pop} keeps it open')
        # toggle closes
        p.click(btn)
        check(app.open_popovers() == [], f'{btn} again closes {pop}')
    # opening one then another
    p.click('#reader-help-btn'); p.click('#global-settings-btn')
    check(app.open_popovers() == ['global-settings-popover'], 'opening a second popover closes the first')
    # outside click closes
    p.click('#global-header', position={'x': 2, 'y': 2})
    check(app.open_popovers() == [], 'outside click closes')
    # escape closes
    p.click('#notes-panel .panel-settings-btn')
    p.keyboard.press('Escape')
    check(app.open_popovers() == [], 'Escape closes')
    # settings controls still work
    p.click('#reader-settings-btn')
    before = p.evaluate("document.getElementById('font-size-display').textContent")
    p.click('#font-size-increase')
    after = p.evaluate("document.getElementById('font-size-display').textContent")
    check(before != after and app.open_popovers() == ['reader-settings-popover'], f'font +1 works inside popover ({before}->{after})')
    p.click('#font-size-reset')
    p.click('#reader-settings-btn')
    # reference default tab: choose Related, select a verse, tab should switch
    p.click('#reference-panel .panel-settings-btn')
    p.click('#reference-settings-popover [data-tab="related"]')
    p.keyboard.press('Escape')
    app.select_verse(1001001)
    active = p.evaluate("document.querySelector('#reference-tabs .tab-btn.active').dataset.tab")
    check(active == 'related', f'default reference tab applied on selection (got {active})')
    p.click('#reference-panel .panel-settings-btn'); p.click('#ref-tab-reset'); p.keyboard.press('Escape')
    # bookmark prompt: click inside input must keep it open; Escape closes; opening help closes prompt
    app.select_verse(1001002)
    p.click('#bookmark-btn')
    check(app.visible('#bookmark-prompt'), 'bookmark prompt opens')
    p.click('#bookmark-comment')
    check(app.visible('#bookmark-prompt'), 'click inside bookmark prompt keeps it open')
    p.click('#reader-help-btn')
    check(not app.visible('#bookmark-prompt') and app.open_popovers() == ['reader-help-popover'], 'opening help closes bookmark prompt')
    p.keyboard.press('Escape')
    # bookmark dropdown with no selection
    p.click('#reader-pane-a .pane-content', position={'x': 5, 'y': 5})
    p.click('#bookmark-btn')
    check(app.visible('#bookmark-dropdown'), 'bookmark dropdown opens with no selection')
    p.click('#global-help-btn')
    check(not app.visible('#bookmark-dropdown'), 'opening help closes bookmark dropdown')
    p.keyboard.press('Escape')
    return FAILURES


# ---------------------------------------------------------------- db snapshot
DB_EVAL = r"""
async () => {
  const db = await import('./js/db.js');
  const out = {};
  out.books = db.getBooks();
  out.book19 = db.getBook(19);
  out.translations = db.getTranslations();
  out.chapter = db.getChapter(1, 1, 1);
  out.chapterPs3 = db.getChapter(1, 19, 3).slice(0, 3);
  out.chapterASV = db.getChapter(2, 43, 3).slice(0, 2);
  out.verseCount = [db.getChapterVerseCount(19, 3), db.getChapterVerseCount(19, 119)];
  out.topics = db.getTopicsForVerse(1001001);
  out.topicVerses = db.getVersesForTopic(out.topics[0]?.name ?? 'god', 1, 5, 0);
  out.topicVerseCount = db.getTopicVerseCount(out.topics[0]?.name ?? 'god');
  out.crossrefs = db.getCrossReferencesForVerse(1001001);
  out.crossrefsAll = db.getCrossReferencesForVerse(1001001, { showAll: true }).length;
  out.search = db.search('beginning', 1);
  out.searchNotesShape = Object.keys(out.search);
  out.plans = db.getPlans();
  out.planDetail = (() => { const d = db.getPlanDetail(out.plans[0].id); return { ...d, days: d.days.slice(0, 3), dayCount: d.days.length }; })();
  out.plan = db.getPlan(out.plans[0].id);
  out.planDay = db.getPlanDayScripture(out.plans[0].id, 1);
  out.templates = db.getStudyTemplates();
  out.tags = db.getAllTags();
  out.bookmarks = db.getAllBookmarks().map(b => ({ ...b, created_at: null }));
  out.bookmarkChapter = [...db.getBookmarksForChapter(1, 1).entries()];
  out.bookmarkForVerse = db.getBookmarkForVerse(1001001);
  out.markupsChapter = db.getMarkupsForChapter(1001).map(m => ({ ...m, created_at: null, id: null }));
  out.existingMarkup = !!db.getExistingMarkup(1001001, null, 'highlight');
  out.notesForVerse = db.getNotesForVerse(1001001).map(n => ({ body: n.body, tags: n.tags.map(t => t.name), anchors: n.anchors.map(a => [a.verse_start, a.verse_end]), study_name: n.study_name }));
  out.userTags = db.getUserTagsForVerse(1001001);
  out.studies = db.getStudies().map(s => ({ name: s.name, note_count: s.note_count, status: s.status }));
  out.notesForTag = db.getNotesForTag('faith').map(n => ({ body: n.body, study_name: n.study_name, tags: n.tags.map(t => t.name) }));
  out.state = [db.getState('scripture_font_size'), db.getState('nonexistent_key')];
  out.words = await db.getOriginalWordsForVerses([1001001, 43001001]);
  out.wordsEmpty = await db.getOriginalWordsForVerses([]);
  out.lexicon = await db.getGreekLexiconEntry('G3056');
  out.lexiconNull = await db.getGreekLexiconEntry('NOPE');
  out.morph = await db.getGreekMorphCategories('V-PAP-NSM');
  out.morphEmpty = await db.getGreekMorphCategories('ZZZ');
  return out;
}
"""


def seed_user_data(app):
    """Create a study, a note with a tag on Gen 1:1, a bookmark, and a markup so
    the snapshot exercises user-table queries too."""
    p = app.page
    app.select_verse(1001001)
    p.click('#notes-tab-add')
    p.click('.add-note-btn')
    p.wait_for_selector('.note-block-body')
    p.click('.note-block-body')
    p.keyboard.type('In the beginning note')
    p.wait_for_timeout(1000)
    p.click('.note-block-tag-input')
    p.keyboard.type('faith')
    p.keyboard.press('Enter')
    p.wait_for_timeout(200)
    p.click('#bookmark-btn')
    p.fill('#bookmark-comment', 'first bookmark')
    p.click('#bookmark-save')
    p.wait_for_timeout(200)
    p.click('#markup-btn')
    p.click('.markup-tool')
    p.wait_for_timeout(200)


def scenario_dbsnapshot(app, out_path):
    seed_user_data(app)
    data = app.page.evaluate(DB_EVAL)
    with open(out_path, 'w') as fh:
        json.dump(data, fh, indent=1, sort_keys=True)
    print(f'  wrote {out_path} ({len(json.dumps(data))} bytes)')
    return FAILURES


def scenario_dbcompare(a, b):
    with open(a) as fa, open(b) as fb:
        da, db_ = json.load(fa), json.load(fb)
    for key in sorted(set(da) | set(db_)):
        same = json.dumps(da.get(key), sort_keys=True) == json.dumps(db_.get(key), sort_keys=True)
        check(same, f'{key} identical')
    return FAILURES


def check_grammar_decode(app):
    """Greek decode across every code in language.db, a compound code in the
    word card, and Hebrew's TEHMC decode lines and no-lexicon gap. Leaves John 1:1 selected
    with the Language tab open, as the smoke scenario had it."""
    p = app.page
    db = sqlite3.connect(f"file:{os.path.join(ROOT, 'data', 'language.db')}?mode=ro", uri=True)
    codes = [r[0] for r in db.execute(
        "SELECT DISTINCT morph_code FROM original_words WHERE language = 'greek' AND morph_code != ''")]
    # A term with no authored phrase renders as the bare term (or bare
    # category name, for an empty value) — see glossaryLine() in grammar-decode.js.
    bare_terms = [r[0] for r in db.execute(
        'SELECT raw_value FROM step_morphology_greek UNION SELECT category FROM step_morphology_greek')]
    db.close()
    res = p.evaluate("""async ([codes, bareTerms]) => {
        const g = await import('./js/grammar-decode.js');
        const bare = new Set([...bareTerms, '1st', '2nd', '3rd']);
        const undecoded = [], unphrased = [];
        for (const code of codes) {
            const parts = await g.decodeMorphCode(code);
            if (parts.length !== g.splitMorphCode(code).length) undecoded.push(code);
            for (const part of parts) for (const line of part.lines)
                if (line.split(' / ').some(term => bare.has(term))) unphrased.push(`${code}: ${line}`);
        }
        return { undecoded, unphrased };
    }""", [codes, bare_terms])
    check(not res['undecoded'], f"all {len(codes)} Greek morph codes decode every part {res['undecoded'][:5]}")
    check(not res['unphrased'], f"every decoded term has authored wording {res['unphrased'][:5]}")

    # compound code in the word card: Matthew 2:8 κἀγὼ = P-1NS + G2532=CONJ
    app.navigate(40, 2)
    app.select_verse(40002008)
    p.click('#reference-tabs [data-tab="language"]')
    p.wait_for_selector('.language-word-row', timeout=30_000)
    p.locator('.language-word-row', has_text='κἀγὼ').click()
    p.wait_for_selector('.language-word-card')
    p.locator('.language-card-member', has_text='κἀγὼ').locator('.language-card-more-btn').click()
    p.wait_for_selector('.language-card-tier2')
    tier2 = p.locator('.language-card-member', has_text='κἀγὼ').locator('.language-card-tier2')
    check(tier2.locator('.language-morph-decode-part-heading').count() == 2, 'compound code shows both parts')
    check('G2532' in tier2.locator('.language-morph-decode-crossref').inner_text(), 'compound code shows cross-reference line')

    # Hebrew: TEHMC decode lines (Hebrew Word Anatomy spec), and a Lexicon link (Hebrew_Lexicon_Spec)
    app.navigate(1, 1)
    app.select_verse(1001001)
    p.click('#reference-tabs [data-tab="language"]')
    p.wait_for_selector('.language-word-row .language-hebrew', timeout=30_000)
    p.locator('.language-word-row').first.click()
    p.locator('.language-card-more-btn').first.click()
    p.wait_for_selector('.language-card-tier2')
    check(p.evaluate("document.querySelectorAll('.language-card-tier2 .language-morph-decode-line').length") > 0, 'Hebrew shows decode lines')
    check(p.evaluate("document.querySelectorAll('.language-card-lexicon-btn').length") == 1, 'Hebrew shows a Lexicon button')

    app.navigate(43, 1)
    app.select_verse(43001001)
    p.click('#reference-tabs [data-tab="language"]')
    p.wait_for_selector('.language-word-row .language-greek', timeout=30_000)


# ---------------------------------------------------------------- smoke
def check_scripture_search(app):
    """Scripture search runs on each translation's FTS4 index: whole words, a trailing *
    for a prefix, quotes for a phrase, and no input can make the MATCH malformed, there
    or in notes search, which builds its MATCH the same way."""
    p = app.page
    warnings = []
    p.on('console', lambda msg: warnings.append(msg.text) if msg.type == 'warning' and 'FTS' in msg.text else None)
    res = p.evaluate("""async () => {
        const db = await import('./js/db.js');
        const texts = (query, translation = 1) => db.search(query, translation).verses.map(v => v.text.toLowerCase());
        const love = texts('love');
        return {
            love: love.length,
            loveWhole: love.every(t => /(^|[^a-z])love([^a-z]|$)/.test(t)),
            prefixFindsLoved: texts('loved*').length > 0 && texts('love*').some(t => /loved|loveth|lovely/.test(t)),
            phrase: db.search('"in the beginning"', 1).verses.map(v => v.id),
            reversedPhrase: db.search('"beginning the in"', 1).verses.length,
            hostile: ['love"', '"', '-', 'NOT', 'faith OR', '(', '*', 'son-in-law', "don't"].map(q => texts(q, 3).length),
            webTitle: db.search('"fled from Absalom"', 3).verses.map(v => v.id),
            webVerse1: db.getChapter(3, 19, 3).slice(0, 2).map(v => [v.verse, v.text.slice(0, 20)]),
        };
    }""")
    check(res['love'] > 0 and res['loveWhole'], f"'love' finds whole words only, not glove or beloved ({res['love']} results)")
    check(res['prefixFindsLoved'], "'love*' finds loved")
    check(1001001 in res['phrase'] and 43001001 in res['phrase'], f"a quoted phrase finds Gen 1:1 and John 1:1 ({res['phrase'][:5]})")
    check(res['reversedPhrase'] == 0, 'a quoted phrase must appear in order')
    check(not warnings, f'stray quotes, hyphens and operators never fail Scripture search ({res["hostile"]}, {warnings})')
    # Notes search shares the same expression; a malformed one would log a console
    # error, which every scenario fails on.
    check(19003000 in res['webTitle'], f"WEB Psalm 3's title is its verse 0, and searchable ({res['webTitle']})")
    check(res['webVerse1'][0][0] == 0 and res['webVerse1'][1] == [1, 'LORD, how my adversa'], f'WEB Psalm 3:1 starts with the psalm, not the title ({res["webVerse1"]})')

    # The reader shows WEB's own title wording in the title row.
    p.evaluate("import('./js/reader.js').then(r => r.navigateTo(19, 3))")
    p.click('#reader-pane-a .pane-book-btn')
    p.click('.translation-btn:has-text("WEB")')
    p.keyboard.press('Escape')
    p.wait_for_timeout(300)
    title = p.evaluate("document.querySelector('#reader-pane-a .verse.verse-title')?.textContent")
    check(title == 'A Psalm by David, when he fled from Absalom his son.', f'WEB Psalm 3 title row ({title!r})')

    # The Info tab lists the headings WEB keeps out of its verse text.
    headings = lambda: p.evaluate("""[...document.querySelectorAll('#info-tab .ref-heading-item')]
        .map(item => item.textContent)""")
    p.click('#reference-tabs [data-tab="info"]')
    app.navigate(19, 119)
    app.select_verse(19119009)
    found = headings()
    check(len(found) == 22 and found[0] == 'ALEPHbefore 119:1' and found[1] == 'BETHbefore 119:9',
          f'Info tab: Psalm 119 letter headings in WEB ({len(found)}: {found[:2]})')
    app.navigate(19, 42)
    app.select_verse(19042001)
    check(headings() == ['BOOK 2before the title'], f'Info tab: a heading before a Psalm title ({headings()})')
    app.navigate(22, 1)
    app.select_verse(22001004)
    found = headings()
    check('Friendsin 1:4, before “We will be glad and rejoice…”' in found and found[0] == 'Belovedbefore 1:2',
          f'Info tab: Song of Songs speakers, before and inside a verse ({found[:4]})')
    p.click('#reader-pane-a .pane-book-btn')
    p.click('.translation-btn:has-text("KJV")')
    p.keyboard.press('Escape')
    p.wait_for_timeout(300)
    check(headings() == [], f'Info tab: no headings section once the pane shows KJV ({headings()})')


def scenario_smoke(app):
    p = app.page
    seed_user_data(app)
    check(p.evaluate("document.querySelectorAll('.note-indicator').length") >= 1, 'note indicator rendered')
    check(p.evaluate("document.querySelectorAll('.bookmark-indicator').length") >= 1, 'bookmark indicator rendered')
    check(p.evaluate("!!document.querySelector('.verse[data-verse-id=\"1001001\"][class*=markup-]')"), 'markup class applied')
    # markup survives a re-render (initial-render path) and clears via toggle (refresh path)
    p.click('#reader-pane-a .pane-next'); p.wait_for_timeout(150); p.click('#reader-pane-a .pane-prev'); p.wait_for_timeout(150)
    check(p.evaluate("!!document.querySelector('.verse[data-verse-id=\"1001001\"][class*=markup-]')"), 'markup class re-applied after chapter re-render')
    app.select_verse(1001001)
    p.click('.markup-tool'); p.wait_for_timeout(150)
    check(not p.evaluate("!!document.querySelector('.verse[data-verse-id=\"1001001\"][class*=markup-]')"), 'same tool again removes the markup class')
    p.click('.markup-tool'); p.wait_for_timeout(150)
    # range markup: shift-select 1:2-1:4 then apply → three verses classed; both edges and middle
    p.click('.verse[data-verse-id="1001004"]', modifiers=['Shift']); p.wait_for_timeout(100)
    check(p.evaluate("document.querySelectorAll('.verse.selected').length") == 4, 'shift-click range selects 1:1-1:4')
    # programmatic range selection (cross-ref path) mirrors click selection
    sel = p.evaluate("""import('./js/selection.js').then(m => { m.selectVerseRange(1001006, 1001008); return [document.querySelectorAll('.verse.selected').length, m.getSelectedVerses()]; })""")
    check(sel == [3, [1001006, 1001007, 1001008]], f'selectVerseRange selects 1:6-1:8 ({sel})')
    sel = p.evaluate("""import('./js/selection.js').then(m => { m.selectVerseRange(1001010); return [document.querySelectorAll('.verse.selected').length, m.getSelectedVerses(), document.querySelector('.verse.selected').classList.contains('glow')]; })""")
    check(sel == [1, [1001010], True], f'selectVerseRange single verse glows ({sel})')
    app.select_verse(1001001)
    check(p.evaluate("document.querySelectorAll('#notes-active-view .tag-chip').length") == 1, 'tag chip on note')
    # reference tabs
    p.click('#reference-tabs [data-tab="info"]')
    check(p.evaluate("document.querySelectorAll('#info-tab .ref-note-card').length") == 1, 'info tab shows note')
    p.click('#reference-tabs [data-tab="tags"]')
    check(p.evaluate("document.querySelectorAll('#tags-tab .tag-chip').length") >= 2, 'tags tab has topics + user tag')
    p.click('#reference-tabs [data-tab="related"]')
    n = p.evaluate("document.querySelectorAll('#related-tab .ref-crossref-btn').length")
    check(n > 0, f'related tab has cross-refs ({n})')
    p.click('#related-tab .ref-crossref-btn')
    p.wait_for_timeout(300)
    check(p.evaluate("document.querySelectorAll('.verse.selected').length") >= 1, 'cross-ref navigation selects target')
    # language tab
    app.navigate(43, 1)
    app.select_verse(43001001)
    p.click('#reference-tabs [data-tab="language"]')
    p.wait_for_selector('.language-word-row', timeout=120_000)
    p.click('.language-word-row')
    p.wait_for_selector('.language-word-card')
    p.click('.language-card-more-btn')
    p.wait_for_selector('.language-card-tier2')
    check(p.evaluate("document.querySelectorAll('.language-morph-decode-line').length") > 0, 'morph decode lines render')
    lex_btn = p.query_selector('.language-card-lexicon-btn')
    if lex_btn:
        lex_btn.click(); p.wait_for_selector('.language-card-lexicon')
        check(True, 'lexicon tier renders')
    check_grammar_decode(app)
    # tag view
    p.click('#notes-active-view .tag-chip')
    p.wait_for_timeout(300)
    check(p.evaluate("document.querySelectorAll('#notes-active-view .note-block').length") >= 1, 'tag view renders')
    # all studies
    p.click('#notes-tabs [data-study-id="all"]')
    check(p.evaluate("document.querySelectorAll('.study-list-item').length") == 1, 'all studies lists the study')
    # search
    p.fill('#search-input', 'beginning')
    p.wait_for_timeout(500)
    check(p.evaluate("document.querySelectorAll('.search-result-item').length") > 0, 'search returns results')
    p.fill('#search-input', 'k:first')
    p.wait_for_timeout(500)
    check(p.evaluate("document.querySelectorAll('.search-result-item').length") == 1, 'bookmark prefix search')
    p.keyboard.press('Escape')
    check_scripture_search(app)
    # plans
    p.click('#reference-tabs [data-tab="plans"]')
    check(p.evaluate("document.querySelectorAll('.plan-card').length") == 3, 'three bundled plans')
    p.click('.plan-card-info')
    p.wait_for_selector('.plan-detail-dialog')
    check(p.evaluate("document.querySelectorAll('.plan-detail-day-row').length") > 300, 'plan detail day list')
    # shared confirm dialog: Restart → Escape cancels; Delete → Cancel button cancels
    p.click('.plan-detail-restart')
    p.wait_for_selector('.plan-confirm-line')
    check(p.evaluate("document.querySelector('.plan-metadata-dialog h2').textContent").startswith('Restart'), 'restart confirm dialog opens')
    p.keyboard.press('Escape')
    check(p.evaluate("!document.querySelector('.plan-confirm-line') && !!document.querySelector('.plan-detail-dialog')"), 'Escape cancels confirm, detail popover stays')
    p.click('.plan-detail-delete')
    p.wait_for_selector('.plan-metadata-confirm.danger')
    p.click('.plan-metadata-cancel')
    check(p.evaluate("document.querySelectorAll('.plan-card').length") == 3, 'Cancel leaves all three plans')
    p.click('.plan-detail-continue')
    p.wait_for_timeout(300)
    check(not app.visible('#template-bar'), 'template bar shown') if False else check(app.visible('#template-bar'), 'template bar shown')
    p.click('#template-bar-next'); p.wait_for_timeout(200)
    p.click('#template-bar-close')
    p.click('#reference-tabs [data-tab="plans"]')  # plan navigation opened the Info tab
    p.click('.plans-subtab-btn[data-subtab="study-templates"]')
    check(p.evaluate("document.querySelectorAll('.template-card').length") == 3, 'three templates')
    p.click('.template-card')
    p.wait_for_selector('.plan-metadata-dialog')
    p.click('.plan-metadata-confirm')
    p.wait_for_timeout(300)
    check(p.evaluate("document.querySelectorAll('#notes-active-view .note-block').length") >= 4, 'template generated study')
    # translation switch + split
    p.click('#reader-pane-a .pane-book-btn')
    p.click('.translation-btn:has-text("ASV")')
    p.keyboard.press('Escape')
    check(p.evaluate("document.querySelector('#reader-pane-a .translation-label').textContent") == 'ASV', 'translation switch')
    p.click('#split-toggle-btn')
    check(p.evaluate("document.querySelectorAll('#reader-pane-b .verse').length") > 0, 'split pane renders')
    p.click('#split-toggle-btn')
    # global settings sections
    p.click('#global-settings-btn')
    check(p.evaluate("document.querySelectorAll('#global-settings-popover .settings-section').length") == 2, 'global settings sections')
    # restore flow up to the confirm dialog, then cancel — feeds the real core.db so validation passes
    with p.expect_file_chooser() as chooser_info:
        p.click('#global-settings-popover .settings-action-btn.danger')
    chooser_info.value.set_files(os.path.join(ROOT, 'data', 'core.db'))
    p.wait_for_selector('.plan-metadata-confirm.danger', timeout=60_000)
    check(p.evaluate("document.querySelector('.plan-metadata-dialog h2').textContent") == 'Restore from backup?', 'restore confirm dialog opens')
    p.click('.plan-metadata-overlay', position={'x': 3, 'y': 3})  # backdrop click cancels
    p.wait_for_timeout(300)
    check(p.evaluate("!document.querySelector('.plan-metadata-overlay')"), 'backdrop click cancels restore')
    check(p.evaluate("document.querySelectorAll('.study-list-item, #notes-active-view .note-block').length") > 0, 'nothing reloaded after cancel')
    p.keyboard.press('Escape')
    # delete note + study
    p.click('#notes-tabs [data-study-id="all"]')
    p.once('dialog', lambda d: d.accept())
    p.click('.study-list-delete')
    p.wait_for_timeout(300)
    check(p.evaluate("document.querySelectorAll('.study-list-item').length") == 1, 'study deleted (template study remains)')
    return FAILURES


# ---------------------------------------------------------------- notes
def scenario_notes(app):
    """Removing a tag and removing a verse anchor from a note, and the
    reference panel / reader indicators following each write."""
    p = app.page
    labels = p.evaluate("""import('./js/db.js').then(db => [
        db.formatReference(1001001), db.formatReference(1001001, 1001001), db.formatReference(1001001, 1001003),
        db.formatReference(1001030, 1002005), db.formatReference(1050026, 2001001), db.formatReference(99001001)])""")
    check(labels == ['Genesis 1:1', 'Genesis 1:1', 'Genesis 1:1–3', 'Genesis 1:30–2:5', 'Genesis 50:26–Exodus 1:1', 'Book 99 1:1'],
          f'formatReference shapes ({labels})')
    seed_user_data(app)  # study + note on Gen 1:1 tagged 'faith', bookmark, markup
    check(p.evaluate("document.querySelectorAll('#notes-active-view .tag-chip-editable').length") == 1, 'editable tag chip present')
    check(p.evaluate("document.querySelectorAll('#tags-tab .tag-chip:not(.system-tag)').length") == 1, 'Tags tab shows the user tag after Enter-key add')
    # autocomplete must still exclude the applied tag despite the ✕ in chip text
    p.click('.note-block-tag-input'); p.keyboard.type('fai')
    check(p.evaluate("document.querySelectorAll('.tag-suggestion-item').length") == 0, 'autocomplete excludes already-applied tag')
    p.keyboard.press('Escape'); p.fill('.note-block-tag-input', '')
    # remove the tag
    p.click('.tag-chip-remove')
    p.wait_for_timeout(200)
    check(p.evaluate("document.querySelectorAll('#notes-active-view .tag-chip').length") == 0, 'tag chip removed from note')
    check(p.evaluate("document.querySelectorAll('#tags-tab .tag-chip:not(.system-tag)').length") == 0, 'Tags tab no longer lists the removed tag')
    tags_in_db = p.evaluate("import('./js/db.js').then(db => db.getUserTagsForVerse(1001001))")
    check(tags_in_db == [], f'tag assignment gone from db ({tags_in_db})')
    # attach a second verse, then remove the first
    app.select_verse(1001003)
    p.click('.note-block-attach-btn')
    p.wait_for_timeout(200)
    check(p.evaluate("document.querySelectorAll('#notes-active-view .note-block-anchor').length") == 2, 'second anchor attached')
    p.click('.note-block-anchor-remove')  # first chip = Gen 1:1
    p.wait_for_timeout(300)
    anchors = p.evaluate("[...document.querySelectorAll('#notes-active-view .note-block-anchor-link')].map(a => a.textContent)")
    check(anchors == ['Genesis 1:3'], f'first anchor removed, second kept ({anchors})')
    check(not p.evaluate("!!document.querySelector('.verse[data-verse-id=\"1001001\"] .note-indicator')"), 'reader dot gone from Gen 1:1')
    check(p.evaluate("!!document.querySelector('.verse[data-verse-id=\"1001003\"] .note-indicator')"), 'reader dot present on Gen 1:3')
    # range anchor coalesced from two rows removes as one chip
    app.select_verse(1001004)
    p.click('.note-block-attach-btn'); p.wait_for_timeout(200)
    anchors = p.evaluate("[...document.querySelectorAll('#notes-active-view .note-block-anchor-link')].map(a => a.textContent)")
    check(anchors == ['Genesis 1:3–4'], f'contiguous anchors coalesce into one chip ({anchors})')
    p.click('.note-block-anchor-remove'); p.wait_for_timeout(300)
    rows = p.evaluate("import('./js/db.js').then(db => db.getNotesForVerse(1001003).length + db.getNotesForVerse(1001004).length)")
    check(rows == 0 and p.evaluate("document.querySelectorAll('#notes-active-view .note-block-anchor').length") == 0, f'coalesced chip removal deletes both rows ({rows})')
    check_long_anchors(p)
    check_note_lists(p)
    check_long_study(p)
    check_save_after_leaving(p)
    return FAILURES


def check_save_after_leaving(p):
    """A save can fire after its study stopped showing. The view is hidden for All Studies
    and rebuilt for another study, and innerText loses line breaks in both, so the text
    has to be read while the block is still on screen."""
    body_of = lambda study: p.evaluate(f"import('./js/db.js').then(db => db.getNotesForStudy({study})[0].body)")
    p.click('#notes-tab-add')
    study = p.evaluate("import('./js/panels.js').then(m => m.getActiveStudyId())")
    p.click('.add-note-btn'); p.wait_for_timeout(150)

    p.click('.note-block-body'); p.keyboard.type('one'); p.keyboard.press('Enter'); p.keyboard.type('two')
    p.click('#notes-tabs [data-study-id="all"]')
    p.wait_for_timeout(1100)
    body = body_of(study)
    check(body == 'one\ntwo', f"switching to All Studies before the save keeps line breaks ({body!r})")

    p.click(f'#notes-tabs [data-study-id="{study}"]'); p.wait_for_timeout(150)
    shown = p.evaluate("document.querySelector('#notes-active-view .note-block-body').innerText")
    check(shown == 'one\ntwo', f"reopened note shows its line breaks ({shown!r})")

    p.click('.note-block-body'); p.keyboard.press('Control+End'); p.keyboard.press('Enter'); p.keyboard.type('three')
    p.click('#notes-tab-add')
    p.wait_for_timeout(1100)
    body = body_of(study)
    check(body == 'one\ntwo\nthree', f"switching to another study before the save keeps line breaks ({body!r})")

    # leaving and straight back: the rebuilt block has to show what was just typed
    note = lambda: p.evaluate(f"import('./js/db.js').then(db => db.getNotesForStudy({study})[0])")
    p.click(f'#notes-tabs [data-study-id="{study}"]'); p.wait_for_timeout(150)
    p.click('.note-block-body'); p.keyboard.press('Control+End'); p.keyboard.type(' four')
    p.evaluate(f"""(() => {{
        document.querySelector('#notes-tabs [data-study-id="all"]').click();
        document.querySelector('#notes-tabs [data-study-id="{study}"]').click();
    }})()""")
    shown = p.evaluate("document.querySelector('#notes-active-view .note-block-body').textContent")
    check(shown == 'one\ntwo\nthree four', f"returning before the save shows the new text ({shown!r})")
    written = note()
    check(written['body'] == shown, f"leaving the study writes the save straight away ({written['body']!r})")
    p.wait_for_timeout(1100)
    check(note()['modified_at'] == written['modified_at'], 'the timer does not write it a second time')
    p.click('.note-block-body'); p.keyboard.press('Control+End'); p.keyboard.type(' five')
    p.wait_for_timeout(1100)
    body = note()['body']
    check(body == 'one\ntwo\nthree four five', f"typing after returning keeps the earlier words ({body!r})")

    # deleting still cancels a pending save
    p.click('.note-block-body'); p.keyboard.press('Control+End'); p.keyboard.type(' six')
    p.once('dialog', lambda dialog: dialog.accept())
    p.click('.note-block-delete')
    p.click('#notes-tabs [data-study-id="all"]')
    p.wait_for_timeout(1100)
    left = p.evaluate(f"import('./js/db.js').then(db => db.getNotesForStudy({study}).length)")
    check(left == 0, f"deleting a note with a pending save leaves it deleted ({left})")


def check_note_lists(p):
    """attachTagsAndAnchors() fetches for the whole list at once: each note must
    still get its own rows, in insertion order, and notes with none get empty lists."""
    res = p.evaluate("""async () => {
        const db = await import('./js/db.js');
        const a = db.saveNote('list a', [{ verseStart: 2001003, verseEnd: null }, { verseStart: 2001001, verseEnd: 2001002 }], ['zebra', 'apple', 'mango'], null);
        const b = db.saveNote('list b', [{ verseStart: 2001001, verseEnd: null }], [], null);
        const notes = db.getNotesForVerse(2001001);
        const shape = id => { const n = notes.find(n => n.id === id); return { tags: n.tags.map(t => t.name), anchors: n.anchors.map(x => [x.note_id, x.verse_start, x.verse_end]), tagKeys: Object.keys(n.tags[0] ?? {}) }; };
        return { a, b, noteA: shape(a), noteB: shape(b), noStudy: db.getNotesForStudy(-1), noTag: db.getNotesForTag('no-such-tag') };
    }""")
    check(res['noteA']['tags'] == ['zebra', 'apple', 'mango'], f"tags keep insertion order ({res['noteA']['tags']})")
    check(res['noteA']['tagKeys'] == ['id', 'name', 'type'], f"tag rows keep their shape ({res['noteA']['tagKeys']})")
    check(res['noteA']['anchors'] == [[res['a'], 2001003, None], [res['a'], 2001001, 2001002]], f"anchors keep insertion order ({res['noteA']['anchors']})")
    check(res['noteB']['tags'] == [] and res['noteB']['anchors'] == [[res['b'], 2001001, None]], f"a note without tags gets an empty list ({res['noteB']})")
    check(res['noStudy'] == [] and res['noTag'] == [], 'no matching notes returns an empty list')


LONG_STUDY_NOTES = 300

def check_long_study(p):
    """Off-screen blocks skip layout and paint (content-visibility) and edits update one
    block in place: everything that needs a block must still work, and the view must not jump."""
    study_id = p.evaluate(f"""async () => {{
        const db = await import('./js/db.js');
        const panels = await import('./js/panels.js');
        document.querySelector('#notes-tab-add').click();
        const studyId = panels.getActiveStudyId();
        // Every saveNote() exports the whole database (about 24 MB) for the storage
        // worker. 300 in one loop held 9 GB at once and sometimes crashed the page
        // ("Target crashed"); no user can save that fast. So the loop's saves each
        // write a placeholder, and one real save follows. initSqlJs() hands back
        // the app's own module, so this is the prototype its Database uses.
        const prototype = (await window.initSqlJs({{ locateFile: file => `./js/vendor/${{file}}` }})).Database.prototype;
        const realExport = prototype.export;
        prototype.export = () => new Uint8Array(0);
        try {{
            for (let i = 0; i < {LONG_STUDY_NOTES}; i++) {{
                // Heights vary, so they differ from the estimate the browser starts from.
                const body = i === {LONG_STUDY_NOTES - 20} ? 'needle-far-down' : `long study note ${{i}} ` + 'word '.repeat(i % 7 * 40);
                db.saveNote(body, [{{ verseStart: 1001001 + (i % 30), verseEnd: null }}], i % 3 ? [] : [`long-study-tag-${{i % 8}}`], studyId);
            }}
        }} finally {{
            prototype.export = realExport;
        }}
        db.setState('long_study_seeded', '1');  // the one real save
        document.querySelector('#notes-tabs [data-study-id="all"]').click();
        panels.openStudy(studyId, 'Long study');
        return studyId;
    }}""")
    p.wait_for_timeout(300)
    view = "document.querySelector('#notes-active-view')"
    top_note = f"""(() => {{
        const top = {view}.getBoundingClientRect().top;
        const block = [...{view}.querySelectorAll('.note-block')].find(b => b.getBoundingClientRect().bottom > top);
        return {{ id: Number(block.dataset.noteId), offset: block.getBoundingClientRect().top - top }};
    }})()"""
    scroll_to_middle = f"""async () => {{
        const view = {view};
        view.scrollTop = view.scrollHeight / 2;
        await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    }}"""

    states = p.evaluate(f"""(() => {{
        const blocks = [...{view}.querySelectorAll('.note-block')];
        const painted = b => b.checkVisibility({{ contentVisibilityAuto: true }});
        const inner = b => b.querySelector('.note-block-body');
        return {{ blocks: blocks.length, first: painted(inner(blocks[0])), last: painted(inner(blocks.at(-1))) }};
    }})()""")
    check(states['blocks'] == LONG_STUDY_NOTES, f"every note has a block in the DOM ({states['blocks']})")
    check(states['first'] and not states['last'], f"on-screen block rendered, far-off block skipped ({states})")
    check(p.evaluate("window.find('needle-far-down')"), 'find reaches text in a block that was skipped')
    p.evaluate("getSelection().removeAllRanges()")

    # scrolling up through blocks whose real height differs from the estimate
    p.evaluate(scroll_to_middle)
    p.wait_for_timeout(100)
    before = p.evaluate(top_note)
    p.evaluate(f"{view}.scrollBy(0, -300)")
    p.wait_for_timeout(200)
    after = p.evaluate(top_note)
    check(0 <= before['id'] - after['id'] <= 3, f"scrolling up 300 px moves a few notes, not a long way ({before['id']} → {after['id']})")

    # tag autocomplete overflows its block: it has to stay visible
    p.evaluate(scroll_to_middle)
    p.wait_for_timeout(100)
    target = p.evaluate(top_note)['id']
    input_sel = f'[data-note-id="{target}"] .note-block-tag-input'
    p.click(input_sel); p.keyboard.type('long-st')
    p.wait_for_selector(f'[data-note-id="{target}"] .tag-suggestion-item')
    clipped = p.evaluate(f"""(() => {{
        const block = document.querySelector('[data-note-id="{target}"]');
        const list = block.querySelector('.note-block-tag-suggestions').getBoundingClientRect();
        const centre = item => {{ const r = item.getBoundingClientRect(); return {{ x: r.left + r.width / 2, y: r.top + r.height / 2 }}; }};
        // An item whose centre is past the block's edge: the part clipping would cut off.
        const item = [...block.querySelectorAll('.tag-suggestion-item')].find(item => {{
            const y = centre(item).y;
            return y > block.getBoundingClientRect().bottom && y < list.bottom;
        }});
        if (!item) return {{ overflows: false, visible: false }};
        const point = centre(item);
        return {{ overflows: true, visible: document.elementFromPoint(point.x, point.y) === item }};
    }})()""")
    check(clipped['overflows'], f"autocomplete list extends past its block ({clipped})")
    check(clipped['visible'], f"the part past the block can be hit, not clipped ({clipped})")
    p.keyboard.press('Escape'); p.fill(input_sel, '')

    # autosave after scrolling the edited block out of view keeps its line breaks
    note_sel = f'[data-note-id="{target}"] .note-block-body'
    p.click(note_sel); p.keyboard.press('Control+End')
    p.keyboard.type('edited'); p.keyboard.press('Enter'); p.keyboard.type('second line')
    p.evaluate(f"document.activeElement.blur(); getSelection().removeAllRanges(); {view}.scrollTop = 0;")
    p.wait_for_timeout(100)
    check(p.evaluate(f"!document.querySelector('{note_sel}').checkVisibility({{ contentVisibilityAuto: true }})"), 'edited block is skipped while its save is pending')
    p.wait_for_timeout(1000)
    body = p.evaluate(f"import('./js/db.js').then(db => db.getNotesForStudy({study_id}).find(n => n.id === {target}).body)")
    check(body.endswith('edited\nsecond line'), f"autosave of a skipped block keeps line breaks ({body[-24:]!r})")

    # attaching a verse keeps the scroll position and unsaved typing
    p.evaluate(scroll_to_middle)
    p.wait_for_timeout(100)
    app_select = '.verse[data-verse-id="1001005"]'
    p.click(app_select); p.wait_for_timeout(100)
    before = p.evaluate(top_note)
    second = p.evaluate(f"""(() => {{
        const top = {view}.getBoundingClientRect().top;
        return Number([...{view}.querySelectorAll('.note-block')].filter(b => b.getBoundingClientRect().bottom > top)[1].dataset.noteId);
    }})()""")
    typed_sel = f'[data-note-id="{second}"] .note-block-body'
    p.evaluate(f"""(() => {{ const body = document.querySelector('{typed_sel}'); body.textContent = 'unsaved typing'; body.dispatchEvent(new Event('input')); }})()""")
    p.click(f'[data-note-id="{second}"] .note-block-attach-btn')
    p.wait_for_timeout(150)
    after = p.evaluate(top_note)
    check(after['id'] == before['id'] and abs(after['offset'] - before['offset']) < 2, f"attach keeps the scroll position ({before} → {after})")
    check(p.evaluate(f"document.querySelector('{typed_sel}').textContent") == 'unsaved typing', 'attach keeps unsaved typing in that note')
    p.wait_for_timeout(1000)
    saved = p.evaluate(f"import('./js/db.js').then(db => db.getNotesForStudy({study_id}).find(n => n.id === {second}))")
    check(saved['body'] == 'unsaved typing' and any(a['verse_start'] == 1001005 for a in saved['anchors']), 'that note saves both the typing and the verse')

    # deleting keeps the scroll position
    before = p.evaluate(top_note)
    p.once('dialog', lambda dialog: dialog.accept())
    p.click(f'[data-note-id="{second}"] .note-block-delete')
    p.wait_for_timeout(150)
    after = p.evaluate(top_note)
    check(p.evaluate(f"!document.querySelector('[data-note-id=\"{second}\"]')"), 'deleted block is gone')
    check(after['id'] == before['id'] and abs(after['offset'] - before['offset']) < 2, f"delete keeps the scroll position ({before} → {after})")

    # adding at the end of a long list lands on the new, focused block
    p.click('.add-note-btn')
    p.wait_for_timeout(1200)
    added = p.evaluate(f"""(() => {{
        const view = {view};
        const block = document.activeElement.closest('.note-block');
        const rect = block?.getBoundingClientRect(), box = view.getBoundingClientRect();
        return {{ focused: !!block && block === [...view.querySelectorAll('.note-block')].at(-1), inView: !!rect && rect.top >= box.top && rect.top < box.bottom }};
    }})()""")
    check(added == {'focused': True, 'inView': True}, f"Add Note focuses a new last block, in view ({added})")

    # the empty state comes and goes without a full re-render being needed
    p.evaluate("""async () => {
        document.querySelector('#notes-tab-add').click();
        await new Promise(r => setTimeout(r, 50));
    }""")
    check(p.evaluate(f"!!{view}.querySelector('.notes-empty')"), 'new study shows the empty state')
    p.click('.add-note-btn'); p.wait_for_timeout(150)
    check(p.evaluate(f"!{view}.querySelector('.notes-empty') && {view}.querySelectorAll('.note-block').length === 1"), 'first note replaces the empty state')
    p.once('dialog', lambda dialog: dialog.accept())
    p.click('.note-block-delete'); p.wait_for_timeout(150)
    check(p.evaluate(f"!!{view}.querySelector('.notes-empty') && {view}.querySelectorAll('.note-block').length === 0"), 'deleting the last note brings the empty state back')
    check(p.evaluate(f"!!{view}.querySelector('.study-title') && !!{view}.querySelector('.add-note-btn')"), 'title and Add Note button remain after that')


def check_long_anchors(p):
    """anchorsOverlapping() searches short anchors in a window and long ones through
    their own index: both sides of that line must find every overlap, and no more."""
    res = p.evaluate("""async () => {
        const db = await import('./js/db.js');
        const finds = (noteId, verseId) => db.getNotesForVerse(verseId).some(n => n.id === noteId);
        const whole = db.saveNote('whole Bible', [{ verseStart: 1001001, verseEnd: 66022021 }], ['spanning'], null);
        const atLimit = db.saveNote('span exactly at the limit', [{ verseStart: 5001001, verseEnd: 5006001 }], [], null);
        const pastLimit = db.saveNote('span one past the limit', [{ verseStart: 6001001, verseEnd: 6006002 }], [], null);
        const crossBook = db.saveNote('across a book boundary', [{ verseStart: 1050026, verseEnd: 2001001 }], [], null);
        return {
            whole: [finds(whole, 1001001), finds(whole, 43003016), finds(whole, 66022021)],
            wholeTag: db.getUserTagsForVerse(43003016),
            wholeCount: db.getNoteCountsForChapter(43, 3).get(43003016),
            atLimit: [finds(atLimit, 5001001), finds(atLimit, 5003010), finds(atLimit, 5006001), finds(atLimit, 5006002), finds(atLimit, 5001000)],
            pastLimit: [finds(pastLimit, 6001001), finds(pastLimit, 6003010), finds(pastLimit, 6006002), finds(pastLimit, 6006003), finds(pastLimit, 6001000)],
            crossBook: [finds(crossBook, 1050026), finds(crossBook, 2001001), finds(crossBook, 1050025), finds(crossBook, 2001002)],
            atLimitChapter: db.getNoteCountsForChapter(5, 6).get(5006001),
        };
    }""")
    check(res['whole'] == [True, True, True], f"whole-Bible anchor found from first, middle and last verse ({res['whole']})")
    check('spanning' in res['wholeTag'], f"its tag shows on a verse it spans ({res['wholeTag']})")
    check(res['wholeCount'] == 1, f"its dot counts in a chapter it spans ({res['wholeCount']})")
    check(res['atLimit'] == [True, True, True, False, False], f"anchor exactly at the long-anchor limit ({res['atLimit']})")
    check(res['pastLimit'] == [True, True, True, False, False], f"anchor one past the long-anchor limit ({res['pastLimit']})")
    check(res['crossBook'] == [True, True, False, False], f"anchor across a book boundary ({res['crossBook']})")
    check(res['atLimitChapter'] == 2, f"chapter count reaches an anchor's last verse, plus the whole-Bible note ({res['atLimitChapter']})")


# ---------------------------------------------------------------- info tab

def info_state(p):
    """The Info tab as the user sees it: each section's header and whether it's open,
    the selection level, which title targets are outlined, and the other tabs' text."""
    return p.evaluate("""() => {
        const sections = {};
        for (const d of document.querySelectorAll('#info-tab details.info-section')) {
            sections[d.dataset.section] = {
                open: d.open,
                title: d.querySelector('.info-section-title')?.textContent,
                summary: d.querySelector('.info-section-summary')?.textContent ?? null,
                fields: [...d.querySelectorAll('.info-fields dt')].map(dt => [dt.textContent, dt.nextElementSibling.textContent]),
            };
        }
        return {
            order: [...document.querySelectorAll('#info-tab details.info-section')].map(d => d.dataset.section),
            sections,
            level: document.querySelector('#info-tab .info-accordion')?.dataset.level,
            outlined: [...document.querySelectorAll('.chapter-title-target.selected')]
                .map(el => el.closest('.reader-pane').id.slice(-1) + ':' + el.dataset.level),
            selected: document.querySelectorAll('.verse.selected').length,
            notes: document.querySelectorAll('#info-tab .ref-note-card').length,
            tags: document.getElementById('tags-tab').textContent,
            related: document.getElementById('related-tab').textContent,
            language: document.getElementById('language-tab').textContent,
            infoText: document.getElementById('info-tab').textContent,
        };
    }""")


def open_sections(st):
    return [name for name in st['order'] if st['sections'][name]['open']]


def scenario_info(app):
    """docs/Info_Tab_Spec.md step 1: selection levels, the chapter title, the active
    pane's outline, and the Translation / Book / Chapter accordions on today's data."""
    p = app.page
    p.click('#reference-tabs [data-tab="info"]')

    # First load: nothing selected is the chapter level.
    p.wait_for_selector('#info-tab .info-summary-text', timeout=30_000)
    p.wait_for_selector('#info-tab details[data-section="book"] .info-review-state', state='attached', timeout=30_000)
    st = info_state(p)
    check(st['order'] == ['translation', 'book', 'chapter'], f"three sections in order ({st['order']})")
    check(open_sections(st) == ['chapter'] and st['level'] == 'chapter', f"first load opens Chapter only ({open_sections(st)}, {st['level']})")
    t, b, c = (st['sections'][n] for n in ('translation', 'book', 'chapter'))
    check((t['title'], t['summary']) == ('KJV', 'King James Version · 1611 (text: 1769 Oxford edition) · Public domain'),
          f"Translation header: the copy's name, year and license ({t['title']!r}, {t['summary']!r})")
    check((b['title'], b['summary']) == ('Genesis', 'Law (Torah) · Traditionally 15th–13th century BC · Traditionally attributed to Moses'),
          f"Book header: the copy's genre, date and author ({b['title']!r}, {b['summary']!r})")
    check(c['title'] == 'Genesis 1' and c['summary'].startswith('The creation of Heaven and Earth, of the light,'),
          f"Chapter header: its 1611 summary's first line ({c['title']!r}, {c['summary'][:40]!r})")
    check(['Chapters', '50'] in b['fields'] and ['Testament', 'Old Testament'] in b['fields'], f"Book fields ({b['fields']})")
    check(all(value.strip() for sec in st['sections'].values() for _, value in sec['fields']) and '—' not in st['infoText'],
          'no empty field and no "—" placeholder')
    check('Select a verse' in st['tags'] and 'Select a verse' in st['related'], 'other tabs wait for a verse at the chapter level')

    # Empty fields are hidden: a translation row with no year or license shows neither.
    sparse = p.evaluate("""async () => {
        const reader = await import('./js/reader.js');
        const ref = await import('./js/reference.js');
        const row = reader.getActivePaneTranslation();
        // One with no copy in context.db, so its own fields are all there is.
        const saved = { year: row.year, license: row.license, abbreviation: row.abbreviation };
        row.year = null; row.license = '  '; row.abbreviation = 'NOCOPY';
        ref.refreshReference(1001001);
        const section = document.querySelector('#info-tab details[data-section="translation"]');
        const result = [section.querySelector('.info-section-summary')?.textContent,
                        [...section.querySelectorAll('.info-fields dt')].map(dt => dt.textContent)];
        Object.assign(row, saved);
        ref.refreshReference(1001001);
        return result;
    }""")
    check(sparse == ['King James Version', ['Name']], f'empty fields are left out of the header and the body ({sparse})')

    # The chapter title sits above the text, and above a Psalm's title.
    app.navigate(19, 3)
    order = p.evaluate("""[...document.querySelector('#reader-pane-a .scripture-text').children].slice(0, 2)
        .map(el => el.className)""")
    check(order[0] == 'chapter-title' and 'verse-title' in order[1], f'chapter title above the Psalm title ({order})')
    title = p.evaluate("[...document.querySelectorAll('#reader-pane-a .chapter-title-target')].map(el => [el.dataset.level, el.textContent])")
    check(title == [['book', 'Psalms'], ['chapter', '3']], f'book and chapter are separate targets ({title})')
    check(p.evaluate("document.querySelectorAll('[data-help-target=\"chapter-title\"]').length") >= 1
          and p.evaluate("!!document.querySelector('[data-help-target=\"info-sections\"]')"), 'help targets on the chapter title and the accordion')

    # A verse: Chapter, with the verse's notes; the other tabs show the verse.
    app.navigate(43, 3)
    app.select_verse(43003016)
    p.click('#notes-tab-add')
    p.click('.add-note-btn')
    p.wait_for_selector('.note-block-body')
    p.click('.note-block-body')
    p.keyboard.type('Info note')
    p.wait_for_timeout(1000)
    app.select_verse(43003016)
    st = info_state(p)
    check(st['level'] == 'verse' and open_sections(st) == ['chapter'], f"a verse opens Chapter ({st['level']}, {open_sections(st)})")
    check(st['notes'] == 1 and 'Notes on John 3:16' in st['infoText'], f"the verse's notes under Chapter ({st['notes']})")
    check('Select a verse' not in st['tags'] and 'John 3:16' in st['related'], 'Tags and Related show the verse')

    # The book name: Book, outlined; the verse selection goes, and the other tabs wait.
    p.click('#reader-pane-a .chapter-title-book')
    p.wait_for_timeout(100)
    st = info_state(p)
    check(st['level'] == 'book' and open_sections(st) == ['book'], f"the book name opens Book only ({st['level']}, {open_sections(st)})")
    check(st['outlined'] == ['a:book'] and st['selected'] == 0, f"the book name is outlined, no verse selected ({st['outlined']}, {st['selected']})")
    check('Select a verse' in st['tags'] and 'Select a verse' in st['related'] and 'Select a verse' in st['language'],
          'Tags, Related and Language show their placeholders at the book level')
    check(st['notes'] == 0, 'no verse notes above the verse level')
    check(st['sections']['book']['summary'] == 'Gospel · c. AD 85–95 · Traditionally attributed to John the apostle',
          f"John's header: genre, date, author ({st['sections']['book']['summary']})")

    # The chapter number: Chapter, outlined.
    p.click('#reader-pane-a .chapter-title-chapter')
    p.wait_for_timeout(100)
    st = info_state(p)
    check(st['level'] == 'chapter' and open_sections(st) == ['chapter'] and st['outlined'] == ['a:chapter'],
          f"the chapter number opens Chapter, outlined ({st['level']}, {open_sections(st)}, {st['outlined']})")

    # Opened by hand: more than one at once, kept through a re-render of the same place.
    p.click('#info-tab details[data-section="translation"] > summary')
    p.wait_for_timeout(100)
    check(open_sections(info_state(p)) == ['translation', 'chapter'], 'a section opens by hand beside the open one')
    p.evaluate("import('./js/reference.js').then(m => m.refreshReference(43003016))")
    check(open_sections(info_state(p)) == ['translation', 'chapter'], 'a re-render (a note written) keeps what was opened by hand')
    p.click('#info-tab details[data-section="chapter"] > summary')
    p.wait_for_timeout(100)
    check(open_sections(info_state(p)) == ['translation'], 'a section folds by hand')

    # A click in the margin: back to the chapter level.
    p.click('#reader-pane-a .chapter-title-book')
    p.mouse.click(*p.evaluate("""(() => { const r = document.querySelector('#reader-pane-a .pane-content').getBoundingClientRect();
        return [r.left + 6, r.bottom - 6]; })()"""))
    p.wait_for_timeout(100)
    st = info_state(p)
    check(st['level'] == 'chapter' and open_sections(st) == ['chapter'] and st['outlined'] == [],
          f"a click in the margin goes back to the chapter ({st['level']}, {open_sections(st)}, {st['outlined']})")

    # Switching the translation: Translation; a selected verse stays selected.
    app.select_verse(43003016)
    p.click('#reader-pane-a .pane-book-btn')
    p.click('.translation-btn:has-text("BSB")')
    p.keyboard.press('Escape')
    p.wait_for_timeout(300)
    st = info_state(p)
    check(st['level'] == 'translation' and open_sections(st) == ['translation'], f"switching translation opens Translation ({st['level']}, {open_sections(st)})")
    t = st['sections']['translation']
    check(t['title'] == 'BSB' and t['summary'].startswith('Berean Standard Bible'), f"Translation describes the new one ({t['title']}, {t['summary']})")
    check(st['selected'] == 1 and st['notes'] == 1, 'the verse stays selected, its notes still under Chapter')
    app.select_verse(43003017)
    check(info_state(p)['level'] == 'verse', 'selecting a verse after a switch is the verse level again')

    # Another chapter: Chapter, describing it; a chosen book goes.
    p.click('#reader-pane-a .chapter-title-book')
    p.click('#reader-pane-a .pane-next')
    p.wait_for_timeout(300)
    st = info_state(p)
    check(st['level'] == 'chapter' and open_sections(st) == ['chapter'] and st['outlined'] == [],
          f"another chapter opens Chapter ({st['level']}, {open_sections(st)}, {st['outlined']})")
    check(st['sections']['chapter']['title'] == 'John 4', f"Chapter follows the pane ({st['sections']['chapter']['title']})")

    # People and places (context.db, from TIPNR): the form used in the chapter, in
    # order of first appearance, each a link to its first verse there.
    names = lambda kind: p.evaluate(f"""[...document.querySelectorAll('#info-tab .info-name-list[data-kind="{kind}"] .info-name')]
        .map(el => el.textContent)""")
    wait_names = lambda: p.wait_for_selector('#info-tab .info-name', timeout=30_000)
    app.navigate(1, 12)
    wait_names()
    people, places = names('person'), names('place')
    check(people == ['Abram', 'Lot', 'Sarai', 'Pharaoh'], f'Genesis 12: people as named there, in order ({people})')
    check(places[:3] == ['Haran', 'Canaan', 'Moreh'] and 'Bethel' in places and 'Egypt' in places,
          f'Genesis 12: places ({places})')
    peoples = names('group')
    check(peoples == ['Canaanite', 'Egyptian'], f'Genesis 12: peoples, the gentilics TIPNR gives ({peoples})')
    fields = info_state(p)['sections']['chapter']['fields']
    check([label for label, _ in fields][:4] == ['People', 'Peoples', 'Places', 'Verses'],
          f'people, peoples and places come before the verse count ({fields})')
    title = p.evaluate("document.querySelector('#info-tab .info-name').title")
    check(title.startswith('Also called Abraham · Abraham') and title.endswith('. · first at Genesis 12:1, in 11 verses'),
          f"a name's tooltip: its other name, TIPNR's one-line summary, where ({title!r})")
    summary = p.evaluate("""import('./js/db.js').then(db => db.getChapterNames(1, 6))
        .then(rows => rows.find(row => row.shown_as === 'Noah'))""")
    check(summary['brief'] and summary['summary'].startswith('Noah') and '<' not in summary['summary'],
          f"@Brief and @Short come through, as plain text ({summary['brief']!r})")
    check('STEPBible TIPNR' in info_state(p)['infoText'], 'the source is named')
    p.evaluate("document.querySelector('#reader-pane-a .pane-content').scrollTop = 0")
    p.click('#info-tab .info-name-list[data-kind="person"] .info-name:has-text("Pharaoh")')
    p.wait_for_timeout(200)
    shown = p.evaluate("""(() => { const v = document.querySelector('#reader-pane-a .verse.shown');
        const pane = document.querySelector('#reader-pane-a .pane-content').getBoundingClientRect();
        const r = v?.getBoundingClientRect();
        return v ? [v.dataset.verseId, r.top >= pane.top && r.bottom <= pane.bottom] : null; })()""")
    st = info_state(p)
    check(shown == ['1012015', True], f'a name shows its first verse in the chapter ({shown})')
    check(st['selected'] == 0 and st['level'] == 'chapter', 'without selecting it, so Info stays where it was')
    # The 1611 chapter summary: spelling modernized, verse numbers as links, the
    # header's one line, the label switching to the 1611 spelling and back.
    summary = lambda: p.evaluate("""(() => {
        const slot = document.querySelector('#info-tab .info-summary');
        return slot && {
            text: slot.querySelector('.info-summary-text')?.textContent,
            verses: [...slot.querySelectorAll('.info-summary-verse')].map(el => el.textContent),
            glosses: [...slot.querySelectorAll('.info-gloss')].map(el => [el.textContent, el.title]),
            label: slot.querySelector('.info-summary-label')?.textContent,
            header: document.querySelector('#info-tab details[data-section="chapter"] .info-section-summary').textContent,
        };
    })()""")
    wait_summary = lambda: p.wait_for_selector('#info-tab .info-summary-text', timeout=30_000)
    app.navigate(43, 3)
    wait_summary()
    st = summary()
    check(st['text'] == '1 Christ teacheth Nicodemus the necessity of regeneration. 14 Of faith in his death. 16 The great love '
                        'of God towards the world. 18 Condemnation for unbelief. 23 The baptism, witness & doctrine of John concerning Christ.',
          f"John 3's 1611 summary, spelling modernized ({st['text']!r})")
    check(st['verses'] == ['1', '14', '16', '18', '23'], f"its verse numbers are links ({st['verses']})")
    lines = lambda: p.evaluate("[...document.querySelectorAll('#info-tab .info-summary-part')].map(el => el.textContent.trim())")
    check(lines() == ['1 Christ teacheth Nicodemus the necessity of regeneration.', '14 Of faith in his death.',
                      '16 The great love of God towards the world.', '18 Condemnation for unbelief.',
                      '23 The baptism, witness & doctrine of John concerning Christ.'], f'one line per verse reference ({lines()})')
    check(st['header'].startswith('Christ teacheth Nicodemus the necessity of regeneration. Of faith in his death.'),
          f"the header's one line is the summary without verse numbers ({st['header'][:60]!r})")
    check(st['label'] == '1611 King James Bible · spelling modernized', f"the label names the source and the spelling ({st['label']!r})")
    p.evaluate("document.querySelector('#reader-pane-a .pane-content').scrollTop = 0")
    p.click('#info-tab .info-summary-verse:text-is("16")')
    p.wait_for_timeout(200)
    check(p.evaluate("document.querySelector('#reader-pane-a .verse.shown')?.dataset.verseId") == '43003016'
          and info_state(p)['selected'] == 0, 'a verse number shows that verse, without selecting it')
    p.click('#info-tab .info-summary-spelling')
    st = summary()
    check('The great loue of God' in st['text'] and 'doctrine of Iohn' in st['text'] and st['label'].endswith('1611 spelling'),
          f"the label switches to the 1611 spelling ({st['text'][:80]!r})")
    app.navigate(43, 4)
    wait_summary()
    check('1611 spelling' in summary()['label'], 'the 1611 spelling is remembered from chapter to chapter')
    p.click('#info-tab .info-summary-spelling')
    check(summary()['label'].endswith('spelling modernized'), 'and switches back')
    app.navigate(11, 8)
    wait_summary()
    check(lines()[1] == '12. and 54. Solomon’s blessing.', f'verses that share a heading share a line ({lines()})')
    # Possessives get the apostrophe the 1611 didn't print; plurals don't.
    app.navigate(19, 23)
    wait_summary()
    check(summary()['text'] == 'David’s confidence in God’s grace.', f"Psalm 23: possessives' apostrophes ({summary()['text']!r})")
    p.click('#info-tab .info-summary-spelling')
    check(summary()['text'] == 'Dauids confidence in Gods grace.', 'the 1611 spelling keeps them as printed')
    p.click('#info-tab .info-summary-spelling')
    app.navigate(17, 3)
    wait_summary()
    check('He casteth Lots.' in summary()['text'], f"Esther 3: the plural 'Lots' has none ({summary()['text'][:120]!r})")
    # Hard words glossed in the modern spelling; not in the 1611 one.
    app.navigate(46, 13)
    wait_summary()
    check(summary()['glosses'] == [['charity', 'love'], ['prelation', 'preference: being ranked above']],
          f"1 Corinthians 13: charity and prelation glossed ({summary()['glosses']})")
    p.click('#info-tab .info-summary-spelling')
    check(summary()['glosses'] == [] and 'charitie' in summary()['text'], 'no glosses on the 1611 spelling')
    p.click('#info-tab .info-summary-spelling')
    # Proverbs 11-24 have none in the 1611: Proverbs 10's note, in Ember's brackets.
    app.navigate(20, 15)
    wait_summary()
    st = summary()
    check(st['text'].startswith('[From Proverbs 10:] From this Chapter to the five and twentieth, are sundry observations of moral virtues')
          and st['verses'] == [], f"Proverbs 15: Proverbs 10's note, marked as Ember's addition ({st['text'][:70]!r})")
    # A number that's no verse of the chapter (a count, or a slip) stays text.
    app.navigate(2, 24)
    wait_summary()
    check('40' not in summary()['verses'] and '40. days' in summary()['text'], f"Exodus 24: '40. days' isn't a verse link ({summary()['verses']})")
    app.navigate(12, 7)
    wait_summary()
    check(summary()['verses'] == ['1', '3', '17'], f"2 Kings 7: the slip '22' (20 verses) isn't a link ({summary()['verses']})")
    # The label opens the manual's note on what was changed.
    p.click('#info-tab .info-summary-source')
    wait_guide_rendered(p)
    heading = p.evaluate("""(() => { const el = document.getElementById('help-the-1611-chapter-summaries');
        const body = el?.closest('.help-guide-body') || el?.parentElement;
        return el && [el.textContent, Math.abs(el.getBoundingClientRect().top - body.getBoundingClientRect().top) < 80]; })()""")
    check(heading == ['The 1611 chapter summaries', True], f"the label opens the guide at the note ({heading})")
    # The manual's map links: Show me outlines each control, not its neighbour.
    for name, outlined, other in (('summary-spelling', 'info-summary-spelling', 'info-summary-source'),
                                  ('summary-label', 'info-summary-source', 'info-summary-spelling')):
        if not p.evaluate("!document.getElementById('help-guide')?.classList.contains('hidden')"):
            p.click('#info-tab .info-summary-source')
            wait_guide_rendered(p)
        click_map_link(p, name)
        p.click('#help-guide .help-map-show-me')
        p.wait_for_timeout(150)
        shown = p.evaluate(f"""[document.querySelector('#info-tab .{outlined}').classList.contains('help-show-me'),
                                document.querySelector('#info-tab .{other}').classList.contains('help-show-me')]""")
        check(shown == [True, False], f'Show me for map:{name} outlines .{outlined} only ({shown})')
        p.wait_for_function("!document.querySelector('#info-tab .help-show-me')", timeout=5_000)   # gone after 1.5 s
    p.keyboard.press('Escape')
    p.wait_for_timeout(200)
    p.click('#global-settings-btn')
    credits = p.evaluate("document.querySelector('#global-settings-popover .settings-credits-list')?.textContent || ''")
    check('Lou Burnard, KJV_1611' in credits and 'Public domain text; no licence stated.' in credits
          and credits.count('CC BY 4.0.') == 3, 'Data & Attribution credits the 1611 transcription, without a CC licence')
    p.keyboard.press('Escape')

    # A people named after its ancestor: under Peoples, saying the data can't tell which.
    app.navigate(43, 3)
    wait_names()
    check('Israel' not in names('person') and names('group') == ['Jew', 'Israel'],
          f"John 3: Israel (3:10) and the Jews (3:1) are peoples, not people ({names('person')}, {names('group')})")
    tips = p.evaluate("""Object.fromEntries([...document.querySelectorAll('#info-tab .info-name-list[data-kind="group"] .info-name')]
        .map(el => [el.textContent, el.title]))""")
    check(tips['Israel'].startswith("The people named after Israel, or Israel himself: STEPBible's data doesn't say which · Israel, also named Jacob"),
          f"an ancestor's name says it may mean either ({tips['Israel'][:90]!r})")
    check(tips['Jew'].startswith('Descendants of Judah'), f"a gentilic says who it's named after ({tips['Jew']!r})")
    app.navigate(19, 3)
    wait_names()
    check(names('person') == ['Absalom', 'David'], f"Psalm 3: the title's people ({names('person')})")
    check('Psalms 3, title' in p.evaluate("document.querySelector('#info-tab .info-name').title"), 'a name in a Psalm title says so')
    app.navigate(13, 1)
    wait_names()
    count = len(names('person'))
    more = p.evaluate("document.querySelector('#info-tab .info-name-list[data-kind=\"person\"] .info-name-more')?.textContent")
    p.click('#info-tab .info-name-list[data-kind="person"] .info-name-more')
    check(count == 24 and more and len(names('person')) == 24 + int(more.split()[0]),
          f'a long list shows 24 and the rest on request ({count}, {more}, {len(names("person"))})')
    app.navigate(43, 4)

    info_copy(app)

    # Split view: the active pane is outlined, and Info describes it.
    p.click('#split-toggle-btn')
    p.wait_for_timeout(300)
    outline = lambda pane: p.evaluate(f"getComputedStyle(document.getElementById('reader-pane-{pane}')).outlineStyle")
    check(outline('a') == 'solid' and outline('b') == 'none', f"the active pane is outlined ({outline('a')}, {outline('b')})")
    p.click('#reader-pane-b .chapter-title-book')
    p.wait_for_timeout(100)
    st = info_state(p)
    check(outline('b') == 'solid' and outline('a') == 'none', 'clicking the other pane moves the outline')
    check(st['level'] == 'book' and st['sections']['book']['title'] == 'Genesis' and st['outlined'] == ['b:book'],
          f"Info follows the active pane ({st['level']}, {st['sections']['book']['title']}, {st['outlined']})")
    check(st['sections']['translation']['title'] == 'KJV', 'and its translation')
    p.click('#reader-pane-a .verse[data-verse-id="43004001"]')
    p.wait_for_timeout(100)
    st = info_state(p)
    check(st['level'] == 'verse' and st['sections']['chapter']['title'] == 'John 4' and st['outlined'] == [],
          f"back in the first pane, Info describes it ({st['level']}, {st['sections']['chapter']['title']}, {st['outlined']})")
    p.click('#split-toggle-btn')
    p.wait_for_timeout(200)
    check(outline('a') == 'none', 'no outline without split view')

    info_without_context_db(p.context.browser)
    return FAILURES


def copy_state(p, section):
    """A section's copy from build/context/ (docs/Info_Tab_Spec.md step 4)."""
    return p.evaluate(f"""(() => {{
        const slot = document.querySelector('#info-tab details[data-section="{section}"] .info-copy');
        return slot && {{
            state: slot.querySelector('.info-review-state')?.textContent ?? null,
            headings: [...slot.querySelectorAll('.ref-section-heading')].map(el => el.textContent),
            fields: [...slot.querySelectorAll('.info-fields dt')].map(dt => dt.textContent),
            lists: Object.fromEntries([...slot.querySelectorAll('.info-prose')].map(block =>
                [block.querySelector('.ref-section-heading').textContent,
                 [...block.querySelectorAll('li')].map(li => li.textContent)])),
        }};
    }})()""")


def info_copy(app):
    """Step 4: Ember's own translation and book copy (build/context/*.md), "Not yet reviewed" until checked."""
    p = app.page
    wait_copy = lambda section: p.wait_for_selector(
        f'#info-tab details[data-section="{section}"] .info-review-state', state='attached', timeout=30_000)
    ranges = lambda kind: p.evaluate(f"""[...document.querySelectorAll('#info-tab .{kind} li')]
        .map(li => [li.querySelector('.info-range').textContent, li.querySelector('span').textContent])""")

    # John: prose fields in the spec's order, then outline, themes, key passages.
    p.click('#reader-pane-a .chapter-title-book')
    wait_copy('book')
    st = copy_state(p, 'book')
    check(st['state'] == 'Not yet reviewed', f"unreviewed copy says so ({st['state']!r})")
    check(st['headings'] == ['Author', 'Date', 'Written to', 'Setting', 'Purpose', 'Summary', 'Outline', 'Key themes', 'Key passages'],
          f"John: the sections, in the spec's order ({st['headings']})")
    check(st['fields'] == [], f"the copy's fields are paragraphs, not a label list ({st['fields']})")
    author = p.evaluate("""[...document.querySelectorAll('#info-tab details[data-section="book"] .info-prose')]
        .find(b => b.firstChild.textContent === 'Author').querySelector('p').textContent""")
    check('remains disputed' in author, f"Author's paragraph carries what is disputed ({author[:60]!r})")
    outline = ranges('info-outline')
    check(outline[:2] == [['1:1–18', 'The Word made flesh'], ['1:19–12:50', 'Signs and public ministry']] and outline[-1][0] == '21:1–25',
          f"John: the outline in verse ranges, as written ({outline})")
    check(len(st['lists']['Key themes']) == 8 and st['lists']['Key themes'][0] == 'Signs and belief', f"key themes as a list ({st['lists']['Key themes']})")
    passages = ranges('info-passages')
    check(passages[1] == ['3:1–21', 'Jesus and Nicodemus'] and len(passages) == 8, f"John: key passages ({passages})")
    fields = info_state(p)['sections']['book']['fields']
    check(fields[-3:] == [['Testament', 'New Testament'], ['Genre', 'Gospel'], ['Chapters', '21']], f'core.db fields after the copy ({fields[-3:]})')
    # A key passage in the same chapter shows its first verse without selecting it.
    p.evaluate("document.querySelector('#reader-pane-a .pane-content').scrollTop = 0")
    app.navigate(43, 11)
    p.click('#reader-pane-a .chapter-title-book')
    wait_copy('book')
    p.click('#info-tab .info-passages .info-range:text-is("11:1–44")')
    p.wait_for_timeout(300)
    st = info_state(p)
    check(p.evaluate("document.querySelector('#reader-pane-a .verse.shown')?.dataset.verseId") == '43011001'
          and st['selected'] == 0 and st['level'] == 'book',
          f"a key passage in the chapter on screen shows its first verse, unselected, Info staying on Book ({st['level']})")
    # An outline part elsewhere goes there: a new chapter on screen, so Chapter opens.
    p.click('#info-tab .info-outline .info-range:text-is("13:1–17:26")')
    p.wait_for_timeout(300)
    st = info_state(p)
    check(st['sections']['chapter']['title'] == 'John 13' and open_sections(st) == ['chapter'],
          f"an outline part shows its first verse ({st['sections']['chapter']['title']}, {open_sections(st)})")

    # Judges: a single-verse key passage; the copy's genre in the body too.
    app.navigate(7, 21)
    p.click('#reader-pane-a .chapter-title-book')
    wait_copy('book')
    check(ranges('info-passages')[-1] == ['21:25', '“Every man did that which was right in his own eyes”'],
          f"a key passage can be one verse ({ranges('info-passages')[-1]})")
    check(['Genre', 'History'] in info_state(p)['sections']['book']['fields'], 'the copy\'s genre replaces core.db\'s')
    # Song of Solomon: the line of prose after its outline.
    app.navigate(22, 1)
    p.click('#reader-pane-a .chapter-title-book')
    wait_copy('book')
    note = p.evaluate("document.querySelector('#info-tab .info-ranges-note')?.textContent")
    check(note == 'The structure of the Song is debated; this outline is one common reading.', f"Song of Solomon: the note after its outline ({note!r})")

    # The translation (the pane was switched to BSB above): About, Style, Notes for this version.
    p.click('#info-tab details[data-section="translation"] > summary')
    wait_copy('translation')
    st = copy_state(p, 'translation')
    check(info_state(p)['sections']['translation']['title'] == 'BSB'
          and st['headings'] == ['About', 'Style', 'Notes for this version'] and st['state'] == 'Not yet reviewed',
          f"BSB: the translation's copy ({st['headings']}, {st['state']!r})")
    check(len(st['lists']['Notes for this version']) == 4 and 'Sixteen New Testament verses' in st['lists']['Notes for this version'][1],
          f"BSB: its notes for this version ({st['lists']['Notes for this version']})")
    check(info_state(p)['sections']['translation']['summary'] == 'Berean Standard Bible · 2016 (public domain 2023) · Public domain',
          f"BSB: the copy's year in the header ({info_state(p)['sections']['translation']['summary']})")
    # Each translation has its own: switching to the KJV shows the KJV's.
    p.click('#reader-pane-a .pane-book-btn')
    p.click('.translation-btn:has-text("KJV")')
    p.keyboard.press('Escape')
    wait_copy('translation')
    p.wait_for_function("""[...document.querySelectorAll('#info-tab details[data-section="translation"] .info-copy li')]
        .some(li => li.textContent.includes('Thee'))""", timeout=10_000)
    st = copy_state(p, 'translation')
    check(len(st['lists']['Notes for this version']) == 5, f"KJV: its own notes ({len(st['lists']['Notes for this version'])})")

    # "Not yet reviewed" opens the manual's note; Show me finds it.
    p.click('#info-tab details[data-section="translation"] .info-review-state')
    wait_guide_rendered(p)
    heading = p.evaluate("document.getElementById('help-book-and-translation-notes')?.textContent")
    check(heading == 'Book and translation notes', f"Not yet reviewed opens the guide at its note ({heading!r})")
    click_map_link(p, 'info-draft')
    p.click('#help-guide .help-map-show-me')
    p.wait_for_timeout(150)
    check(p.evaluate("!!document.querySelector('#info-tab .info-review-state.help-show-me')"), 'Show me for map:info-draft outlines the label')
    p.wait_for_function("!document.querySelector('#info-tab .help-show-me')", timeout=5_000)
    p.keyboard.press('Escape')
    p.wait_for_timeout(200)
    app.navigate(43, 4)


def info_without_context_db(browser):
    """context.db not to be had (offline before its first download): the Chapter
    section leaves people and places out, with no error, and the rest is as usual."""
    ctx = browser.new_context(viewport={'width': 1600, 'height': 1000})
    page = ctx.new_page()
    page.route('**/data/context.db', lambda route: route.abort())
    app = App(page, ignore=is_expected_network_line)
    app.boot()
    app.navigate(1, 12)
    page.wait_for_timeout(1500)
    st = info_state(page)
    check(page.evaluate("document.querySelectorAll('#info-tab .info-name, #info-tab .info-summary-text, #info-tab .info-review-state').length") == 0
          and st['sections']['book']['summary'] == 'Law'
          and [label for label, _ in st['sections']['chapter']['fields']] == ['Verses']
          and st['sections']['chapter']['summary'] == '20 verses',
          f"without context.db: no people or places, the rest as usual ({st['sections']['chapter']['fields']})")
    check(app.errors == [], f"without context.db: no console errors but the browser's own failed-request lines ({app.errors})")
    ctx.close()


# ---------------------------------------------------------------- service worker
def scenario_sw(app):
    """app.js skips service-worker registration only for hostname 'localhost',
    so booting via 127.0.0.1 registers it for real. Precache install is
    all-or-nothing, so a wrong path would leave the cache empty."""
    p = app.page
    p.evaluate("navigator.serviceWorker.ready")
    p.wait_for_timeout(1500)
    info = p.evaluate("""async () => {
        const names = await caches.keys();
        const out = {};
        for (const n of names) out[n] = (await (await caches.open(n)).keys()).map(r => new URL(r.url).pathname);
        return out;
    }""")
    names = list(info)
    check(len(names) == 1, f'exactly one cache after install ({names})')
    cached = set(info[names[0]]) if names else set()
    js_on_disk = sorted('/' + os.path.relpath(os.path.join(d, f), ROOT)
                        for d, _, fs in os.walk(os.path.join(ROOT, 'js')) for f in fs if f.endswith(('.js', '.wasm')))
    missing = [f for f in js_on_disk if f not in cached]
    check(missing == [], f'every file under js/ is precached (missing: {missing})')
    for must in ('/', '/index.html', '/css/style.css', '/fonts/SILEOT.woff', '/manifest.json'):
        check(must in cached, f'{must} precached')
    # PRECACHE list in sw.js vs js/ on disk — catches a stale list even if the
    # cache happened to be populated by earlier fetches
    sw_src = open(os.path.join(ROOT, 'sw.js')).read()
    listed = set('/' + m for m in __import__('re').findall(r"'\./(js/[^']+)'", sw_src))
    unlisted = [f for f in js_on_disk if f not in listed]
    check(unlisted == [], f'sw.js PRECACHE lists every js/ file (unlisted: {unlisted})')
    stale = [f for f in listed if not os.path.exists(os.path.join(ROOT, f.lstrip('/')))]
    check(stale == [], f'sw.js PRECACHE has no entries for deleted files (stale: {stale})')
    # data/ must never be copied into Cache Storage: db.js keeps those files in
    # OPFS. The background download may already have finished before the worker
    # took control, so fetch from data/ directly with the worker in control, then
    # check nothing under /data/ is in any cache.
    check(p.evaluate("!!navigator.serviceWorker.controller"), 'worker controls the page')
    p.evaluate("Promise.all(['language.db', 'plans/mcheyne-1year.json'].map(f => fetch(`./data/${f}`).then(r => r.arrayBuffer())))")
    app.select_verse(1001001)
    p.click('#reference-tabs [data-tab="language"]')
    p.wait_for_selector('.language-word-row', timeout=120_000)
    p.wait_for_timeout(1000)
    data_cached = p.evaluate("""async () => {
        const out = [];
        for (const n of await caches.keys())
            for (const r of await (await caches.open(n)).keys())
                if (new URL(r.url).pathname.includes('/data/')) out.push(new URL(r.url).pathname);
        return out;
    }""")
    check(data_cached == [], f'no data/ files duplicated into Cache Storage ({data_cached})')
    return FAILURES


# ---------------------------------------------------------------- indicators
def scenario_indicators(app):
    p = app.page
    app.navigate(19, 3)
    p.wait_for_timeout(1500)  # language.db lazy load for the title gloss
    check(p.evaluate("!!document.querySelector('.verse.verse-title')"), 'Psalm 3 title row present')
    app.select_verse(19003001)
    p.click('#bookmark-btn')
    p.fill('#bookmark-comment', 'psalm')
    p.click('#bookmark-save')
    p.wait_for_timeout(300)
    check(p.evaluate("!!document.querySelector('.verse[data-verse-id=\"19003001\"] .bookmark-indicator')"), 'bookmark indicator after save on titled psalm')
    # note on the title row itself
    app.select_verse(19003000)
    p.click('#notes-tab-add')
    p.click('.add-note-btn')
    p.wait_for_timeout(300)
    check(p.evaluate("!!document.querySelector('.verse-title .note-indicator')"), 'note indicator on title row')
    p.click('.note-block-body'); p.keyboard.type('title note'); p.wait_for_timeout(1200)
    check(p.evaluate("!!document.querySelector('.verse-title .note-indicator')"), 'title-row indicator survives autosave refresh')
    check(p.evaluate("document.querySelectorAll('#info-tab .ref-note-card').length") == 1, 'info tab refreshed after write')
    # remove bookmark → indicator gone
    app.select_verse(19003001)
    p.click('#bookmark-btn'); p.wait_for_timeout(200)
    check(not p.evaluate("!!document.querySelector('.verse[data-verse-id=\"19003001\"] .bookmark-indicator')"), 'bookmark indicator removed')
    # range anchor: a note on verses 2-4 must dot all three
    app.select_verse(19003002)
    p.click('.verse[data-verse-id="19003004"]', modifiers=['Shift'])
    p.click('.add-note-btn')
    p.wait_for_timeout(300)
    dotted = p.evaluate("[...document.querySelectorAll('#reader-pane-a .verse .note-indicator')].map(d => d.closest('.verse').dataset.verseId)")
    check(all(str(v) in dotted for v in (19003002, 19003003, 19003004)), f'range note dots verses 2-4 (dotted: {dotted})')
    # second note on verse 3 alone → its dot reads "2 notes", neighbours still "1 note"
    app.select_verse(19003003)
    p.click('.add-note-btn')
    p.wait_for_timeout(300)
    titles = p.evaluate("[2,3,4].map(v => document.querySelector(`.verse[data-verse-id=\"1900300${v}\"] .note-indicator`)?.title)")
    check(titles == ['1 note', '2 notes', '1 note'], f'note counts per verse ({titles})')
    # batched chapter counts must equal the per-verse query for every rendered verse
    mismatches = p.evaluate("""async () => {
        const db = await import('./js/db.js');
        const counts = db.getNoteCountsForChapter(19, 3);
        const out = [];
        for (const el of document.querySelectorAll('#reader-pane-a .verse')) {
            const id = parseInt(el.dataset.verseId);
            const perVerse = db.getNotesForVerse(id).length;
            const batched  = counts.get(id) ?? 0;
            if (perVerse !== batched) out.push([id, perVerse, batched]);
        }
        return out;
    }""")
    check(mismatches == [], f'batched counts equal per-verse counts (mismatches: {mismatches})')
    return FAILURES


# ---------------------------------------------------------------- hebrew
def hebrew_word_id(db, verse_id, word_position):
    return db.execute("SELECT id FROM original_words WHERE language = 'hebrew' AND verse_id = ? AND word_position = ?",
                      (verse_id, word_position)).fetchone()[0]


def hebrew_surface_pieces(db, verse_id, word_position):
    """A word's pieces as stored — expected Hebrew comes from the data, not
    typed literals, whose combining marks may be ordered differently (the data
    has shin dot before hiriq in רֵאשִׁית)."""
    surface = db.execute("SELECT surface_text FROM original_words WHERE language = 'hebrew' AND verse_id = ? "
                         "AND word_position = ?", (verse_id, word_position)).fetchone()[0]
    return surface.split('\\')[0].split('/')


# Reads one word card member's tier 1 + tier 2 into plain data (Hebrew word
# anatomy): pieces with Hebrew/role/gloss/general/lines, subword headings,
# Ketiv, the Aramaic label, and the plain decode lines of a one-piece word.
READ_MEMBER_JS = """(member) => {
    const text = (el) => el ? el.textContent.trim() : null;
    const t2 = member.querySelector('.language-card-tier2');
    const pieces = [...member.querySelectorAll('.language-piece')].map(p => ({
        hebrew: text(p.querySelector('.language-piece-hebrew')),
        role: text(p.querySelector('.language-piece-role')),
        gloss: text(p.querySelector('.language-piece-gloss')),
        general: text(p.querySelector('.language-piece-general')),
        lines: [...p.querySelectorAll('.language-morph-decode-line')].map(text),
    }));
    const field = (label) => {
        const f = [...member.querySelectorAll('.language-detail-field')]
            .find(f => text(f.querySelector('.language-detail-label')) === label);
        return f ? text(f.querySelector('.language-detail-value')) : null;
    };
    return {
        aramaic: !!member.querySelector('.language-card-language'),
        pieces,
        subwords: [...member.querySelectorAll('.language-anatomy-subword-heading')].map(text),
        plainLines: t2 ? [...t2.querySelectorAll('.language-morph-decode-body .language-morph-decode-line')].map(text) : [],
        ketiv: field('Written (Ketiv)'),
        readings: [...member.querySelectorAll('.language-manuscripts .language-detail-field')]
            .map(f => [text(f.querySelector('.language-detail-label')), text(f.querySelector('.language-detail-value')),
                       text(f.querySelector('.language-manuscript-gloss'))]),
        added: text(member.querySelector('.language-manuscript-added')),
        ketivNote: text(member.querySelector('.language-ketiv-note')),
        general: field('General usage'),
        lexiconButton: !!member.querySelector('.language-card-lexicon-btn'),
    };
}"""


ROW_MARKS_JS = """(verseId) => [...document.querySelectorAll('.language-verse-block')]
    .find(b => Number(b.querySelector('.language-verse-heading').dataset.verseId) === verseId)
    .querySelectorAll('.language-word-row').values().map(row => ({
        mark: !!row.querySelector('.language-word-mark'),
        added: !!row.querySelector('.language-word-added') })).toArray()"""


def manuscript_variants(app, db):
    """Other sources' readings, words not in the Hebrew manuscripts, and the row mark."""
    p = app.page
    reading = lambda verse, position: db.execute(
        'SELECT v.meaning_variants FROM original_word_variants v JOIN original_words w ON w.id = v.word_id '
        'WHERE w.verse_id = ? AND w.word_position = ?', (verse, position)).fetchone()[0]

    card = read_word_card(app, db, 19022016, 6)  # Psa 22:16 #07 כָּאֲרִי, Dead Sea Scrolls כָּאֲרוּ
    hebrew = re.search(r'\(([^)]*)\)', reading(19022016, 6))[1]
    check(card['readings'] == [['Dead Sea Scrolls', hebrew, '“they dug”']],
          f"Psa 22:16 #07: the Dead Sea Scrolls reading, its Hebrew and gloss ({card['readings']})")
    marks = p.evaluate(ROW_MARKS_JS, 19022016)
    check(marks[6]['mark'] and not marks[6]['added'] and sum(m['mark'] for m in marks) == 1,
          f"Psa 22:16: only that word's row is marked ({[i for i, m in enumerate(marks) if m['mark']]})")

    card = read_word_card(app, db, 1018022, 5)  # Gen 18:22 #06, the scribes' "Yahweh"
    check(len(card['readings']) == 1 and card['readings'][0][0] == 'Scribal tradition' and card['readings'][0][2] == '“and Yahweh”',
          f"Gen 18:22 #06: the scribal tradition's reading ({card['readings']})")

    card = read_word_card(app, db, 4007059, 16)  # Num 7:59 #17 Pedahzur: two readings
    check([r[0] for r in card['readings']] == ['Aleppo Codex, Ben Chaim edition', 'BHS'], f"Num 7:59 #17: one line per source ({card['readings']})")

    card = read_word_card(app, db, 16002013, 16)  # Neh 2:13 #17: a Ketiv and BHS's reading
    check(card['ketiv'] and [r[0] for r in card['readings']] == ['Written (Ketiv)', 'BHS'],
          f"Neh 2:13 #17: the Ketiv line and BHS's reading together ({card['readings']})")

    card = read_word_card(app, db, 1004008, 5)  # Gen 4:8 #06 נֵלְכָה, from the Septuagint
    check((card['added'] or '').startswith('Not in the Hebrew manuscripts: supplied from the Greek Septuagint') and not card['readings'],
          f"Gen 4:8 #06: supplied from the Septuagint ({card['added']})")
    marks = p.evaluate(ROW_MARKS_JS, 1004008)
    lxx = [i for i, m in enumerate(marks) if m['added']]
    check(lxx == [5, 6] and all(marks[i]['mark'] for i in lxx), f"Gen 4:8: the two supplied words are marked and in italics ({lxx})")

    card = read_word_card(app, db, 6021036, 0)  # Josh 21:36 #01, restored
    check('1 Chronicles 6:63–64' in (card['added'] or ''), f"Josh 21:36: restored from 1 Chronicles ({card['added']})")

    card = read_word_card(app, db, 1002008, 4)  # Gen 2:8 #05: spelling variants only (Aleppo, BHS, Ben Chaim)
    check(not card['readings'] and not card['added'] and not p.evaluate(ROW_MARKS_JS, 1002008)[4]['mark'],
          'Gen 2:8 #05: a spelling-only difference has no note and no mark')

    card = read_word_card(app, db, 27004032, 21)  # Dan 4:32 #22: its Ketiv repeats the printed word
    check(not card['ketiv'] and not p.evaluate(ROW_MARKS_JS, 27004032)[21]['mark'], 'Dan 4:32 #22: no Ketiv line, no mark')

    card = read_word_card(app, db, 1008017, 13)  # Gen 8:17 #14: a Ketiv is marked too
    check(p.evaluate(ROW_MARKS_JS, 1008017)[13]['mark'], 'Gen 8:17 #14: a Ketiv word is marked')


def word_surface(db, verse_id, word_position):
    return db.execute("SELECT surface_text FROM original_words WHERE verse_id = ? AND word_position = ?",
                      (verse_id, word_position)).fetchone()[0]


def read_word_card(app, db, verse_id, word_position, tier2=True):
    """Open the card for one word (its row may be a group) and read that member."""
    p = app.page
    book, chapter = verse_id // 1_000_000, verse_id // 1000 % 1000
    app.navigate(book, chapter)
    app.select_verse(verse_id)
    p.click('#reference-tabs [data-tab="language"]')
    p.wait_for_selector('.language-word-row', timeout=60_000)
    surface = word_surface(db, verse_id, word_position)
    p.locator('.language-word-row', has_text=surface).first.click()
    p.wait_for_selector('.language-word-card')
    member = p.locator('.language-card-member').filter(
        has=p.locator('.language-card-original', has_text=surface)).first
    if tier2:
        member.locator('.language-card-more-btn').click()
        p.wait_for_timeout(200)
        member = p.locator('.language-card-member').filter(
            has=p.locator('.language-card-original', has_text=surface)).first
    return member.evaluate(READ_MEMBER_JS)


def scenario_hebrew(app):
    """Hebrew Word Anatomy spec: the db.js queries and the Hebrew decode path
    against the live database (U1), then the word card checks of Item 9."""
    p = app.page
    db = sqlite3.connect(f"file:{os.path.join(ROOT, 'data', 'language.db')}?mode=ro", uri=True)
    codes = [r[0] for r in db.execute(
        "SELECT DISTINCT morph_code FROM original_words WHERE language = 'hebrew' AND morph_code != ''")]
    gen_1_1 = [hebrew_word_id(db, 1001001, i) for i in range(7)]
    ketiv_ids = {'Gen 9:21 #07': hebrew_word_id(db, 1009021, 6), 'Gen 8:17 #14': hebrew_word_id(db, 1008017, 13)}
    psalm_119 = [r[0] for r in db.execute(
        "SELECT id FROM original_words WHERE verse_id BETWEEN 19119001 AND 19119176")]
    expected_ketiv = {k: [db.execute('SELECT ketiv_hebrew FROM original_word_variants WHERE word_id = ?', (i,)).fetchone()[0], kind]
                      for (k, i), kind in zip(ketiv_ids.items(), ('meaning', 'spelling'))}
    gen_1_1_first, gen_1_1_seventh = hebrew_surface_pieces(db, 1001001, 0), hebrew_surface_pieces(db, 1001001, 6)
    psalm_119_pieces = db.execute(
        "SELECT COUNT(*) FROM original_word_pieces WHERE word_id IN (SELECT id FROM original_words "
        "WHERE verse_id BETWEEN 19119001 AND 19119176)").fetchone()[0]
    db.close()

    res = p.evaluate("""async ([codes, gen11, ketivIds, psalm119]) => {
        const g = await import('./js/grammar-decode.js');
        const db = await import('./js/db.js');
        const undecoded = [], bare = [];
        for (const code of codes) {
            const parts = await g.decodeMorphCode(code);
            for (const part of parts) for (const line of part.lines) if (!line.includes(' - ')) bare.push(`${part.code}: ${line}`);
            const pieces = g.splitHebrewMorphCode(code);
            const expected = pieces.flatMap((subword, s) => subword.map(c => [c, s]));
            if (parts.length !== expected.length
                || parts.some((part, i) => part.code !== expected[i][0] || part.subwordIndex !== expected[i][1]
                                           || part.lines.length === 0)) undecoded.push(code);
        }
        const affixes = await db.getHebrewAffixes();
        const again = await db.getHebrewAffixes();
        const words = await db.getOriginalWordsForVerses([1001001]);
        const pieces = await db.getPiecesForWords(gen11);
        const split = splitWord => splitWord && splitWord.flatMap(s => s.pieces.map(p =>
            [p.surface, p.morphCode, p.role, p.dictionaryGloss]));
        const variants = await db.getVariantsForWords(Object.values(ketivIds));
        const manyPieces = await db.getPiecesForWords(psalm119);
        return {
            undecoded, bare,
            affixCount: affixes.size, cached: affixes === again,
            h9001: [affixes.get('H9001').form, affixes.get('H9001').gloss],
            h9033: [affixes.get('H9033').form, affixes.get('H9033').glossByForm.get('Ss3m')],
            gen11Pieces: gen11.map(id => pieces.get(id)?.pieceStrongs ?? null),
            first: split(g.splitHebrewWord(words[0], pieces.get(words[0].id), affixes)),
            seventh: split(g.splitHebrewWord(words[6], pieces.get(words[6].id), affixes)),
            oneWord: g.splitHebrewWord(words[1], pieces.get(words[1].id), affixes),
            ketiv: Object.fromEntries(Object.entries(ketivIds).map(([k, id]) =>
                [k, [variants.get(id)?.ketivHebrew, variants.get(id)?.ketivKind]])),
            manyPieces: manyPieces.size,
        };
    }""", [codes, gen_1_1, ketiv_ids, psalm_119])

    check(not res['undecoded'], f"all {len(codes)} Hebrew morph codes decode: one entry per piece, "
          f"in order, each with lines {res['undecoded'][:5]}")
    check(not res['bare'], f"every Hebrew decode line has authored wording {res['bare'][:5]}")
    check(res['affixCount'] == 43 and res['cached'], f"getHebrewAffixes: 43 numbers, cached ({res['affixCount']})")
    check(res['h9001'] == ['ו', '&'], f"H9001 usual form/gloss ({res['h9001']})")
    check(res['h9033'] == ['Os3m', 'he'], f"H9033 usual form Os3m, other form Ss3m 'he' ({res['h9033']})")
    check(res['gen11Pieces'] == ['H9003/{H7225G}', None, None, None, 'H9009/{H8064}', 'H9002/{H0853}', 'H9009/{H0776G}'],
          f"getPiecesForWords Gen 1:1 ({res['gen11Pieces']})")
    check(res['first'] == [[gen_1_1_first[0], 'HR', 'prefix', 'in'], [gen_1_1_first[1], 'HNcfsa', 'root', 'first: beginning']],
          f"splitHebrewWord Gen 1:1 #01 ({res['first']})")
    check(res['seventh'] == [[gen_1_1_seventh[0], 'HTd', 'prefix', 'the'], [gen_1_1_seventh[1], 'HNcfsa', 'root', 'land: country; planet']],
          f"splitHebrewWord Gen 1:1 #07: sof pasuq stripped, gloss fixed ({res['seventh']})")
    check(res['oneWord'] is None, 'splitHebrewWord: one-piece word returns null')
    check(res['ketiv'] == expected_ketiv and all(v[0] for v in expected_ketiv.values()),
          f"getVariantsForWords Ketiv ({res['ketiv']})")
    check(res['manyPieces'] == psalm_119_pieces,
          f"getPiecesForWords over {len(psalm_119)} words (chunked) finds all {psalm_119_pieces} ({res['manyPieces']})")

    # ---- Item 9: the word card
    db = sqlite3.connect(f"file:{os.path.join(ROOT, 'data', 'language.db')}?mode=ro", uri=True)
    has_lines = lambda card: all(piece['lines'] for piece in card['pieces'])

    card = read_word_card(app, db, 1001001, 0)
    check([(x['role'], x['gloss']) for x in card['pieces']] == [('Prefix', '“in”'), ('Word', '“beginning”')] and has_lines(card),
          f"Gen 1:1 #01: Prefix \"in\" + Word \"beginning\", each with decoded lines ({card['pieces']})")

    card = read_word_card(app, db, 1001001, 6)
    check(card['general'] == 'land: country; planet', f"Gen 1:1 #07: General usage reads 'land: country; planet' ({card['general']})")
    check(len(card['pieces']) == 2 and '׃' not in ''.join(x['hebrew'] for x in card['pieces']),
          f"Gen 1:1 #07: 2 pieces, sof pasuq not a piece ({[x['hebrew'] for x in card['pieces']]})")

    card = read_word_card(app, db, 1001003, 0)
    prefix_lines = card['pieces'][0]['lines'] if card['pieces'] else []
    verb_form = [l for l in (card['pieces'][1]['lines'] if len(card['pieces']) > 1 else []) if l.startswith('Consecutive Imperfect')]
    check(card['pieces'] and card['pieces'][0]['role'] == 'Prefix' and any(l.startswith('Consecutive - ') for l in prefix_lines),
          f"Gen 1:3 #01: the Hc prefix decodes ({prefix_lines})")
    check(len(verb_form) == 1 and ' - Usually ' in verb_form[0] and 'will' not in verb_form[0],
          f"Gen 1:3 #01: verb form wording is hedged, no certain time ({verb_form})")

    card = read_word_card(app, db, 1002002, 4)
    check(card['pieces'] and (card['pieces'][-1]['role'], card['pieces'][-1]['gloss']) == ('Suffix', '“his”'),
          f"Gen 2:2 #05: Suffix piece \"his\" ({card['pieces']})")

    for verse, position, kind, note in ((1008017, 13, 'spelling', 'Spelling difference only.'),
                                        (1009021, 6, 'meaning', 'The text is read as shown above (Qere)')):
        expected = db.execute('SELECT ketiv_hebrew FROM original_word_variants v JOIN original_words w ON w.id = v.word_id '
                              'WHERE w.verse_id = ? AND w.word_position = ?', (verse, position)).fetchone()[0]
        card = read_word_card(app, db, verse, position)
        check(card['ketiv'] == expected and (card['ketivNote'] or '').startswith(note),
              f"{'Gen 8:17' if verse == 1008017 else 'Gen 9:21'}: Ketiv line, {kind} note ({card['ketiv']}, {card['ketivNote']})")

    manuscript_variants(app, db)

    card = read_word_card(app, db, 12019037, 7)
    check(len(card['subwords']) == 2 and len(card['pieces']) == 4,
          f"2Ki 19:37 #08: two written words, each a group of pieces ({card['subwords']}, {len(card['pieces'])} pieces)")

    card = read_word_card(app, db, 13027012, 5)
    surface = word_surface(db, 13027012, 5)
    expected = [piece for subword in surface.replace('\\׀', '').split('/ /') for piece in subword.split('/')]
    check([x['hebrew'] for x in card['pieces']] == expected and [x['role'] for x in card['pieces']] == ['Prefix', 'Word', 'Word']
          and len(card['subwords']) == 2,
          f"1Ch 27:12 #06: paseq row aligns, pieces correct ({[(x['hebrew'], x['role']) for x in card['pieces']]})")

    words_2_4 = db.execute("SELECT word_position FROM original_words WHERE verse_id = 27002004 ORDER BY 1").fetchall()
    labels = [read_word_card(app, db, 27002004, w, tier2=False)['aramaic'] for (w,) in words_2_4]
    check(labels[:4] == [False] * 4 and all(labels[4:]), f"Dan 2:4: no Aramaic label on words 1-4, label on the rest ({labels})")

    verb = db.execute("SELECT word_position FROM original_words WHERE verse_id = 27003001 AND morph_code GLOB 'AV[qh]*' "
                      "ORDER BY 1").fetchone()[0]
    card = read_word_card(app, db, 27003001, verb)
    lines = card['plainLines'] + [l for x in card['pieces'] for l in x['lines']]
    check(card['aramaic'] and any(l.startswith(('Peal - ', 'Haphel - ')) for l in lines),
          f"Dan 3:1: Aramaic label, Aramaic stem wording ({card['aramaic']}, {lines[:3]})")

    card = read_word_card(app, db, 19044014, 5)
    check([(x['role'], x['gloss']) for x in card['pieces']] == [('Prefix', '“among the”'), ('Word', '“peoples”')] and has_lines(card),
          f"Psa 44:14 #06: the upstream V row renders ({card['pieces']})")

    card = read_word_card(app, db, 1001001, 1)
    check(not card['pieces'] and card['plainLines'], f"one-piece word (Gen 1:1 #02): Greek-style lines, no piece blocks ({card['plainLines'][:2]})")

    card = read_word_card(app, db, 43001001, 0)
    check(not card['pieces'] and card['plainLines'] and card['lexiconButton'] and not card['aramaic'],
          f"John 1:1: Greek tier 2 unchanged ({card['plainLines'][:2]})")
    db.close()

    p.click('#global-settings-btn')
    credits = p.evaluate("document.querySelector('#global-settings-popover .settings-credits-list')?.textContent || ''")
    check('TEHMC' in credits and 'TEGMC' in credits, 'TEHMC credited next to TEGMC in Data & Attribution')
    return FAILURES


# ---------------------------------------------------------------- offline
LANGUAGE_DB_PATH = os.path.join(ROOT, 'data', 'language.db')
LANGUAGE_DB_SIZE = os.path.getsize(LANGUAGE_DB_PATH)
UNAVAILABLE_TEXT = 'downloads the first time Ember is online'
DOWNLOADING_TEXT = 'Downloading original-language data'

# Records every sql.js Database the app opens and its byte length, without any
# hook in the app: sql-wasm.js assigns the initSqlJs global, so an accessor on
# window can wrap what it returns. language.db is the only 64 MB one.
SQL_HOOK_JS = """
window.__emberTest = { databaseSizes: [], databases: [] };
(() => {
    let realInit;
    Object.defineProperty(window, 'initSqlJs', {
        configurable: true,
        set(value) { realInit = value; },
        get() {
            return realInit && (async (config) => {
                const SQL = await realInit(config);
                const Original = SQL.Database;
                SQL.Database = function (data) {
                    const database = new Original(data);
                    window.__emberTest.databaseSizes.push(data ? data.length : 0);
                    window.__emberTest.databases.push(database);
                    return database;
                };
                SQL.Database.prototype = Original.prototype;
                return SQL;
            });
        },
    });
})();
"""


def is_expected_network_line(message):
    """The browser's own line for a failed request under data/. JS can't suppress
    it, and these scenarios fail those requests on purpose."""
    return (message.text.startswith('Failed to load resource')
            and '/data/' in (message.location or {}).get('url', ''))


class OfflineRun:
    """One fresh profile: a new context with the Database hook and a request log."""

    def __init__(self, browser):
        self.ctx = browser.new_context(viewport={'width': 1600, 'height': 1000})
        self.ctx.add_init_script(SQL_HOOK_JS)
        self.requests = []
        self.lexicon_requests = []
        self.new_page()

    def new_page(self):
        page = self.ctx.new_page()
        page.on('request', lambda r: self.requests.append(r.url) if r.url.endswith('/data/language.db') else None)
        page.on('request', lambda r: self.lexicon_requests.append(r.url) if r.url.endswith('/data/lexicon-hebrew.db') else None)
        self.app = App(page, ignore=is_expected_network_line)
        self.page = page
        return page

    def boot(self):
        self.app.boot(SW_URL)

    def reload(self):
        self.page.reload()
        self.page.wait_for_selector('#loading.hidden', state='attached', timeout=60_000)
        self.page.wait_for_selector('#reader-pane-a .verse', timeout=30_000)

    def worker_ready(self):
        self.page.evaluate('navigator.serviceWorker.ready')
        self.page.wait_for_timeout(1500)

    def opfs_size(self):
        return self.page.evaluate("""async () => {
            const root = await navigator.storage.getDirectory();
            try { return (await (await root.getFileHandle('language.db')).getFile()).size; }
            catch (_) { return null; }
        }""")

    def wait_for_download(self, timeout_ms=30_000):
        """Polls the size, not existence: an empty file sits at the real name for
        the whole download."""
        waited = 0
        while self.opfs_size() != LANGUAGE_DB_SIZE and waited < timeout_ms:
            self.page.wait_for_timeout(100)
            waited += 100
        return self.opfs_size() == LANGUAGE_DB_SIZE

    def language_db_opened(self):
        return LANGUAGE_DB_SIZE in self.page.evaluate('window.__emberTest.databaseSizes')

    def language_text(self):
        return self.page.evaluate("document.getElementById('language-tab').textContent")

    def open_language(self, book, chapter, verse_id):
        self.app.navigate(book, chapter)
        self.app.select_verse(verse_id)
        self.page.click('#reference-tabs [data-tab="language"]')

    def verse_rows_render(self, book, chapter, verse_id, script):
        self.open_language(book, chapter, verse_id)
        self.page.wait_for_selector(f'.language-word-row .language-{script}', timeout=30_000)
        return True

    def wait_for_message(self, text):
        self.page.wait_for_function('(text) => document.getElementById("language-tab").textContent.includes(text)',
                                    arg=text, timeout=15_000)
        return True

    def check_no_errors(self, label):
        check(self.app.errors == [], f'{label}: no app console errors {self.app.errors[:3]}')

    def close(self):
        self.ctx.close()


def offline_happy_path(browser):
    run = OfflineRun(browser)
    p = run.page
    run.boot()
    run.worker_ready()
    check(run.wait_for_download(), 'language.db reaches OPFS without the Language tab being opened')
    check(len(run.requests) == 1, f'one request for language.db ({len(run.requests)})')
    check(not run.language_db_opened(), 'downloading did not open a Database')
    run.app.select_verse(1001001)
    p.wait_for_timeout(500)
    active = p.evaluate("document.querySelector('#reference-tabs .tab-btn.active').dataset.tab")
    check(active == 'info' and not run.language_db_opened(), f'a verse click on the {active} tab does not open it either')

    run.ctx.set_offline(True)
    run.reload()
    check(run.verse_rows_render(43, 1, 43001001, 'greek'), 'offline: John 1:1 renders Greek')
    check(run.verse_rows_render(1, 1, 1001001, 'hebrew'), 'offline: Genesis 1:1 renders Hebrew')
    run.app.navigate(19, 3)
    p.wait_for_function("document.querySelector('.verse.verse-title')?.textContent.includes('David')", timeout=15_000)
    check(True, 'offline: KJV Psalm 3 shows its gloss title')
    run.check_no_errors('happy path')
    run.close()


def retry_by_returning_to_tab(run):
    run.page.click('#reference-tabs [data-tab="info"]')
    run.page.click('#reference-tabs [data-tab="language"]')
    run.page.wait_for_selector('.language-word-row .language-greek', timeout=30_000)
    return True


def offline_never_downloaded_and_recovery(browser):
    run = OfflineRun(browser)
    p = run.page
    p.route('**/data/language.db', lambda route: route.abort())
    run.boot()
    run.worker_ready()
    p.wait_for_timeout(2500)  # the background attempt has failed by now
    run.open_language(43, 1, 43001001)
    check(run.wait_for_message(UNAVAILABLE_TEXT), 'never downloaded: the Language tab shows the message')
    run.app.navigate(19, 3)
    p.wait_for_timeout(500)
    verses = p.evaluate("document.querySelectorAll('#reader-pane-a .verse').length")
    title = p.evaluate("!!document.querySelector('.verse.verse-title')")
    check(verses == 8 and not title, f'never downloaded: Psalm 3 renders, no title row ({verses} verses)')
    run.check_no_errors('never downloaded')

    # A warm HTTP cache hides the plan/template seeders from an offline boot.
    # Cleared, they really fail, and still may only warn.
    run.ctx.set_offline(True)
    run.ctx.new_cdp_session(p).send('Network.clearBrowserCache')
    run.reload()
    p.wait_for_timeout(2500)
    run.open_language(43, 1, 43001001)
    check(run.wait_for_message(UNAVAILABLE_TEXT), 'offline boot, cold HTTP cache: message shows')
    run.check_no_errors('offline boot, cold HTTP cache')

    run.ctx.set_offline(False)
    p.wait_for_timeout(500)  # still blocked: this attempt fails too, and re-arms
    time_origin = p.evaluate('performance.timeOrigin')
    p.unroute('**/data/language.db')
    p.evaluate("window.dispatchEvent(new Event('online'))")
    check(run.wait_for_download(), 'recovery: the online path downloads the file')
    p.wait_for_selector('.language-word-row .language-greek', timeout=30_000)
    check(True, 'recovery: the tab showing the message renders by itself once the download starts')
    check(run.verse_rows_render(43, 1, 43001002, 'greek'), 'recovery: next selection renders')
    check(p.evaluate('performance.timeOrigin') == time_origin, 'recovery: no reload happened')
    run.check_no_errors('recovery')
    run.close()

    # Retry on next use, with no online event at all. Each waits out the background
    # attempt first, so only the retry under test can load the file afterwards.
    for label, retry in (('next selection', lambda run: run.verse_rows_render(43, 1, 43001002, 'greek')),
                         ('returning to the tab', retry_by_returning_to_tab)):
        run = OfflineRun(browser)
        p = run.page
        p.route('**/data/language.db', lambda route: route.abort())
        run.boot()
        p.wait_for_timeout(2500)
        run.open_language(43, 1, 43001001)
        check(run.wait_for_message(UNAVAILABLE_TEXT), f'retry on {label}: first use fails with the message')
        p.unroute('**/data/language.db')
        check(retry(run), f'retry on {label}: renders without an online event')
        run.check_no_errors(f'retry on {label}')
        run.close()

    # Offline at boot, online later
    run = OfflineRun(browser)
    p = run.page
    p.route('**/data/language.db', lambda route: route.abort())
    run.boot()
    run.worker_ready()
    p.unroute('**/data/language.db')
    run.ctx.set_offline(True)
    run.reload()
    p.wait_for_timeout(2500)
    check(run.opfs_size() != LANGUAGE_DB_SIZE, 'offline at boot: nothing downloaded yet')
    run.ctx.set_offline(False)
    p.wait_for_timeout(500)
    p.evaluate("window.dispatchEvent(new Event('online'))")  # navigator.onLine is unreliable across an offline reload here
    check(run.wait_for_download(), 'offline at boot: going online later downloads it without a reload')
    run.check_no_errors('offline at boot')
    run.close()


def offline_single_download(browser):
    held = []
    for order in ('tab first', 'background first'):
        held.clear()
        run = OfflineRun(browser)
        p = run.page
        p.route('**/data/language.db', lambda route: held.append(route))
        run.boot()
        if order == 'background first':
            p.wait_for_timeout(2500)
            check(len(held) == 1, 'background first: the background download has started')
        run.app.select_verse(1001001)
        p.click('#reference-tabs [data-tab="language"]')
        check(run.wait_for_message(DOWNLOADING_TEXT), f'{order}: the downloading state shows')
        p.wait_for_timeout(2500)  # past the background timer, whichever came first
        check(DOWNLOADING_TEXT in run.language_text(), f'{order}: still showing it while the download is held')
        held[0].continue_()
        p.wait_for_selector('.language-word-row .language-hebrew', timeout=30_000)
        check(len(run.requests) == 1, f'{order}: exactly one request for language.db ({len(run.requests)})')
        run.check_no_errors(order)
        run.close()


def offline_interrupted(browser):
    # A real interruption: tab closed mid-download
    run = OfflineRun(browser)
    p = run.page
    run.boot()
    cdp = run.ctx.new_cdp_session(p)
    cdp.send('Network.enable')
    cdp.send('Network.emulateNetworkConditions', {'offline': False, 'latency': 0,
                                                  'downloadThroughput': 4 * 1024 * 1024, 'uploadThroughput': 4 * 1024 * 1024})
    p.wait_for_timeout(4000)  # timer fired, a few MB in
    check(run.opfs_size() == 0, f'mid-download the real name is an empty file ({run.opfs_size()})')
    run.new_page()
    p.close()
    run.page.goto(SW_URL + 'manifest.json')
    run.page.wait_for_timeout(500)
    check(run.opfs_size() == 0, f'closing the tab leaves that empty file ({run.opfs_size()})')
    run.boot()
    check(run.wait_for_download(), 'tab closed mid-download: the next boot re-downloads it')
    check(run.verse_rows_render(43, 1, 43001001, 'greek'), 'tab closed mid-download: Language tab works')
    run.check_no_errors('tab closed')
    run.close()

    # The same empty-file hole in a translation, and an offline boot that can't repair it yet
    run = OfflineRun(browser)
    p = run.page
    run.boot()
    run.worker_ready()
    empty_asv = """async () => {
        const root = await navigator.storage.getDirectory();
        const translations = await root.getDirectoryHandle('translations');
        const writable = await (await translations.getFileHandle('asv.db')).createWritable();
        await writable.close();
    }"""
    asv_size = """async () => {
        const root = await navigator.storage.getDirectory();
        const translations = await root.getDirectoryHandle('translations');
        return (await (await translations.getFileHandle('asv.db')).getFile()).size;
    }"""
    asv_size_on_disk = os.path.getsize(os.path.join(ROOT, 'data', 'translations', 'asv.db'))
    p.evaluate(empty_asv)
    check(p.evaluate(asv_size) == 0, 'translation file emptied, as a tab closed mid-seed would leave it')
    # Offline, it can't be repaired yet: seeding logs its failure, and the app must still come up
    run.ctx.set_offline(True)
    run.ctx.new_cdp_session(p).send('Network.clearBrowserCache')
    run.reload()
    verses = p.evaluate("import('./js/db.js').then(db => db.getChapter(2, 43, 3).length)")
    check(verses == 36, f'empty translation file, offline: the app boots and falls back to KJV ({verses} verses in John 3)')
    run.app.errors.clear()  # the failed re-seed and open are real errors, reported on purpose
    run.ctx.set_offline(False)
    run.reload()
    check(p.evaluate(asv_size) == asv_size_on_disk, 'empty translation file: seeded again on the next boot')
    verses = p.evaluate("import('./js/db.js').then(db => db.getChapter(2, 43, 3).length)")
    check(verses == 36, f'empty translation file: ASV works after the repair ({verses} verses in John 3)')
    run.check_no_errors('empty translation')
    run.close()

    # An empty file already there, as older builds could leave behind
    run = OfflineRun(browser)
    p = run.page
    p.route('**/data/language.db', lambda route: route.abort())
    run.boot()
    p.unroute('**/data/language.db')
    p.evaluate("navigator.storage.getDirectory().then(root => root.getFileHandle('language.db', { create: true }))")
    run.reload()
    check(run.wait_for_download(), 'existing 0-byte file: replaced on the next boot')
    check(run.verse_rows_render(1, 1, 1001001, 'hebrew'), 'existing 0-byte file: Language tab works')
    run.check_no_errors('0-byte file')
    run.close()

    # A response that ends cleanly but short: only the header check can catch it
    with open(LANGUAGE_DB_PATH, 'rb') as fh:
        truncated = fh.read(1_000_000)
    run = OfflineRun(browser)
    p = run.page
    p.route('**/data/language.db', lambda route: route.fulfill(status=200, body=truncated, content_type='application/octet-stream'))
    run.boot()
    p.wait_for_timeout(3000)
    check(run.opfs_size() == len(truncated), f'truncated body: stored short ({run.opfs_size()})')
    run.open_language(43, 1, 43001001)
    check(run.wait_for_message(UNAVAILABLE_TEXT), 'truncated body: treated as unavailable, not opened')
    check(not run.language_db_opened(), 'truncated body: no Database made from it')
    p.unroute('**/data/language.db')
    run.reload()
    check(run.wait_for_download(), 'truncated file: replaced on the next boot')
    check(run.verse_rows_render(43, 1, 43001001, 'greek'), 'truncated file: Language tab works')
    run.check_no_errors('truncated body')
    run.close()


def offline_tab_switch(browser):
    run = OfflineRun(browser)
    p = run.page
    run.boot()
    run.wait_for_download()
    run.app.select_verse(1001001)
    p.wait_for_timeout(300)
    check(not run.language_db_opened() and run.language_text() == '', 'selecting on Info leaves the Language tab unrendered')
    p.click('#reference-tabs [data-tab="language"]')
    p.wait_for_selector('.language-word-row .language-hebrew', timeout=30_000)
    check(run.language_db_opened(), 'switching to the tab renders the selected verse with no second click')
    p.locator('.language-word-row').first.click()
    p.wait_for_selector('.language-word-card')
    p.click('#reference-tabs [data-tab="info"]')
    p.click('#reference-tabs [data-tab="language"]')
    p.wait_for_timeout(300)
    check(p.locator('.language-word-card').count() == 1, 'an open word card survives switching away and back')

    p.click('#reference-tabs [data-tab="info"]')
    run.app.select_verse(1001002)
    p.wait_for_timeout(200)
    check(p.locator('.language-word-row').count() == 0, 'a selection made while hidden clears the old rows')
    p.click('#reader-pane-a .pane-content', position={'x': 5, 'y': 5})
    p.wait_for_timeout(200)
    p.click('#reference-tabs [data-tab="language"]')
    p.wait_for_timeout(300)
    check('Select a verse' in run.language_text(), 'clearing the selection while hidden shows the empty state, not a stale verse')
    run.check_no_errors('tab switch')
    run.close()


def passes_header_check(path):
    """db.js:isCompleteSqliteFile's real branch: page size x page count is the file size,
    and the page count is valid (version-valid-for equals the change counter)."""
    with open(path, 'rb') as fh:
        header = fh.read(100)
    page_size = struct.unpack('>H', header[16:18])[0]
    page_count, change_counter, valid_for = (struct.unpack('>I', header[o:o + 4])[0] for o in (28, 24, 92))
    return change_counter == valid_for and page_size * page_count == os.path.getsize(path)


def scenario_offline(browser):
    """Offline_Language_And_Stress_Test_Spec Item 1d. Each part needs its own
    fresh profile, so this takes the browser rather than one booted app."""
    for path in (LANGUAGE_DB_PATH, LEXICON_DB_PATH):
        check(passes_header_check(path),
              f'shipped {os.path.basename(path)} passes the real header check, not the "unverifiable" branch')
    offline_happy_path(browser)
    offline_never_downloaded_and_recovery(browser)
    offline_single_download(browser)
    offline_interrupted(browser)
    offline_tab_switch(browser)
    return FAILURES


# ---------------------------------------------------------------- lexicon
LEXICON_DB_PATH = os.path.join(ROOT, 'data', 'lexicon-hebrew.db')
LEXICON_DB_SIZE = os.path.getsize(LEXICON_DB_PATH)
LEXICON_UNAVAILABLE_TEXT = 'The Hebrew lexicon downloads the first time Ember is online'
LEXICON_LINK = '.language-card-tier2 > .language-card-lexicon-btn'

# Reads one word card member's Hebrew tier 3 into plain data.
READ_LEXICON_JS = """(member) => {
    const text = (el) => el ? el.textContent.replace(/\\s+/g, ' ').trim() : null;
    const tier3 = member.querySelector('.language-card-lexicon');
    const strongs = tier3 && tier3.querySelector('.language-lexicon-strongs');
    const bdb = tier3 && tier3.querySelector('.language-lexicon-bdb');
    const field = (label) => {
        const f = strongs && [...strongs.querySelectorAll('.language-detail-field')]
            .find(f => text(f.querySelector('.language-detail-label')) === label);
        return f ? text(f.querySelector('.language-detail-value')) : null;
    };
    const entries = bdb ? [...bdb.querySelectorAll(':scope > .language-lexicon-bdb-entry')] : [];
    return {
        links: [...member.querySelectorAll('.language-card-tier2 > .language-card-lexicon-btn')].map(text),
        message: tier3 && !strongs ? text(tier3) : null,
        headword: text(strongs && strongs.querySelector('.language-lexicon-headword')),
        strongsAramaic: !!(strongs && strongs.querySelector(':scope > .language-card-language')),
        meaning: field('Meaning'),
        kjv: field('KJV translates as'),
        intro: bdb ? [...bdb.querySelectorAll(':scope > .language-lexicon-quiet')].map(text) : [],
        entries: entries.map(e => ({
            id: e.dataset.bdbId,
            text: text(e.querySelector('.language-detail-lexicon')),
            aramaic: !!e.querySelector(':scope > .language-card-language'),
            abridged: !!e.querySelector(':scope > .language-lexicon-quiet'),
            topSenses: [...e.querySelectorAll('.language-detail-lexicon > .language-lexicon-sense > .language-lexicon-sense-label')].map(text),
        })),
        collapsed: bdb ? [...bdb.querySelectorAll('.language-lexicon-entry-btn')].map(b => ({ text: text(b), open: b.classList.contains('open') })) : [],
        placeholders: tier3 ? [...tier3.querySelectorAll('.language-lexicon-placeholder')].map(text) : [],
        tier2Lines: member.querySelectorAll('.language-card-tier2 .language-morph-decode-line').length,
    };
}"""

LEXICON_SETTLED_JS = """() => { const t = document.querySelector('.language-card-lexicon');
    return !!t && !t.dataset.loading; }"""


def open_tier2(app, db, verse_id, word_position):
    """Open one word's card and its tier 2; returns a locator for that member."""
    p = app.page
    app.navigate(verse_id // 1_000_000, verse_id // 1000 % 1000)
    app.select_verse(verse_id)
    p.click('#reference-tabs [data-tab="language"]')
    p.wait_for_selector('.language-word-row', timeout=60_000)
    surface = word_surface(db, verse_id, word_position)
    p.locator('.language-word-row', has_text=surface).first.click()
    p.wait_for_selector('.language-word-card')
    member = p.locator('.language-card-member').filter(has=p.locator('.language-card-original', has_text=surface)).first
    member.locator('.language-card-more-btn').click()
    p.wait_for_selector('.language-card-tier2')
    return member


def open_lexicon(app, db, verse_id, word_position, link=0):
    """Open one word's Hebrew Lexicon and read it once it has loaded (or failed)."""
    member = open_tier2(app, db, verse_id, word_position)
    member.locator(LEXICON_LINK).nth(link).click()
    app.page.wait_for_function(LEXICON_SETTLED_JS, timeout=60_000)
    app.page.wait_for_timeout(100)
    return member, member.evaluate(READ_LEXICON_JS)


def lexicon_words(app, db, lexicon):
    """Item 8's table, word by word, against the live app."""
    p = app.page
    strongs_headword = lambda base: lexicon.execute(
        'SELECT headword FROM lexicon_strongs_hebrew WHERE strongs_base = ?', (base,)).fetchone()[0]

    member, card = open_lexicon(app, db, 1001001, 1)  # Gen 1:1 #02 בָּרָא, H1254A
    check(card['links'] == ['Hide Lexicon'], f"Gen 1:1 #02: one Lexicon link ({card['links']})")
    check('create' in (card['meaning'] or ''), "Gen 1:1 #02: Strong's meaning shows \"create\"")
    check(any('covers 2 entries' in line for line in card['intro']), 'Gen 1:1 #02: the "covers 2 entries" line shows')
    check(len(card['entries']) == 1 and 'shape' in card['entries'][0]['text'] and 'create' in card['entries'][0]['text'],
          'Gen 1:1 #02: "shape, create" is open')
    check(len(card['collapsed']) == 1 and 'be fat' in card['collapsed'][0]['text'] and not card['collapsed'][0]['open'],
          f"Gen 1:1 #02: \"be fat\" collapsed below it ({card['collapsed']})")
    member.locator('.language-lexicon-entry-btn').click()
    p.wait_for_timeout(300)
    card = member.evaluate(READ_LEXICON_JS)
    check(len(card['entries']) == 2 and 'be fat' in card['entries'][1]['text'] and card['collapsed'][0]['open'],
          'Gen 1:1 #02: tapping "be fat" expands it in place')

    member, card = open_lexicon(app, db, 1001002, 8)  # Gen 1:2 #09 וְרוּחַ, H7307G
    check(card['links'] == ['Hide Lexicon'] and card['headword'] == strongs_headword(7307),
          f"Gen 1:2 #09: one link, for the root רוּחַ, not the ו prefix ({card['links']}, {card['headword']})")
    check(card['entries'] and card['entries'][0]['topSenses'] == [str(n) for n in range(1, 10)],
          f"Gen 1:2 #09: BDB senses 1–9 render as an outline ({card['entries'][0]['topSenses'] if card['entries'] else None})")
    check(card['entries'] and card['entries'][0]['abridged'], 'Gen 1:2 #09: a base entry shows the abridged note')

    member, card = open_lexicon(app, db, 2034006, 13)  # Exo 34:6 #14 חֶסֶד, H2617A
    check(card['entries'] and 'goodness' in card['entries'][0]['text'] and 'kindness' in card['entries'][0]['text'],
          'Exo 34:6 #14: "goodness, kindness" entry first')
    check(len(card['collapsed']) == 1 and 'shame' in card['collapsed'][0]['text'] and not card['collapsed'][0]['open'],
          'Exo 34:6 #14: "shame, reproach" second and collapsed')

    member, card = open_lexicon(app, db, 1001001, 6)  # Gen 1:1 #07 הָאָרֶץ, H0776G
    check(card['headword'] == strongs_headword(776), f"Gen 1:1 #07: Lexicon for אֶרֶץ ({card['headword']})")
    check(bool(card['kjv']), 'Gen 1:1 #07: KJV renderings labeled "KJV translates as"')

    member, card = open_lexicon(app, db, 27002018, 4)  # Dan 2:18 #05 אֱלָהּ, H0426
    check(card['strongsAramaic'] and card['entries'] and card['entries'][0]['aramaic'],
          'Dan 2:18 #05: Aramaic label in both sections')
    check(card['entries'] and 'god, God' in card['entries'][0]['text'], 'Dan 2:18 #05: the Aramaic BDB entry ("god, God")')

    member = open_tier2(app, db, 1001011, 15)  # Gen 1:11 #16 בּוֹ, root H9033
    check(member.locator(LEXICON_LINK).count() == 0, 'Gen 1:11 #16: no Lexicon link for a STEP-only root')

    member, card = open_lexicon(app, db, 2013004, 4)  # Exo 13:4 #05 הָאָבִיב, H0024
    statuses = {r[0] for r in lexicon.execute(
        'SELECT b.status FROM lexicon_hebrew_links l JOIN lexicon_bdb_hebrew b USING (bdb_id) WHERE l.strongs_base = 24')}
    check(statuses == {'done'} and card['entries'] and not any(e['abridged'] for e in card['entries']),
          f'Exo 13:4 #05: a done entry has no abridged note ({statuses})')

    member, card = open_lexicon(app, db, 2032020, 11)  # Exo 32:20 #12 וַיִּזֶר, H2219
    check(card['placeholders'] == ['[Arabic]', '[Syriac]', '[Ethiopic]'],
          f"untyped foreign words show in brackets ({card['placeholders']})")
    neh = db.execute("SELECT verse_id, word_position FROM original_words WHERE strongs_number GLOB 'H0114*' "
                     "ORDER BY verse_id, word_position LIMIT 1").fetchone()
    member, card = open_lexicon(app, db, *neh)  # Neh 7:61 אַדּוֹן, H0114: "id. [a.be.ad]"
    target = lexicon.execute("SELECT headword FROM lexicon_bdb_hebrew WHERE bdb_id = 'a.be.ad'").fetchone()[0]
    check(card['entries'] and 'a.be.ad' not in card['entries'][0]['text'] and f'[{target}]' in card['entries'][0]['text'],
          f"an entry pointing at another by id shows that entry's headword ({card['entries'][0]['text'] if card['entries'] else None})")
    member = open_tier2(app, db, 1030011, 2)  # Gen 30:11 #03 בָּא//גָד: two roots
    links = member.locator(LEXICON_LINK).all_inner_texts()
    check(links == ['Show Lexicon (H0935G)', 'Show Lexicon (H1409)'], f'a two-root row gets a link per root ({links})')

    app.navigate(43, 1)
    app.select_verse(43001001)
    p.click('#reference-tabs [data-tab="language"]')
    p.wait_for_selector('.language-word-row .language-greek', timeout=30_000)
    p.locator('.language-word-row').first.click()
    p.locator('.language-card-more-btn').first.click()
    p.locator('.language-card-lexicon-btn').first.click()
    p.wait_for_selector('.language-card-lexicon .language-detail-lexicon')
    greek = p.evaluate("""() => ({ heading: document.querySelector('.language-card-lexicon .language-detail-heading').textContent,
        body: document.querySelector('.language-card-lexicon .language-detail-lexicon').textContent.length,
        hebrew: !!document.querySelector('.language-lexicon-strongs') })""")
    check(greek['heading'] == 'Lexicon (TBESG)' and greek['body'] > 100 and not greek['hebrew'], 'John 1:1: Greek tier 3 unchanged (TBESG)')


def lexicon_rendering(app, lexicon):
    """The renderer against hostile markup (Item 8's safety check) and against every stored string."""
    p = app.page
    res = p.evaluate("""async () => {
        const m = await import('./js/hebrew-lexicon.js');
        const host = document.createElement('div');
        host.appendChild(m.renderHebrewLexiconMarkup('<script>window.__lexiconRan = 1</script><w>x</w>'));
        host.appendChild(m.renderHebrewLexiconMarkup(
            '<w onclick="window.__lexiconRan = 2">x</w><img src="x" onerror="window.__lexiconRan = 3"/>'
            + '<script xmlns="http://www.w3.org/1999/xhtml">window.__lexiconRan = 4</script><ref r="Gen.1.1" onmouseover="1">Gn 1:1</ref>'));
        document.body.appendChild(host);
        await new Promise(r => setTimeout(r, 100));
        const out = { blocked: host.querySelectorAll('script, img, iframe, a, object').length,
            attributes: [...new Set([...host.querySelectorAll('*')].flatMap(e => [...e.attributes].map(a => a.name)))],
            ran: window.__lexiconRan ?? null };
        host.remove();
        return out;
    }""")
    check(res['blocked'] == 0 and res['ran'] is None and not any(a.startswith('on') for a in res['attributes']),
          f"renderHebrewLexiconMarkup: no script element, no event handlers ({res})")

    strings = [row[0] for table, columns in (
        ('lexicon_strongs_hebrew', ('source_markup', 'meaning_markup', 'usage_markup', 'note_markup')),
        ('lexicon_bdb_hebrew', ('body_markup',))) for column in columns
        for row in lexicon.execute(f"SELECT {column} FROM {table} WHERE {column} IS NOT NULL AND {column} != ''")]
    res = p.evaluate("""async (strings) => {
        const m = await import('./js/hebrew-lexicon.js');
        const parser = new DOMParser();
        const warnings = [];
        const warn = console.warn;
        console.warn = (...args) => warnings.push(String(args[0]));
        let unparsed = 0;
        try {
            for (const s of strings) {
                if (parser.parseFromString(`<root>${s}</root>`, 'application/xml').querySelector('parsererror')) unparsed++;
                m.renderHebrewLexiconMarkup(s);
            }
        } finally { console.warn = warn; }
        return { unparsed, warnings };
    }""", strings)
    check(res['unparsed'] == 0 and res['warnings'] == [],
          f"every stored markup string ({len(strings)}) parses and renders from the allowed list ({res['unparsed']}, {res['warnings'][:3]})")


def lexicon_glide(app, db, verse_id=1001001, word_position=2, label='Hebrew (Gen 1:1 #03 אֱלֹהִים)'):
    """A Lexicon opened at the panel's bottom edge comes into view without the tapped link leaving the top."""
    p = app.page
    member = open_tier2(app, db, verse_id, word_position)
    p.evaluate("""() => { const t = document.getElementById('language-tab');
        const link = document.querySelector('.language-card-tier2 > .language-card-lexicon-btn');
        t.scrollTop += link.getBoundingClientRect().bottom - (t.getBoundingClientRect().bottom - 30); }""")
    p.wait_for_timeout(200)
    member.locator(LEXICON_LINK).click()
    p.wait_for_function(LEXICON_SETTLED_JS, timeout=60_000)
    p.wait_for_timeout(1200)
    seen = p.evaluate("""() => { const t = document.getElementById('language-tab').getBoundingClientRect();
        const link = document.querySelector('.language-card-tier2 > .language-card-lexicon-btn').getBoundingClientRect();
        const tier3 = document.querySelector('.language-card-lexicon').getBoundingClientRect();
        return { linkVisible: link.top >= t.top && link.bottom <= t.bottom,
                 tier3Shown: Math.round(Math.min(tier3.bottom, t.bottom) - tier3.top) }; }""")
    check(seen['linkVisible'] and seen['tier3Shown'] > 200,
          f"{label}: a Lexicon opened at the panel's edge glides into view, the link still showing ({seen})")


READ_OCCURRENCES_JS = """() => {
    const text = el => el.textContent.replace(/\\s+/g, ' ').trim();
    const link = document.querySelector('.language-occurrences-btn');
    return {
        link: link ? text(link) : null,
        books: [...document.querySelectorAll('.language-occurrences-book')].map(b => [text(b.firstChild), text(b.lastChild)]),
        rows: [...document.querySelectorAll('.language-occurrence')].map(r => ({
            verseId: Number(r.dataset.verseId),
            times: r.querySelector('.language-occurrence-times') ? Number(text(r.querySelector('.language-occurrence-times')).slice(1)) : 1,
            current: r.classList.contains('current') && !!r.querySelector('.language-occurrence-here'),
            gloss: text(r.querySelector('.language-occurrence-gloss')) })),
        more: document.querySelector('.language-occurrences-more') ? text(document.querySelector('.language-occurrences-more')) : null,
    };
}"""


def open_occurrences(app, db, verse_id, word_position):
    member = open_tier2(app, db, verse_id, word_position)
    member.locator('.language-occurrences-btn').click()
    app.page.wait_for_selector('.language-occurrences-book', timeout=30_000)
    app.page.wait_for_timeout(100)
    return member


def open_occurrence_book(app, name):
    p = app.page
    p.locator('.language-occurrences-book', has=p.locator('span', has_text=name)).first.click()
    p.wait_for_selector('.language-occurrence', timeout=30_000)
    p.wait_for_timeout(100)
    return p.evaluate(READ_OCCURRENCES_JS)


def language_occurrences(app, db):
    """All occurrences of a word: book counts from its STEP number, verses per book, taps that keep the card."""
    p = app.page
    book_names = {row[0]: row[1] for row in sqlite3.connect(os.path.join(ROOT, 'data', 'core.db')).execute('SELECT id, name FROM books')}
    by_book = lambda strongs: db.execute(
        'SELECT verse_id / 1000000, COUNT(*) FROM original_words WHERE strongs_number = ? GROUP BY 1 ORDER BY 1', (strongs,)).fetchall()

    open_occurrences(app, db, 1001001, 1)  # Gen 1:1 #02 בָּרָא, H1254A
    expected = by_book('H1254A')
    total = sum(count for _, count in expected)
    seen = p.evaluate(READ_OCCURRENCES_JS)
    check(seen['link'] == f'All occurrences ({total:,})', f"H1254A: the link counts every occurrence of the sense ({seen['link']}, {total})")
    check(seen['books'] == [[book_names[book], f'{count:,}'] for book, count in expected], f"H1254A: books in canon order with counts ({seen['books'][:3]}…)")
    seen = open_occurrence_book(app, 'Genesis')
    genesis = [row[0] for row in db.execute(
        "SELECT DISTINCT verse_id FROM original_words WHERE strongs_number = 'H1254A' AND verse_id < 2000000 ORDER BY verse_id")]
    check([row['verseId'] for row in seen['rows']] == genesis, f"H1254A: Genesis lists its verses in order ({len(seen['rows'])} rows)")
    check(sum(row['times'] for row in seen['rows']) == dict(expected)[1], 'H1254A: the ×N marks add up to the book count')
    check([row['verseId'] for row in seen['rows'] if row['current']] == [1001001], 'H1254A: this verse is marked, once')
    check(all('/' not in row['gloss'] for row in seen['rows']) and seen['rows'][1]['gloss'] == 'and he created',
          f"glosses read without STEP's '/' marks ({seen['rows'][1]['gloss']!r})")

    res = p.evaluate(REFERENCE_TAP_JS.replace('.language-lexicon-ref', '.language-occurrence').replace('element.dataset.ref === osisRef', 'element.dataset.verseId === osisRef'), '1001021')
    check(res is not None and res['shownVerse'] == 1001021 and res['selectedInPane'] == 1 and res['languageTabActive']
          and p.evaluate("!!document.querySelector('.language-occurrences .language-occurrence')"),
          f'tapping Genesis 1:21 shows it in the reader and leaves the card, its list and the selection as they were ({res})')

    open_occurrences(app, db, 1001001, 2)  # Gen 1:1 #03 אֱלֹהִים, H0430G
    total = sum(count for _, count in by_book('H0430G'))
    seen = p.evaluate(READ_OCCURRENCES_JS)
    check(seen['link'] == f'All occurrences ({total:,})', f"H0430G counts only its own sense, not H0430J ({seen['link']})")

    open_occurrences(app, db, 43001001, 3)  # John 1:1 #04 ὁ, G3588: Luke has 1,033 verses
    seen = open_occurrence_book(app, 'Luke')
    luke_verses = db.execute("SELECT COUNT(DISTINCT verse_id) FROM original_words WHERE strongs_number = 'G3588' AND verse_id / 1000000 = 42").fetchone()[0]
    check(len(seen['rows']) == 100 and seen['more'] == f'Show 100 more of {luke_verses:,} verses', f"a long book shows 100 verses at a time ({len(seen['rows'])}, {seen['more']})")
    p.click('.language-occurrences-more'); p.wait_for_timeout(200)
    check(len(p.evaluate(READ_OCCURRENCES_JS)['rows']) == 200, 'Show more adds the next 100')
    ms = p.evaluate("""async () => { const t = performance.now();
        document.querySelector('.language-occurrences-book:not(.open)').click();
        await new Promise(r => setTimeout(r, 0)); return performance.now() - t; }""")
    print(f'  (a tap with 200 rows open: {ms:.0f} ms)')

    p.locator('.language-word-row.active').click(); p.wait_for_timeout(200)  # close the card
    p.locator('.language-word-row', has_text=word_surface(db, 43001001, 3)).first.click()
    p.wait_for_selector('.language-word-card')
    check(p.evaluate("!document.querySelector('.language-occurrences')"), 'closing the card closes its occurrences')


REFERENCE_TAP_JS = """(osisRef) => {
    const ref = [...document.querySelectorAll('.language-lexicon-ref')].find(element => element.dataset.ref === osisRef);
    if (!ref) return null;
    ref.click();
    const shown = document.querySelector('#reader-pane-a .verse.shown');
    return { shownVerse: shown ? Number(shown.dataset.verseId) : null,
             location: document.querySelector('#reader-pane-a .pane-location').textContent,
             entryStillOpen: !!document.querySelector('#language-tab .language-lexicon-bdb-entry'),
             languageTabActive: document.getElementById('language-tab').classList.contains('active'),
             selectedInPane: document.querySelectorAll('#reader-pane-a .verse.selected').length };
}"""


def lexicon_references(app, db):
    """A BDB scripture reference opens its verse, renumbered from Hebrew, and leaves the entry open."""
    p = app.page
    res = p.evaluate("""async () => {
        const m = await import('./js/hebrew-lexicon.js');
        const cases = [['Exod.9.31', 'Ex 9:31'], ['Ps.56.9', 'ψ 56:9'], ['Joel.4.6', 'Jo 4:6'], ['Mal.3.21', 'Mal 3:21'],
            ['Ps.7.1', 'ψ 7:1'], ['Ps.33', 'ψ 33'], ['iKgs.7.30', '1 K 7:30'], ['Luke.1.42', 'Luke 1:42'],
            ['Lev.26.89', 'Lv 26:89'], ['Ezek.28.13', 'Ez 18:13'], ['', 'Ne 8:4'], ['Jos.21.23', 'Jb 21:23']];
        return cases.map(([r, printed]) => { const t = m.resolveBdbReference(r, printed);
            return t ? (t.verseId ?? `${t.book}:${t.chapter}`) : null; });
    }""")
    expected = [2009031, 19056008, 29003006, 39004003, 19007000, '19:33', 11007030, 42001042, None, None, None, None]
    check(res == expected, f'BDB references resolve, renumbered from Hebrew, and doubtful ones stay plain ({res})')

    member, card = open_lexicon(app, db, 2013004, 4)  # Exo 13:4 #05 הָאָבִיב: Ex 9:31, numbered alike
    p.wait_for_timeout(200)
    res = p.evaluate(REFERENCE_TAP_JS, 'Exod.13.4')  # the verse being studied, already selected
    check(res is not None and res['shownVerse'] is None and res['selectedInPane'] == 1,
          f'tapping the selected verse\'s own reference adds no outline over the selection ({res})')
    res = p.evaluate(REFERENCE_TAP_JS, 'Exod.9.31')
    check(res is not None and res['shownVerse'] == 2009031 and res['location'] == 'Exodus 9',
          f'tapping "Ex 9:31" opens Exodus 9 at verse 31 ({res})')
    check(res is not None and res['entryStillOpen'] and res['languageTabActive'] and res['selectedInPane'] == 0,
          'the tap selects nothing: the Language tab and its BDB entry stay as they were')
    p.click('.language-verse-heading')
    p.wait_for_timeout(200)
    back = p.evaluate("""() => ({
        location: document.querySelector('#reader-pane-a .pane-location').textContent,
        selected: [...document.querySelectorAll('#reader-pane-a .verse.selected')].map(v => Number(v.dataset.verseId)),
        inView: (() => { const v = document.querySelector('#reader-pane-a [data-verse-id="2013004"]').getBoundingClientRect();
                         const c = document.querySelector('#reader-pane-a .pane-content').getBoundingClientRect();
                         return v.top >= c.top && v.bottom <= c.bottom; })(),
        entryStillOpen: !!document.querySelector('#language-tab .language-lexicon-bdb-entry'),
        languageTabActive: document.getElementById('language-tab').classList.contains('active') })""")
    check(back == {'location': 'Exodus 13', 'selected': [2013004], 'inView': True, 'entryStillOpen': True, 'languageTabActive': True},
          f'the verse heading leads back: Exodus 13:4 in view and still outlined as selected, the entry still open ({back})')

    member, card = open_lexicon(app, db, 1005001, 1)  # Gen 5:1 #02 סֵפֶר: its second entry's ψ 56:9 is English Ps 56:8
    member.locator('.language-lexicon-entry-btn').click()
    p.wait_for_timeout(300)
    res = p.evaluate(REFERENCE_TAP_JS, 'Ps.56.9')
    check(res is not None and res['shownVerse'] == 19056008 and res['location'] == 'Psalms 56',
          f'tapping "ψ 56:9" opens Psalm 56:8, its English number ({res})')
    plain = p.evaluate("[...document.querySelectorAll('#language-tab [data-ref]')].filter(e => e.tagName !== 'BUTTON').length")
    check(plain == 0, f'every reference in these entries is a link ({plain} plain)')

    # Selecting the verse mid-fade cancels the animation; the class must still come off.
    app.select_verse(19056008)
    p.wait_for_timeout(100)
    app.select_verse(19056009)
    p.wait_for_timeout(200)  # well inside a replayed 1.6 s fade
    shown = p.evaluate("document.querySelectorAll('#reader-pane-a .verse.shown').length")
    check(shown == 0, f'selecting a verse mid-fade leaves no outline to replay later ({shown})')


def greek_lexicon(app, db):
    """TBESG: outline markers become nested senses, New Testament references link, nothing is lost."""
    p = app.page
    res = p.evaluate("""async () => {
        const m = await import('./js/greek-lexicon.js');
        const cases = [['Mat.27.46', 'Mat.27:46;'], ['Heb.11.4; 12.24', 'Heb.11:4, 12:24'], ['Rom.15.5, 13, 33', 'Rom.15:5, 13, 33'],
            ['3Jn.11', 'III Jo 11'], ['Luk.4.34.', 'Luk.4:34.'], ['Mat.8.30-32', 'Mat.8:30-32'], ['Luke.20.37', 'Luk.20:37'],
            ['Deu.3.24', 'Deu.3:24'], ['Act.5.39', 'Act.5:39'], ['Jhn.2.28', 'Jhn.2:28'], ['Luk.1.5', 'Luk.1:6'], ['1Ma.11.33', '1Ma.11:33']];
        return cases.map(([attribute, label]) => m.resolveGreekReference(attribute, label)
            .map(part => part.target ? [part.text, part.target.book * 1000000 + part.target.chapter * 1000 + part.target.verse] : part.text));
    }""")
    expected = [[['Mat.27:46', 40027046], ';'], [['Heb.11:4', 58011004], ', ', ['12:24', 58012024]],
                [['Rom.15:5', 45015005], ', ', ['13', 45015013], ', ', ['33', 45015033]], [['III Jo 11', 64001011]],
                [['Luk.4:34', 42004034], '.'], [['Mat.8:30-32', 40008030]], [['Luk.20:37', 42020037]],
                ['Deu.3:24'], ['Act.5:39'], ['Jhn.2:28'], ['Luk.1:6'], ['1Ma.11:33']]
    check(res == expected, f'Greek references: New Testament verses link, one link per verse; the Septuagint, a differently numbered verse, '
          f'a missing verse and a mismatched label stay text ({[r for r, e in zip(res, expected) if r != e]})')

    res = p.evaluate("""async () => {
        const m = await import('./js/greek-lexicon.js');
        const host = document.createElement('div');
        host.appendChild(m.renderGreekLexiconMeaning(
            "<script>window.__greekRan = 1</script><img src=x onerror='window.__greekRan = 2'>&lt;b&gt;bold?&lt;/b&gt; "
            + "<ref='Mat.1.1' onclick='window.__greekRan = 3'>Mat.1:1</ref><a href=\\"javascript:void(0)\\" title='t'>era</a>"));
        document.body.appendChild(host);
        await new Promise(r => setTimeout(r, 100));
        const out = { elements: [...host.querySelectorAll('*')].map(e => e.tagName),
            attributes: [...new Set([...host.querySelectorAll('*')].flatMap(e => [...e.attributes].map(a => a.name)))],
            text: host.textContent, ran: window.__greekRan ?? null };
        host.remove();
        return out;
    }""")
    check(res['ran'] is None and not set(res['elements']) - {'DIV', 'BUTTON'} and not any(a.startswith('on') or a == 'href' for a in res['attributes'])
          and '<b>bold?</b>' in res['text'], f'hostile Greek markup: text only, no handlers, no live tags ({res})')

    entries = [(row[0], row[1]) for row in db.execute("SELECT strongs_number, meaning FROM step_lexicon_greek WHERE meaning IS NOT NULL AND meaning != ''")]
    res = p.evaluate("""async (entries) => {
        const m = await import('./js/greek-lexicon.js');
        // A stray "{" before a marker ends up after its label.
        const squash = text => text.replace(/\\s+/g, '').replace(/\\(with\\)/g, '(c)').replace(/[{}]/g, '');
        const decode = text => text.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&');
        const bad = { visible: [], lost: [], elements: 0 };
        for (const [strongs, meaning] of entries) {
            const host = document.createElement('div');
            host.appendChild(m.renderGreekLexiconMeaning(meaning));
            const text = host.textContent;
            if (/__|<date|<a |<ref|&gt;|&amp;|javascript:/.test(text) && bad.visible.length < 5) bad.visible.push(strongs);
            bad.elements += host.querySelectorAll('script, img, a, iframe, [href], [onclick], [onerror]').length;
            const source = decode(meaning.replace(/<\\/?[A-Za-z]+(?:\\s*=\\s*'[^']*'[^>]*?|\\s+[^>]*?)?\\s*\\/?>/g, '')).replace(/__/g, '').replace(/([A-Za-z])_(\\d)/g, '$1$2');
            if (squash(text) !== squash(source) && bad.lost.length < 5) bad.lost.push(strongs);
        }
        return bad;
    }""", entries)
    check(res == {'visible': [], 'lost': [], 'elements': 0},
          f"every Greek entry ({len(entries)}) renders with no markup or markers showing and no text lost ({res})")

    g2316 = p.evaluate("""async () => {
        const m = await import('./js/greek-lexicon.js');
        const host = document.createElement('div');
        host.appendChild(m.renderGreekLexiconMeaning(await (await import('./js/db.js')).getGreekLexiconEntry('G2316').then(e => e.meaning)));
        const labels = parent => [...parent.querySelectorAll(':scope > .language-lexicon-sense')].map(s => s.querySelector('.language-lexicon-sense-label').textContent);
        const second = host.querySelectorAll(':scope > .language-lexicon-sense')[1];
        return { top: labels(host), nested: labels(second.querySelector('.language-lexicon-sense-body')) };
    }""")
    check(g2316['top'] == ['1.', '2.'] and g2316['nested'][:2] == ['(a)', '(b)'], f'θεός: 1. and 2. at the top, (a) and (b) inside 2. ({g2316})')

    with_entry = next(strongs for strongs, meaning in entries if re.search(r'__\(b\)(?:(?!__).)*__\(with\)', meaning))
    labels = p.evaluate("""async (strongs) => {
        const m = await import('./js/greek-lexicon.js');
        const host = document.createElement('div');
        host.appendChild(m.renderGreekLexiconMeaning(await (await import('./js/db.js')).getGreekLexiconEntry(strongs).then(e => e.meaning)));
        return [...host.querySelectorAll('.language-lexicon-sense-label')].map(l => l.textContent);
    }""", with_entry)
    check('(c)' in labels and '(with)' not in labels, f'{with_entry}: "__(with)" after (b) reads "(c)" ({labels})')
    labels = p.evaluate("""async () => {
        const m = await import('./js/greek-lexicon.js');
        const host = document.createElement('div');
        host.appendChild(m.renderGreekLexiconMeaning(await (await import('./js/db.js')).getGreekLexiconEntry('G2106').then(e => e.meaning)));
        return [...host.querySelectorAll('.language-lexicon-sense-label')].map(l => l.textContent);
    }""")
    check(labels[-1] == '(c)', f'G2106: "(with)" after (b) and its α, β sub-points still reads "(c)" ({labels})')

    member = open_tier2(app, db, 43001001, 11)  # John 1:1 #12 θεόν, G2316
    member.locator(LEXICON_LINK).click()
    p.wait_for_selector('.language-card-lexicon .language-lexicon-sense')
    res = p.evaluate(REFERENCE_TAP_JS.replace('element.dataset.ref === osisRef', 'element.dataset.verseId === osisRef'), '40027046')
    check(res is not None and res['shownVerse'] == 40027046 and res['location'] == 'Matthew 27' and res['entryStillOpen'] is False
          and res['languageTabActive'] and p.evaluate("!!document.querySelector('.language-card-lexicon .language-lexicon-sense')"),
          f'tapping "Mat.27:46" in θεός opens Matthew 27:46 and leaves the Greek entry open ({res})')


def lexicon_loading(browser):
    """Item 4: opened on the first Lexicon tap, never at boot; exactly one download; friendly when missing."""
    run = OfflineRun(browser)
    p = run.page
    db = sqlite3.connect(f"file:{LANGUAGE_DB_PATH}?mode=ro", uri=True)
    held = []
    p.route('**/data/lexicon-hebrew.db', lambda route: held.append(route))
    run.boot()
    member = open_tier2(run.app, db, 1001001, 1)
    opened = lambda: p.evaluate('window.__emberTest.databaseSizes').count(LEXICON_DB_SIZE)
    check(opened() == 0, 'boot and tier 2 do not open the lexicon')
    member.locator(LEXICON_LINK).click()
    p.wait_for_timeout(150)
    check('Loading the Hebrew lexicon' in member.locator('.language-card-lexicon').inner_text(),
          'a first tap shows the loading line at once')
    for _ in range(2):
        member.locator(LEXICON_LINK).click()
        p.wait_for_timeout(100)
    p.wait_for_timeout(2500)  # past the background download's start
    check(len(held) == 1, f'quick taps plus the background download: one request ({len(held)})')
    for route in held:
        route.continue_()
    p.wait_for_function(LEXICON_SETTLED_JS, timeout=30_000)
    p.wait_for_selector('.language-lexicon-strongs', timeout=30_000)
    check(len(run.lexicon_requests) == 1 and opened() == 1,
          f'filled in after one download and one Database ({len(run.lexicon_requests)}, {opened()})')
    run.check_no_errors('lexicon single download')
    run.close()

    run = OfflineRun(browser)
    p = run.page
    p.route('**/data/lexicon-hebrew.db', lambda route: route.abort())
    run.boot()
    member, card = open_lexicon(run.app, db, 1001001, 1)
    check(LEXICON_UNAVAILABLE_TEXT in (card['message'] or ''), f"never downloaded and blocked: friendly message ({card['message']})")
    check(card['tier2Lines'] > 0, 'never downloaded: tiers 1–2 still work')
    p.unroute('**/data/lexicon-hebrew.db')
    member.locator(LEXICON_LINK).click()
    p.wait_for_timeout(100)
    member.locator(LEXICON_LINK).click()
    p.wait_for_selector('.language-lexicon-strongs', timeout=30_000)
    check(True, 'the next tap recovers once the file can be fetched')
    run.check_no_errors('lexicon never downloaded')
    run.close()

    run = OfflineRun(browser)
    p = run.page
    p.route('**/data/lexicon-hebrew.db', lambda route: route.abort())
    run.boot()
    run.wait_for_download(60_000)  # language.db, so the Language tab works offline
    run.ctx.set_offline(True)
    member, card = open_lexicon(run.app, db, 1001001, 1)
    check(LEXICON_UNAVAILABLE_TEXT in (card['message'] or ''), 'offline, never downloaded: friendly message')
    p.unroute('**/data/lexicon-hebrew.db')
    run.ctx.set_offline(False)
    p.wait_for_selector('.language-lexicon-strongs', timeout=30_000)
    check(True, 'coming back online fills it in without a tap')
    run.check_no_errors('lexicon offline')
    run.close()
    db.close()


def scenario_lexicon(browser):
    """Hebrew_Lexicon_Spec Item 8. The word checks share one profile; loading needs fresh ones."""
    check(passes_header_check(LEXICON_DB_PATH), 'shipped lexicon-hebrew.db passes the real header check')
    ctx = browser.new_context(viewport={'width': 1600, 'height': 1000})
    app = App(ctx.new_page())
    app.boot()
    db = sqlite3.connect(f"file:{LANGUAGE_DB_PATH}?mode=ro", uri=True)
    lexicon = sqlite3.connect(f"file:{LEXICON_DB_PATH}?mode=ro", uri=True)
    lexicon_words(app, db, lexicon)
    lexicon_rendering(app, lexicon)
    lexicon_glide(app, db)
    lexicon_glide(app, db, 43001001, 11, 'Greek (John 1:1 #12 θεόν)')
    lexicon_references(app, db)
    language_occurrences(app, db)
    greek_lexicon(app, db)
    check(app.errors == [], f'lexicon words: no console errors {app.errors[:3]}')
    ctx.close()
    db.close()
    lexicon.close()
    lexicon_loading(browser)
    return FAILURES


# ---------------------------------------------------------------- storage
INTEGRITY_JS = "window.__emberTest.databases[0].exec('PRAGMA integrity_check')[0].values[0][0]"
SEARCH_NOTES_JS = "async (word) => (await import('./js/db.js')).search(word, 1).notes.map(n => n.id)"


def storage_search_index(browser):
    """updateNote() must take a note's old words out of the index, and a database
    from before that was true gets repaired once."""
    run = OfflineRun(browser)
    p = run.page
    run.boot()
    note_id = p.evaluate("""async () => {
        const db = await import('./js/db.js');
        const noteId = db.saveNote('zzoldword kept', [{ verseStart: 1001001 }], [], null);
        db.updateNote(noteId, 'zznewword kept');
        return noteId;
    }""")
    check(p.evaluate(SEARCH_NOTES_JS, 'zzoldword') == [], 'edited note: its old word no longer finds it')
    check(p.evaluate(SEARCH_NOTES_JS, 'zznewword') == [note_id], 'edited note: its new word finds it')
    check(p.evaluate(SEARCH_NOTES_JS, 'kept') == [note_id], 'edited note: a word in both versions finds it')
    check(p.evaluate(INTEGRITY_JS) == 'ok', 'integrity_check is ok after an edit')
    p.evaluate("""async (noteId) => {
        const db = await import('./js/db.js');
        for (let i = 0; i < 20; i++) db.updateNote(noteId, `zznewword kept zzautosave${i}`);
        db.deleteNote(noteId);
    }""", note_id)
    check(p.evaluate(INTEGRITY_JS) == 'ok', 'integrity_check is ok after 20 more edits and a delete')

    # Recreate what the old statement order left behind, as an older install or backup has it
    note_id = p.evaluate("""async () => {
        const db = await import('./js/db.js');
        const core = window.__emberTest.databases[0];
        const noteId = db.saveNote('zzlegacyold kept', [{ verseStart: 1001001 }], [], null);
        core.run("UPDATE notes SET body = 'zzlegacynew kept' WHERE id = ?", [noteId]);
        core.run('DELETE FROM notes_fts WHERE rowid = ?', [noteId]);
        core.run("INSERT INTO notes_fts(rowid, body) VALUES (?, 'zzlegacynew kept')", [noteId]);
        core.run("DELETE FROM app_state WHERE key = 'notes_fts_repaired'");
        db.setState('force_a_save', '1');
        return noteId;
    }""")
    check('malformed' in p.evaluate(INTEGRITY_JS), 'old-order edit reproduces the malformed index')
    p.wait_for_timeout(500)
    run.reload()
    check(p.evaluate(INTEGRITY_JS) == 'ok', 'repair: integrity_check is ok after the next boot')
    check(p.evaluate(SEARCH_NOTES_JS, 'zzlegacyold') == [], 'repair: the old word no longer finds the note')
    check(p.evaluate(SEARCH_NOTES_JS, 'zzlegacynew') == [note_id], 'repair: the current word still finds it')
    check(p.evaluate("import('./js/db.js').then(db => db.getState('notes_fts_repaired'))") == '1', 'repair: marked done, so it only runs once')
    p.wait_for_timeout(500)
    run.reload()
    body = p.evaluate("window.__emberTest.databases[0].exec('SELECT body FROM notes')[0].values[0][0]")
    check(body == 'zzlegacynew kept', f'repair: the note text is untouched, and it persisted ({body})')
    run.check_no_errors('search index')
    run.close()


BUNDLED_STATE_JS = """() => {
    const core = window.__emberTest.databases[0];
    const column = sql => (core.exec(sql)[0]?.values ?? []).map(row => row[0]);
    return {
        plans: column("SELECT plan_id FROM plans ORDER BY plan_id"),
        templates: column("SELECT name FROM study_templates ORDER BY name"),
        listed: column("SELECT kind || ':' || key FROM bundled_installs ORDER BY 1"),
    };
}"""


def storage_bundled_installs(browser):
    """A deleted bundled plan or template stays deleted: the seeders skip anything
    on the bundled_installs list. An install from before the list fills it from
    what it still holds."""
    run = OfflineRun(browser)
    p = run.page
    run.boot()
    state = p.evaluate(BUNDLED_STATE_JS)
    check(len(state['plans']) == 3 and len(state['templates']) == 3, f'fresh install: three plans, three templates ({state})')
    check(len(state['listed']) == 6, f'fresh install: all six listed ({state["listed"]})')

    p.evaluate("""async () => {
        const db = await import('./js/db.js');
        const core = window.__emberTest.databases[0];
        db.deletePlan(db.getPlans().find(plan => plan.plan_id === 'mcheyne-1year').id);
        const templateId = core.exec("SELECT id FROM study_templates WHERE name = 'Word Study'")[0].values[0][0];
        core.run('DELETE FROM template_steps WHERE template_id = ?', [templateId]);
        core.run('DELETE FROM study_templates WHERE id = ?', [templateId]);
        db.setState('force_a_save', '1');
    }""")
    p.wait_for_timeout(500)
    run.reload()
    state = p.evaluate(BUNDLED_STATE_JS)
    check('mcheyne-1year' not in state['plans'] and len(state['plans']) == 2, f'deleted plan stays deleted after an online boot ({state["plans"]})')
    check('Word Study' not in state['templates'] and len(state['templates']) == 2, f'deleted template stays deleted ({state["templates"]})')
    check(len(state['listed']) == 6, 'both are still listed')

    # An install from before the list: it fills from the two plans and two templates still present,
    # and the deleted ones, unknown to it, come back this once.
    p.evaluate("""async () => {
        const db = await import('./js/db.js');
        window.__emberTest.databases[0].run('DROP TABLE bundled_installs');
        db.setState('force_a_save', '1');
    }""")
    p.wait_for_timeout(500)
    run.reload()
    state = p.evaluate(BUNDLED_STATE_JS)
    check(len(state['plans']) == 3 and len(state['templates']) == 3 and len(state['listed']) == 6,
          f'pre-list install: filled from what it holds, the missing ones return once ({state})')
    run.check_no_errors('bundled installs')
    run.close()


# Counts persist() calls, and lets a run pretend the browser has granted persistence.
PERSIST_HOOK_JS = """
window.__persistCalls = 0;
StorageManager.prototype.persist = async function () { window.__persistCalls++; return false; };
if (localStorage.getItem('test.persisted') === 'yes') StorageManager.prototype.persisted = async () => true;
"""


def storage_persist(browser):
    run = OfflineRun(browser)
    run.ctx.add_init_script(PERSIST_HOOK_JS)
    p = run.new_page()
    calls = lambda: p.evaluate('window.__persistCalls')
    add_note = "import('./js/db.js').then(db => { db.saveNote('a note', [{ verseStart: 1001001 }], [], null); })"
    run.boot()
    p.wait_for_timeout(300)
    check(calls() == 0, 'persist: not requested at first boot, with no notes yet')
    p.evaluate(add_note)
    p.wait_for_timeout(200)
    check(calls() == 1, 'persist: requested when the first note is saved')
    p.evaluate(add_note)
    p.wait_for_timeout(200)
    check(calls() == 1, 'persist: a second note does not ask again')
    run.reload()
    p.wait_for_timeout(300)
    check(calls() == 0, 'persist: a reload inside 30 days does not ask again')
    p.evaluate("localStorage.setItem('ember.persist_requested_at', String(Date.now() - 31 * 24 * 60 * 60 * 1000))")
    run.reload()
    p.wait_for_timeout(300)
    check(calls() == 1, 'persist: asks again at boot after 30 days')

    p.click('#global-settings-btn')
    note = '#global-settings-popover .settings-storage-note'
    p.wait_for_timeout(100)
    check('may clear' in p.locator(note).inner_text(), f'Backup & Restore line when not persisted ({p.locator(note).inner_text()})')
    p.keyboard.press('Escape')

    p.evaluate("localStorage.setItem('test.persisted', 'yes'); localStorage.removeItem('ember.persist_requested_at')")
    run.reload()
    p.wait_for_timeout(300)
    check(calls() == 0, 'persist: never asks once already persisted')
    p.click('#global-settings-btn')
    p.wait_for_timeout(100)
    check('has agreed' in p.locator(note).inner_text(), f'Backup & Restore line when persisted ({p.locator(note).inner_text()})')
    run.check_no_errors('persist')
    run.close()


def storage_worker_hands_back(browser):
    """The worker returns every buffer, including saves replaced while waiting in its
    queue: left in its heap, these piled up to 1.2 GB at 40 years of data. Peak memory
    itself is measured by tests/stress.py. The burst also checks the newest save lands
    last, though ordering is guaranteed by the queue's structure, not by this test."""
    run = OfflineRun(browser)
    run.ctx.add_init_script("""
        window.__returned = [];
        const RealWorker = window.Worker;
        window.Worker = function (url, options) {
            const worker = new RealWorker(url, options);
            worker.addEventListener('message', (e) => window.__returned.push(e.data.length));
            return worker;
        };
    """)
    p = run.new_page()
    run.boot()
    p.wait_for_timeout(1000)
    p.evaluate("window.__returned.length = 0; import('./js/db.js').then(db => { for (let i = 0; i < 10; i++) db.setState('worker_probe', String(i)); })")
    p.wait_for_function('window.__returned.length >= 10', timeout=60_000)
    p.wait_for_timeout(500)
    sizes = p.evaluate('window.__returned')
    check(len(sizes) == 10 and all(size > 20_000_000 for size in sizes), f'worker hands back every buffer, written or replaced while waiting, whole ({len(sizes)} returned)')
    run.reload()
    check(p.evaluate("import('./js/db.js').then(db => db.getState('worker_probe'))") == '9', 'the last of 10 rapid writes persisted')
    run.check_no_errors('worker')
    run.close()


def storage_restore_after_saves(browser):
    """Restore writes core.db outside the worker's queue, so it waits for the worker to
    finish, and holds off saves until the reload: none may land over the restored file."""
    run = OfflineRun(browser)
    p = run.page
    run.boot()
    p.wait_for_timeout(1000)
    p.evaluate("import('./js/db.js').then(db => db.setState('restore_probe', 'restored'))")
    p.wait_for_timeout(3000)
    p.evaluate("""async () => {
        const root = await navigator.storage.getDirectory();
        window.__backup = new Uint8Array(await (await (await root.getFileHandle('core.db')).getFile()).arrayBuffer());
    }""")
    p.evaluate("""async () => {
        const db = await import('./js/db.js');
        for (let i = 0; i < 5; i++) db.setState('restore_probe', 'live ' + i);
        const restoring = db.restoreCoreDb(window.__backup);
        db.setState('restore_probe', 'during');
        await restoring;
        db.setState('restore_probe', 'after');
    }""")
    p.wait_for_timeout(3000)
    run.reload()
    value = p.evaluate("import('./js/db.js').then(db => db.getState('restore_probe'))")
    check(value == 'restored', f'restore over saves still being written: the restored file survives ({value!r})')
    run.check_no_errors('restore after saves')
    run.close()


def storage_core_db_files(browser):
    """An empty core.db is a first run that never finished saving, and starts over. A
    damaged one with anything in it must fail visibly and stay on disk: it may hold
    notes that could still be recovered."""
    core_size = """async () => {
        const root = await navigator.storage.getDirectory();
        return (await (await root.getFileHandle('core.db')).getFile()).size;
    }"""
    write_core = """async (length) => {
        const root = await navigator.storage.getDirectory();
        const handle = await root.getFileHandle('core.db');
        const kept = (await (await handle.getFile()).arrayBuffer()).slice(0, length);
        const writable = await handle.createWritable();
        await writable.write(kept);
        await writable.close();
    }"""
    run = OfflineRun(browser)
    p = run.page
    run.boot()
    p.wait_for_timeout(1000)
    p.evaluate(write_core, 0)
    check(p.evaluate(core_size) == 0, 'core.db emptied, as a tab closed during the first save would leave it')
    run.reload()
    p.wait_for_timeout(1000)
    books = p.evaluate("import('./js/db.js').then(db => db.getBooks().length)")
    check(books == 66, f'empty core.db: the app starts as a first run ({books} books)')
    check(p.evaluate(core_size) > 20_000_000, f'empty core.db: replaced by a whole one ({p.evaluate(core_size)} bytes)')
    run.check_no_errors('empty core.db')

    p.evaluate(write_core, 1_000_000)
    p.reload()
    p.wait_for_function("document.getElementById('loading').textContent.startsWith('Failed to load')", timeout=30_000)
    p.wait_for_timeout(500)
    check(p.evaluate(core_size) == 1_000_000, f'damaged core.db: not replaced, left on disk ({p.evaluate(core_size)} bytes)')
    run.close()


def random_anchors(rng, verses_by_chapter, count):
    """Every shape of anchor, weighted toward the sizes around LONG_ANCHOR_SPAN, where
    anchorsOverlapping() switches between its two searches."""
    chapters = sorted(verses_by_chapter)
    anchors = []
    for _ in range(count):
        chapter = rng.choice(chapters)
        start = rng.choice(verses_by_chapter[chapter])
        shape = rng.randrange(6)
        if shape == 0:
            anchors.append((start, None))
        elif shape == 1:
            anchors.append((start, start + rng.randint(1, 30)))     # within a chapter
        elif shape == 2:
            anchors.append((start, start + rng.choice((4999, 5000, 5001)))) # right at the limit
        elif shape == 3:
            anchors.append((start, start + rng.randint(1000, 40_000))) # several chapters
        elif shape == 4:
            anchors.append((start, start + rng.randint(1_000_000, 3_000_000))) # across books
        else:
            anchors.append((rng.choice(verses_by_chapter[chapters[0]]), 66022021)) # nearly everything
    return anchors


def storage_anchor_lookups(browser):
    """anchorsOverlapping() against the plain overlap test it stands in for. A wrong
    answer here silently hides notes, so random anchors of every shape are compared on
    both the verse and chapter lookups, at the edges of each anchor as well as inside."""
    rng = random.Random(1611)
    kjv = sqlite3.connect(f"file:{os.path.join(ROOT, 'data', 'translations', 'kjv.db')}?mode=ro", uri=True)
    verses_by_chapter = {}
    for book, chapter, verse in kjv.execute('SELECT book, chapter, verse FROM verses WHERE verse > 0'):
        verses_by_chapter.setdefault(book * 1000 + chapter, []).append(book * 1_000_000 + chapter * 1000 + verse)
    kjv.close()
    anchors = random_anchors(rng, verses_by_chapter, 400)
    probes = sorted({edge + delta for pair in anchors for edge in pair if edge for delta in (-1, 0, 1)})
    verse_ids = rng.sample(probes, 500) + [rng.choice(ids) for ids in rng.sample(list(verses_by_chapter.values()), 100)]
    chapter_keys = rng.sample(sorted(verses_by_chapter), 150)

    run = OfflineRun(browser)
    p = run.page
    run.boot()
    res = p.evaluate("""async ([anchors, verseIds, chapterKeys]) => {
        const db = await import('./js/db.js');
        const core = window.__emberTest.databases[0];
        const noteIds = [];
        for (let i = 0; i < 80; i++) {
            core.run("INSERT INTO notes (body) VALUES ('anchor probe')");
            noteIds.push(core.exec('SELECT last_insert_rowid()')[0].values[0][0]);
        }
        anchors.forEach(([start, end], i) => core.run(
            'INSERT INTO note_anchors (note_id, verse_start, verse_end) VALUES (?, ?, ?)', [noteIds[i % noteIds.length], start, end]));
        core.run("INSERT INTO tags (name) VALUES ('anchor-probe')");
        const tagId = core.exec('SELECT last_insert_rowid()')[0].values[0][0];
        core.run('INSERT INTO tag_assignments (tag_id, note_id) VALUES (?, ?)', [tagId, noteIds[0]]);

        const plain = (rangeStart, rangeEnd) => {
            const rows = core.exec(
                `SELECT note_id, verse_start, COALESCE(verse_end, verse_start) FROM note_anchors
                 WHERE verse_start <= ${rangeEnd} AND COALESCE(verse_end, verse_start) >= ${rangeStart}`);
            return rows.length ? rows[0].values : [];
        };
        const wrong = { verses: [], chapters: [], tags: [] };
        let hits = 0;
        for (const verseId of verseIds) {
            const expected = [...new Set(plain(verseId, verseId).map(row => row[0]))].sort((a, b) => a - b);
            const actual = db.getNotesForVerse(verseId).map(note => note.id).sort((a, b) => a - b);
            hits += expected.length;
            if (JSON.stringify(expected) !== JSON.stringify(actual)) wrong.verses.push(verseId);
            const expectTag = expected.includes(noteIds[0]);
            if (db.getUserTagsForVerse(verseId).includes('anchor-probe') !== expectTag) wrong.tags.push(verseId);
        }
        for (const key of chapterKeys) {
            const book = Math.floor(key / 1000), chapter = key % 1000;
            const start = key * 1000, end = key * 1000 + 999;
            const expected = new Map();
            for (const [noteId, from, to] of plain(start, end)) {
                for (let verse = Math.max(from, start); verse <= Math.min(to, end); verse++) {
                    if (!expected.has(verse)) expected.set(verse, new Set());
                    expected.get(verse).add(noteId);
                }
            }
            const actual = db.getNoteCountsForChapter(book, chapter);
            const same = actual.size === expected.size && [...expected].every(([verse, ids]) => actual.get(verse) === ids.size);
            if (!same) wrong.chapters.push(key);
        }
        return { wrong, hits };
    }""", [anchors, verse_ids, chapter_keys])
    wrong = res['wrong']
    check(res['hits'] > 1000, f"anchor lookups: the comparison found real overlaps to check ({res['hits']})")
    check(wrong['verses'] == [], f"getNotesForVerse matches a plain scan on {len(verse_ids)} verses {wrong['verses'][:5]}")
    check(wrong['tags'] == [], f"getUserTagsForVerse matches a plain scan on those verses {wrong['tags'][:5]}")
    check(wrong['chapters'] == [], f"getNoteCountsForChapter matches a plain scan on {len(chapter_keys)} chapters {wrong['chapters'][:5]}")
    run.check_no_errors('anchor lookups')
    run.close()


def storage_restore_bundled_plans(browser):
    """Deleted bundled plans stay deleted until the Plans tab restores them, fresh."""
    run = OfflineRun(browser)
    p = run.page
    run.boot()
    run.worker_ready()
    plan_ids = lambda: p.evaluate(BUNDLED_STATE_JS)['plans']
    button = '#plans-list .plans-restore-bundled'
    p.click('#reference-tabs [data-tab="plans"]')
    check(p.locator(button).count() == 0, 'restore plans: no button while all three are installed')

    p.evaluate("""async () => {
        const db = await import('./js/db.js');
        for (const plan of db.getPlans()) {
            if (plan.plan_id !== 'bible-in-a-year-canonical') db.deletePlan(plan.id);
        }
    }""")
    p.click('#reference-tabs [data-tab="plans"]')
    check(p.inner_text(button) == 'Restore 2 bundled plans', f'restore plans: offered for the two deleted ({p.inner_text(button)!r})')

    run.ctx.set_offline(True)
    p.evaluate("Object.defineProperty(navigator, 'onLine', { configurable: true, get: () => false })")
    p.click(button)
    p.wait_for_selector('#plans-list .plans-restore-message')
    check('offline' in p.inner_text('#plans-list .plans-restore-message') and plan_ids() == ['bible-in-a-year-canonical'],
          'restore plans offline: says why, restores nothing')
    p.evaluate("delete navigator.onLine")
    run.ctx.set_offline(False)

    p.click(button)
    p.wait_for_function("!document.querySelector('#plans-list .plans-restore-bundled')")
    check(len(plan_ids()) == 3, f'restore plans: all three installed ({plan_ids()})')
    statuses = p.evaluate("import('./js/db.js').then(db => db.getPlans().map(plan => plan.status))")
    check(statuses == ['not_started'] * 3, f'restore plans: restored ones start fresh ({statuses})')
    check(p.locator('#plans-list .plan-card').count() == 3, 'restore plans: the list shows three cards')

    requests = []
    p.on('request', lambda r: requests.append(r.url) if '/data/plans/' in r.url else None)
    p.wait_for_timeout(500)
    run.reload()
    check(len(plan_ids()) == 3 and len(p.evaluate(BUNDLED_STATE_JS)['listed']) == 6, 'restore plans: kept after reload, all still listed')
    check(requests == [], f'every bundled plan listed: no plan file fetched at boot ({requests})')
    run.check_no_errors('restore bundled plans')
    run.close()


def scenario_storage(browser):
    storage_search_index(browser)
    storage_bundled_installs(browser)
    storage_restore_bundled_plans(browser)
    storage_anchor_lookups(browser)
    storage_worker_hands_back(browser)
    storage_restore_after_saves(browser)
    storage_core_db_files(browser)
    storage_persist(browser)
    return FAILURES


# ---------------------------------------------------------------- export
HOSTILE_BODY = '<script>window.__exportRan = 1</script> <img src=x onerror="window.__exportRan = 2"> Tom & Jerry\nsecond line'


def read_download(p, click):
    with p.expect_download() as download_info:
        click()
    download = download_info.value
    with open(download.path(), encoding='utf-8') as f:
        return download.suggested_filename, f.read()


def parse_export(p, html):
    """The exported page, parsed by the browser without running it."""
    return p.evaluate("""(html) => {
        const doc = new DOMParser().parseFromString(html, 'text/html');
        const text = el => el.textContent.replace(/\\s+/g, ' ').trim();
        return {
            scripts: doc.querySelectorAll('script').length,
            images: doc.querySelectorAll('img').length,
            handlers: [...doc.querySelectorAll('*')].flatMap(e => [...e.attributes].map(a => a.name)).filter(n => n.startsWith('on')),
            external: [...doc.querySelectorAll('[src], link[href]')].length,
            charset: doc.querySelector('meta[charset]')?.getAttribute('charset'),
            meta: text(doc.querySelector('.meta')),
            title: text(doc.querySelector('h1')),
            studies: [...doc.querySelectorAll('section > h2')].map(text),
            contents: [...doc.querySelectorAll('nav a')].map(a => a.getAttribute('href')),
            notes: [...doc.querySelectorAll('.note')].map(note => ({
                references: [...note.querySelectorAll('.reference')].map(text),
                quotes: [...note.querySelectorAll('blockquote')].map(q => [...q.querySelectorAll('p')].map(text)),
                notQuoted: [...note.querySelectorAll('.not-quoted')].map(text),
                body: note.querySelector('.body')?.textContent ?? null,
                tags: note.querySelector('.tags') ? text(note.querySelector('.tags')) : null,
            })),
        };
    }""", html)


def scenario_export(app):
    """Readable export: one study from its view, all studies from Backup & Restore."""
    p = app.page
    studies = p.evaluate(f"""async () => {{
        const db = await import('./js/db.js');
        const first = db.createStudy('Creation & <Light>');
        db.saveNote({HOSTILE_BODY!r}, [{{ verseStart: 1001001 }}], ['faith', 'beginnings'], first);
        db.saveNote('across a chapter break', [{{ verseStart: 1001031, verseEnd: 1002002 }}], [], first);
        db.saveNote('the first three chapters', [{{ verseStart: 1001001, verseEnd: 1003024 }}], [], first);
        db.saveNote('to be typed into', [], [], first);
        const second = db.createStudy('Second study');
        db.saveNote('only in the full export', [{{ verseStart: 43001001 }}], [], second);
        db.saveNote('a note outside any study', [], [], null);
        return {{ first, second }};
    }}""")
    p.evaluate(f"import('./js/panels.js').then(panels => panels.openStudy({studies['first']}, 'Creation'))")
    p.wait_for_selector('.study-export-btn')

    # Typed just now, still waiting on its 800 ms autosave
    last_body = '#notes-active-view .note-block:last-of-type .note-block-body'
    p.click(last_body); p.keyboard.press('Control+End'); p.keyboard.type(' plus fresh typing')
    filename, html = read_download(p, lambda: p.click('.study-export-btn'))
    page = parse_export(p, html)
    check(re.fullmatch(r'ember-study-Creation-&-Light-\d{4}-\d\d-\d\d\.html', filename) is not None,
          f'one study: file named for the study, unsafe characters dropped ({filename})')
    check(page['title'] == 'Creation & <Light>' and page['studies'] == [] and page['contents'] == [] and len(page['notes']) == 4
          and not any(note['body'] == 'a note outside any study' for note in page['notes']),
          f"one study: titled by it, only its notes, no contents list ({page['title']}, {page['studies']}, {len(page['notes'])})")
    check(page['charset'] == 'utf-8' and page['scripts'] == 0 and page['images'] == 0 and page['handlers'] == [] and page['external'] == 0,
          f"one study: self-contained, no script, no handlers ({page['scripts']}, {page['images']}, {page['handlers']}, {page['external']})")
    check('King James Version (KJV)' in page['meta'], f"names the translation once in the header ({page['meta']})")
    hostile, across, long, typed = page['notes']
    check(hostile['body'] == HOSTILE_BODY, f"note text is kept as text, markup and line break included ({hostile['body']!r})")
    check(p.evaluate('window.__exportRan ?? null') is None, 'nothing in the note ran')
    check(hostile['references'] == ['Genesis 1:1 (KJV)'] and hostile['quotes'][0][0].startswith('1 In the beginning God created the heaven'),
          f"Gen 1:1 quoted in KJV ({hostile['quotes']})")
    check(hostile['tags'] == 'Tags: faith, beginnings', f"tags listed ({hostile['tags']})")
    check(across['references'] == ['Genesis 1:31–2:2 (KJV)'] and len(across['quotes'][0]) == 2
          and across['quotes'][0][0].startswith('31 ') and across['quotes'][0][1].startswith('1 ') and '2 And on the seventh day' in across['quotes'][0][1],
          f"a cross-chapter anchor quotes both chapters ({across['quotes']})")
    check(long['quotes'] == [] and long['notQuoted'] == ['80 verses, not quoted.'], f"a long anchor is named, not quoted ({long['notQuoted']})")
    check(typed['body'] == 'to be typed into plus fresh typing', f"text typed just before exporting is in the file ({typed['body']!r})")
    button = p.evaluate("(() => { const b = document.querySelector('.study-export-btn'); return [b.textContent, b.disabled]; })()")
    check(button == ['Export', False], f'the button is back to "Export" once the file is made ({button})')

    # Everything, after switching the reader to ASV
    p.click('#reader-pane-a .pane-book-btn')
    p.click('.translation-btn:has-text("ASV")')
    p.keyboard.press('Escape')
    p.click('#global-settings-btn')
    filename, html = read_download(p, lambda: p.click('#global-settings-popover .settings-action-btn:has-text("Export Readable Copy")'))
    p.keyboard.press('Escape')
    page = parse_export(p, html)
    check(re.fullmatch(r'ember-studies-\d{4}-\d\d-\d\d\.html', filename) is not None, f'all studies: file name ({filename})')
    p.click('#notes-tabs [data-study-id="all"]')
    listed = p.evaluate("[...document.querySelectorAll('.study-list-item .study-list-name')].map(e => e.textContent)")
    check(page['studies'][:-1] == listed and sorted(listed) == ['Creation & <Light>', 'Second study'] and len(page['contents']) == 3,
          f"all studies, in the All Studies list's order, with a contents list ({page['studies']}, {listed})")
    loose = [note['body'] for note in page['notes'] if note['body'] == 'a note outside any study']
    check(page['studies'][-1] == 'Notes not in a study' and loose == ['a note outside any study'],
          f"a note outside any study ends the full export in its own section ({page['studies']})")
    check('American Standard Version (ASV)' in page['meta'], f"the reader's translation, now ASV ({page['meta']})")
    hostile = next(note for note in page['notes'] if note['body'] == HOSTILE_BODY)
    check(hostile['references'] == ['Genesis 1:1 (ASV)'] and 'heavens' in hostile['quotes'][0][0],
          f"Gen 1:1 quoted in ASV ({hostile['quotes'][0]})")

    # Export Backup also writes typing still waiting on its autosave
    p.evaluate(f"import('./js/panels.js').then(panels => panels.openStudy({studies['first']}, 'Creation'))")
    p.wait_for_selector('.study-export-btn')
    p.click(last_body); p.keyboard.press('Control+End'); p.keyboard.type(' and a backup')
    p.click('#global-settings-btn')
    with p.expect_download() as download_info:
        p.click('#global-settings-popover .settings-action-btn:has-text("Export Backup")')
    p.keyboard.press('Escape')
    backup = sqlite3.connect(download_info.value.path())
    bodies = [row[0] for row in backup.execute("SELECT body FROM notes WHERE body LIKE 'to be typed into%'")]
    backup.close()
    check(bodies == ['to be typed into plus fresh typing and a backup'], f'Export Backup includes text typed just before it ({bodies})')
    return FAILURES


# ---------------------------------------------------------------- boots
WARM_BOOTS = 5


def scenario_boots(browser):
    """Warm boots to "app live", with the service worker in play as for a real user.
    Reports rather than judges, since the numbers belong to this machine. To compare
    with an older commit, `git archive` it into a scratch directory, symlink data/ into
    that, and alternate runs with this one: a single run is too noisy to compare."""
    ctx = browser.new_context(viewport={'width': 1600, 'height': 1000})
    page = ctx.new_page()
    App(page).boot(SW_URL)
    page.wait_for_timeout(1500)
    page.close()
    samples = []
    for _ in range(WARM_BOOTS):
        page = ctx.new_page()
        App(page).boot(SW_URL)
        samples.append(page.evaluate('performance.now()'))
        page.close()
    ctx.close()
    print(f"  warm boots ms {[round(s) for s in samples]}, median {round(statistics.median(samples))}")
    return FAILURES


# ---------------------------------------------------------------- reader and panel controls

def reload_app(app):
    app.page.reload()
    app.page.wait_for_selector('#loading.hidden', state='attached', timeout=60_000)
    app.page.wait_for_selector('#reader-pane-a .verse', timeout=30_000)


def top_verse_offset(p, pane='a'):
    """The verse at the top of a pane and how far below the pane's top it starts."""
    return p.evaluate("""pane => {
        const content = document.querySelector(`#reader-pane-${pane} .pane-content`);
        const top = content.getBoundingClientRect().top;
        for (const verse of content.querySelectorAll('.verse')) {
            const rect = verse.getBoundingClientRect();
            if (rect.bottom > top) return [Number(verse.dataset.verseId), Math.round(rect.top - top)];
        }
        return null;
    }""", pane)


def verse_offset(p, verse_id, pane='a'):
    return p.evaluate("""([pane, id]) => {
        const content = document.querySelector(`#reader-pane-${pane} .pane-content`);
        const verse = content.querySelector(`.verse[data-verse-id="${id}"]`);
        return Math.round(verse.getBoundingClientRect().top - content.getBoundingClientRect().top);
    }""", [pane, verse_id])


def scenario_controls(browser):
    ctx = browser.new_context(viewport={'width': 1280, 'height': 800})
    app = App(ctx.new_page())
    app.boot()
    p = app.page
    state = lambda key: p.evaluate(f"import('./js/db.js').then(db => db.getState('{key}'))")

    # Side by side by default, and the choice is saved.
    check(p.evaluate("document.getElementById('study-panels').classList.contains('side-by-side')"), 'layout: side by side by default')
    widths = p.evaluate("['notes-panel', 'reference-panel'].map(id => document.getElementById(id).getBoundingClientRect())"
                        ".map(r => [Math.round(r.left), Math.round(r.top)])")
    check(widths[0][0] < widths[1][0] and widths[0][1] == widths[1][1], f'layout: notes to the left of reference ({widths})')
    # A 1280px screen leaves each study panel ~320px: tabs wrap onto more rows
    # (never more than three, never scrolled or clipped), with ? and ⚙ in view.
    tabs_layout = """sel => {
        const nav = document.querySelector(sel);
        const box = nav.getBoundingClientRect();
        const header = nav.closest('.panel-header').getBoundingClientRect();
        const kids = [...nav.children];
        return {
            rows: new Set(kids.map(k => Math.round(k.getBoundingClientRect().top))).size,
            hidden: kids.filter(k => { const r = k.getBoundingClientRect();
                return r.right > box.right + 1 || r.bottom > box.bottom + 1 || r.width < 20; }).length,
            scrolls: nav.scrollHeight > nav.clientHeight + 1,
            actionsOut: [...nav.closest('.panel-header').querySelectorAll('.panel-header-actions button')]
                .filter(b => b.getBoundingClientRect().right > header.right + 1).length,
            height: Math.round(header.height),
        };
    }"""
    ref = p.evaluate(tabs_layout, '#reference-tabs')
    check(ref['rows'] in (2, 3) and ref['hidden'] == 0 and not ref['scrolls'] and ref['actionsOut'] == 0,
          f'layout: reference tabs wrap at 1280px, all in view ({ref})')
    p.set_viewport_size({'width': 1920, 'height': 800})
    p.wait_for_timeout(100)
    ref = p.evaluate(tabs_layout, '#reference-tabs')
    check(ref['rows'] == 1 and ref['height'] == 44, f'layout: one 44px row at 1920px ({ref})')
    p.set_viewport_size({'width': 1280, 'height': 800})
    p.wait_for_timeout(100)
    for count, rows in ((4, None), (8, 3)):
        p.evaluate(f"""import('./js/panels.js').then(m => {{
            for (let i = document.querySelectorAll('#notes-tabs .notes-tab').length; i <= {count}; i++)
                m.openStudy('t' + i, 'Study number ' + i); }})""")
        p.wait_for_timeout(150)
        notes = p.evaluate(tabs_layout, '#notes-tabs')
        ok = notes['hidden'] == 0 and not notes['scrolls'] and notes['actionsOut'] == 0 and notes['rows'] <= 3
        if rows: ok = ok and notes['rows'] == rows
        check(ok, f'layout: {count} open studies wrap, at most three rows, all in view ({notes})')
    if os.environ.get('EMBER_SCREENSHOTS'):
        p.screenshot(path=os.path.join(os.environ['EMBER_SCREENSHOTS'], 'controls-1280-tabs.png'))
    basis = p.evaluate("document.getElementById('notes-tabs').style.getPropertyValue('--notes-tab-basis')")
    check(basis != '120px', f'layout: with three rows full, study tabs narrow instead of adding a row ({basis})')
    p.evaluate("""import('./js/panels.js').then(m => {
        for (let i = 9; i <= 16; i++) m.openStudy('t' + i, 'Study number ' + i); })""")
    p.wait_for_timeout(150)
    notes = p.evaluate(tabs_layout, '#notes-tabs')
    check(notes['scrolls'] and notes['height'] == 116, f'layout: past what three rows hold, the header stays three rows high and scrolls ({notes})')
    p.evaluate("import('./js/panels.js').then(m => { for (let i = 1; i <= 16; i++) m.closeStudy('t' + i); })")
    p.wait_for_timeout(150)
    notes = p.evaluate(tabs_layout, '#notes-tabs')
    check(notes['rows'] == 1, f'layout: closing them returns to one row ({notes})')
    p.click('#layout-toggle-btn')
    check(not p.evaluate("document.getElementById('study-panels').classList.contains('side-by-side')"), 'layout: toggle stacks notes above reference')
    check(state('study_panel_layout') == 'stacked', 'layout: stacked saved in app_state')
    p.wait_for_timeout(500)
    reload_app(app)
    check(not p.evaluate("document.getElementById('study-panels').classList.contains('side-by-side')"), 'layout: stacked kept across a reload')
    p.click('#layout-toggle-btn')
    check(state('study_panel_layout') == 'side-by-side', 'layout: side by side saved again')

    # Keep is the default reference tab; the open tab comes back after a reload.
    active_setting = "document.querySelector('#reference-settings-popover .tab-toggle-btn.active').dataset.tab"
    active_tab = "document.querySelector('#reference-tabs .tab-btn.active').dataset.tab"
    check(p.evaluate(active_setting) == 'keep', 'reference: Keep is the default tab setting')
    p.click('#reference-tabs [data-tab="tags"]')
    app.select_verse(1001003)
    check(p.evaluate(active_tab) == 'tags', 'reference: selecting a verse keeps the open tab')
    p.wait_for_timeout(300)
    reload_app(app)
    check(p.evaluate(active_tab) == 'tags', 'reference: the last open tab is open after a reload')
    check(p.evaluate("!document.getElementById('tags-tab').classList.contains('hidden')"), 'reference: and its content is shown')
    p.click('#reference-tabs [data-tab="plans"]')
    p.wait_for_timeout(300)
    reload_app(app)
    check(p.evaluate(active_tab) == 'plans' and p.evaluate("document.querySelectorAll('#plans-tab .plan-card').length") == 3,
          'reference: Plans comes back with its plans listed')
    p.click('#reference-tabs [data-tab="language"]')
    p.wait_for_timeout(300)
    reload_app(app)
    check(p.evaluate(active_tab) == 'language', 'reference: Language comes back')
    check(p.evaluate("!document.getElementById('language-tab').classList.contains('hidden')"), 'reference: and its panel is shown')
    p.click('#reference-tabs [data-tab="tags"]')
    p.click('#reference-panel .panel-settings-btn')
    p.click('#reference-settings-popover [data-tab="info"]')
    app.select_verse(1001004)
    check(p.evaluate(active_tab) == 'info', 'reference: a chosen default tab still opens on selection')
    p.evaluate("document.getElementById('ref-tab-reset').click()")  # the popover closed on the verse click
    check(p.evaluate(active_setting) == 'keep', 'reference: Reset returns to Keep')

    # Nav row reads "KJV Genesis 1 ‹ ›", and the one button opens the picker.
    nav = p.evaluate("document.querySelector('#reader-pane-a .pane-nav').innerText.replace(/\\s+/g, ' ').trim()")
    check(nav == 'KJV Genesis 1 ‹ ›', f'nav: one row "{nav}"')
    p.click('#reader-pane-a .pane-book-btn')
    check(app.visible('#book-overlay'), 'nav: the button opens the book/chapter/translation picker')
    p.click('.translation-btn:has-text("WEB")')
    p.keyboard.press('Escape')
    check(p.evaluate("document.querySelector('#reader-pane-a .pane-book-btn').textContent") == 'WEB Genesis 1', 'nav: translation shown in the button')
    p.click('#split-toggle-btn')
    app.navigate(52, 5)  # 1 Thessalonians, the longest name, in pane A of a split reader
    fits = p.evaluate("(() => { const nav = document.querySelector('#reader-pane-a .pane-nav').getBoundingClientRect();"
                      " const next = document.querySelector('#reader-pane-a .pane-next').getBoundingClientRect();"
                      " return next.right <= nav.right; })()")
    check(fits, 'nav: "WEB 1 Thessalonians 5 ‹ ›" fits a split pane')
    p.click('#split-toggle-btn')

    # One verse per line, both panes, saved; the top verse stays put.
    display = "getComputedStyle(document.querySelector('#reader-pane-a .verse:not(.verse-title)')).display"
    check(p.evaluate(display) == 'inline', 'verse per line: off by default')
    app.navigate(19, 119)
    # The top verse keeps its place; one that starts above the pane's top edge
    # (an inline verse running over several lines) is brought to the top.
    p.evaluate("document.querySelector('#reader-pane-a .pane-content').scrollTop = 2000")
    anchor, offset = top_verse_offset(p)
    p.click('#verse-lines-btn')
    after = verse_offset(p, anchor)
    check(p.evaluate(display) == 'block', 'verse per line: verses are blocks')
    check(p.evaluate("document.getElementById('verse-lines-btn').getAttribute('aria-pressed')") == 'true', 'verse per line: button pressed')
    check(abs(after - max(0, offset)) <= 1, f'verse per line: Psalm 119 top verse stays at the top ({anchor} {offset} → {after})')
    p.evaluate("document.querySelector('#reader-pane-a .pane-content').scrollTop += 13")
    anchor, offset = top_verse_offset(p)
    p.click('#verse-lines-btn')
    after = verse_offset(p, anchor)
    check(abs(after - max(0, offset)) <= 1, f'verse per line: and back again ({anchor} {offset} → {after})')
    p.click('#verse-lines-btn')
    p.click('#split-toggle-btn')
    check(p.evaluate("getComputedStyle(document.querySelector('#reader-pane-b .verse:not(.verse-title)')).display") == 'block', 'verse per line: the second pane follows')
    p.click('#split-toggle-btn')
    p.click('#reader-pane-a .pane-book-btn')
    p.click('.translation-btn:has-text("KJV")')
    p.keyboard.press('Escape')
    app.navigate(19, 3)  # a titled Psalm (KJV; its title fills in once language.db is here)
    p.wait_for_selector('#reader-pane-a .verse-title .verse-text:not(:empty)', timeout=180_000)
    title = p.evaluate("(() => { const t = document.querySelector('#reader-pane-a .verse-title');"
                       " return t ? [getComputedStyle(t).display, getComputedStyle(t.querySelector('.verse-text')).fontStyle] : null; })()")
    check(title == ['block', 'italic'], f'verse per line: Psalm 3 title row ({title})')
    lines = p.evaluate("[...document.querySelectorAll('#reader-pane-a .verse:not(.verse-title)')].slice(0, 3)"
                       ".map(v => Math.round(v.getBoundingClientRect().left))")
    check(len(set(lines)) == 1, f'verse per line: each verse starts its own line ({lines})')
    app.navigate(19, 119)
    p.evaluate("document.querySelector('#reader-pane-a .pane-content').scrollTop = 2400")
    p.wait_for_timeout(400)  # past the 200 ms scroll save
    anchor, offset = top_verse_offset(p)
    reload_app(app)
    p.wait_for_timeout(300)
    check(p.evaluate(display) == 'block', 'verse per line: kept across a reload')
    after = top_verse_offset(p)
    check(after == [anchor, offset], f'verse per line: a reload opens at the same verse ({[anchor, offset]} → {after})')
    shots = os.environ.get('EMBER_SCREENSHOTS')  # a directory: saves the layout to look at
    if shots:
        p.screenshot(path=os.path.join(shots, 'controls-1280.png'))
        p.click('#split-toggle-btn'); p.wait_for_timeout(300)
        p.screenshot(path=os.path.join(shots, 'controls-1280-split.png'))
        p.click('#split-toggle-btn')
        app.navigate(1, 1)
        app.select_verse(1001001)
        p.click('#reference-tabs [data-tab="language"]')
        p.wait_for_selector('.language-word-row', timeout=120_000)
        p.click('.language-word-row >> nth=1')
        p.wait_for_selector('.language-word-card')
        p.click('.language-card-more-btn')
        p.wait_for_selector('.language-card-tier2')
        lexicon = p.query_selector('.language-card-lexicon-btn')
        if lexicon:
            lexicon.click(); p.wait_for_selector('.language-card-lexicon', timeout=60_000)
        p.wait_for_timeout(500)
        p.screenshot(path=os.path.join(shots, 'controls-1280-language.png'))
    p.click('#verse-lines-btn')
    for e in app.errors:
        print('  ERROR ' + e)
    FAILURES.extend(app.errors)
    ctx.close()

    # Phones: the notice shows, "Continue anyway" closes it and is remembered.
    phone = browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    page = phone.new_page()
    page.goto(URL)
    check(page.evaluate("matchMedia('(pointer: coarse)').matches"), 'phone: the emulated pointer is coarse')
    page.wait_for_selector('#mobile-overlay:not(.hidden)', timeout=10_000)
    check(page.evaluate("Number(getComputedStyle(document.getElementById('mobile-overlay')).zIndex) > Number(getComputedStyle(document.getElementById('loading')).zIndex)"),
          'phone: the notice is above the loading screen')
    box = page.evaluate("(() => { const r = document.getElementById('mobile-notice').getBoundingClientRect(); return [r.left, r.right]; })()")
    check(box[0] >= 0 and box[1] <= 390, f'phone: the notice fits the screen ({box})')
    page.click('#mobile-continue-btn')
    check(page.evaluate("document.getElementById('mobile-overlay').classList.contains('hidden')"), 'phone: Continue anyway closes it')
    page.wait_for_selector('#loading.hidden', state='attached', timeout=180_000)
    page.reload()
    page.wait_for_timeout(500)
    check(page.evaluate("document.getElementById('mobile-overlay').classList.contains('hidden')"), 'phone: not shown again after Continue anyway')
    phone.close()
    landscape = browser.new_context(viewport={'width': 844, 'height': 390}, is_mobile=True, has_touch=True)
    page = landscape.new_page()
    page.goto(URL)
    page.wait_for_timeout(500)
    check(not page.evaluate("document.getElementById('mobile-overlay').classList.contains('hidden')"), 'phone held sideways: the notice shows')
    landscape.close()
    desk = browser.new_context(viewport={'width': 700, 'height': 600})
    page = desk.new_page()
    page.goto(URL)
    page.wait_for_timeout(500)
    check(page.evaluate("document.getElementById('mobile-overlay').classList.contains('hidden')"), 'narrow desktop window (fine pointer): no notice')
    desk.close()
    return FAILURES


# ---------------------------------------------------------------- translation add-ons

TRANSLATIONS_DIR = os.path.join(ROOT, 'data', 'translations')
SCRATCH = os.path.join(ROOT, 'tests', 'stress-data')  # gitignored
DEFAULT_SET = ['KJV', 'ASV', 'WEB', 'YLT', 'BSB']

TRANSLATION_STATE_JS = """async () => {
    const db = await import('./js/db.js');
    const root = await navigator.storage.getDirectory();
    const dir = await root.getDirectoryHandle('translations', { create: true });
    const files = [];
    for await (const [name] of dir.entries()) files.push(name);
    return {
        manifest: db.getInstalledTranslations().map(t => t.abbreviation),
        open: db.getTranslations().map(t => t.abbreviation),
        files: files.sort(),
    };
}"""

ROW_JS = """[...document.querySelectorAll('#translation-row .translation-btn:not(.translation-shelf-btn)')].map(b => b.textContent)"""
LABEL_JS = "document.querySelector('#reader-pane-a .translation-label').textContent"


def translation_state(p):
    return p.evaluate(TRANSLATION_STATE_JS)


def wait_until(p, predicate, timeout_ms=30_000):
    waited = 0
    while not predicate() and waited < timeout_ms:
        p.wait_for_timeout(100)
        waited += 100
    return predicate()


def open_shelf(p):
    if not p.evaluate("!document.getElementById('book-overlay').classList.contains('hidden')"):
        p.click('#reader-pane-a .pane-book-btn')
    if p.evaluate("document.getElementById('translation-shelf').classList.contains('hidden')"):
        p.click('#translation-shelf-btn')
    p.wait_for_function("!document.querySelector('#translation-shelf .translation-shelf-note')"
                        " || document.querySelector('#translation-shelf .translation-shelf-note').textContent.startsWith('Connect')")


def shelf_item(p, translation_id):
    return f'#translation-shelf [data-translation-id="{translation_id}"]'


def catalog_entries():
    with open(os.path.join(TRANSLATIONS_DIR, 'catalog.json')) as handle:
        return {entry['abbreviation']: entry for entry in json.load(handle)['translations']}


def translations_catalog_matches_files():
    """A rebuilt translation with a stale catalog would fail every Add of it."""
    import hashlib
    for abbreviation, entry in catalog_entries().items():
        path = os.path.join(TRANSLATIONS_DIR, entry['filename'])
        data = open(path, 'rb').read()
        conn = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
        count = conn.execute('SELECT COUNT(*) FROM verses WHERE verse > 0').fetchone()[0]
        meta = dict(conn.execute('SELECT key, value FROM meta'))
        conn.close()
        check(entry['sha256'] == hashlib.sha256(data).hexdigest() and entry['size_bytes'] == len(data)
              and entry['verse_count'] == count and entry['abbreviation'] == meta['abbreviation'],
              f'catalog matches {entry["filename"]} (sha256, size, {count} verses, meta)')
    tiers = {a: e['tier'] for a, e in catalog_entries().items()}
    check(tiers == {'KJV': 'locked', 'ASV': 'default', 'WEB': 'default', 'YLT': 'default', 'Darby': 'available', 'BSB': 'default'},
          f'catalog tiers ({tiers})')
    core = sqlite3.connect(f'file:{os.path.join(ROOT, "data", "core.db")}?mode=ro', uri=True)
    shipped = [r[0] for r in core.execute('SELECT abbreviation FROM translations ORDER BY id')]
    core.close()
    check(shipped == DEFAULT_SET, f'shipped core.db lists the default five, no Darby ({shipped})')


def darby_john_3_16():
    conn = sqlite3.connect(f'file:{os.path.join(TRANSLATIONS_DIR, "darby.db")}?mode=ro', uri=True)
    text = conn.execute('SELECT text FROM verses WHERE book = 43 AND chapter = 3 AND verse = 16').fetchone()[0]
    conn.close()
    return text


def translations_add_remove(browser):
    run = OfflineRun(browser)
    p = run.page
    run.boot()
    state = translation_state(p)
    check(state['manifest'] == DEFAULT_SET and state['open'] == DEFAULT_SET,
          f'fresh install: the default five installed and open ({state["manifest"]})')
    check(state['files'] == ['asv.db', 'bsb.db', 'kjv.db', 'web.db', 'ylt.db'], f'fresh install: no darby.db in OPFS ({state["files"]})')
    p.click('#reader-pane-a .pane-book-btn')
    check(p.evaluate(ROW_JS) == DEFAULT_SET, f'translation row shows the five ({p.evaluate(ROW_JS)})')

    # Add Darby through the shelf
    open_shelf(p)
    check(p.locator(f'{shelf_item(p, 1)} .translation-shelf-remove').count() == 0
          and 'Always installed' in p.inner_text(shelf_item(p, 1)), 'shelf: KJV has no Remove, says "Always installed"')
    check(p.locator(f'{shelf_item(p, 5)} .translation-shelf-add').count() == 1, 'shelf: Darby offers Add')
    check(p.locator('.translation-shelf-restore').count() == 0, 'shelf: no "Restore defaults" while all defaults are installed')
    p.click(f'{shelf_item(p, 5)} .translation-shelf-add')
    check(wait_until(p, lambda: 'Darby' in translation_state(p)['open']), 'Add Darby: open after the download')
    state = translation_state(p)
    check('darby.db' in state['files'] and 'Darby' in state['manifest'], 'Add Darby: file in OPFS and row in the manifest')
    check('Darby' in p.evaluate(ROW_JS), 'Add Darby: appears in the translation row')
    check(p.locator(f'{shelf_item(p, 5)} .translation-shelf-remove').count() == 1, 'shelf: Darby now offers Remove')

    # Read John 3 in Darby, then remove it while it's showing
    p.keyboard.press('Escape')
    app = run.app
    app.navigate(43, 3)
    p.click('#reader-pane-a .pane-book-btn')
    p.click('#translation-row .translation-btn:has-text("Darby")')
    p.keyboard.press('Escape')
    text = p.inner_text('#reader-pane-a .verse[data-verse-id="43003016"]')
    check(p.evaluate(LABEL_JS) == 'Darby' and darby_john_3_16()[:40] in text, f'John 3:16 renders in Darby ({text[:50]!r})')
    open_shelf(p)
    p.click(f'{shelf_item(p, 5)} .translation-shelf-remove')
    p.wait_for_selector('.plan-metadata-dialog')
    check(p.inner_text('.plan-metadata-dialog h2') == 'Remove Darby Translation?', 'Remove asks first, by name')
    p.click('.plan-metadata-confirm')
    p.wait_for_timeout(1000)
    check(p.evaluate(LABEL_JS) == 'KJV', f'Remove Darby while showing: pane is KJV ({p.evaluate(LABEL_JS)})')
    check(p.inner_text('#reader-pane-a .pane-location') == 'John 3', 'Remove Darby: same chapter')
    check(p.evaluate("JSON.parse(localStorage.getItem('ember.pane.left.state')).translationId") == 1, 'Remove Darby: pane state saved as KJV')
    check(p.evaluate("!document.getElementById('translation-shelf').classList.contains('hidden')")
          and p.evaluate("!document.getElementById('book-overlay').classList.contains('hidden')"),
          'confirming in the dialog leaves the shelf and the book picker open')
    state = translation_state(p)
    check('darby.db' not in state['files'] and 'Darby' not in state['manifest'] and 'Darby' not in p.evaluate(ROW_JS),
          f'Remove Darby: file, row and button gone ({state})')
    run.reload()
    check('Darby' not in translation_state(p)['manifest'], 'Remove Darby: still gone after an online reload')

    # A default removed stays removed, and "Restore default translations" brings it back
    p.evaluate("import('./js/db.js').then(db => db.removeTranslation(2))")
    run.reload()
    state = translation_state(p)
    check('ASV' not in state['manifest'] and 'asv.db' not in state['files'], f'removed ASV stays removed after an online boot ({state["manifest"]})')
    open_shelf(p)
    p.click('.translation-shelf-restore')
    check(wait_until(p, lambda: 'ASV' in translation_state(p)['open']), 'Restore default translations: ASV is back')
    check(p.locator('.translation-shelf-restore').count() == 0, 'Restore defaults: the button goes once all are back')
    p.keyboard.press('Escape')

    # KJV can't be removed by a function call either
    refused = p.evaluate("import('./js/db.js').then(db => db.removeTranslation(1)).then(() => 'removed', e => e.message)")
    check(refused != 'removed' and 'KJV' in translation_state(p)['manifest'], f'removeTranslation(1) refuses ({refused})')
    run.check_no_errors('add and remove')
    run.close()


def translations_bad_downloads(browser):
    run = OfflineRun(browser)
    p = run.page
    run.boot()
    darby = catalog_entries()['Darby']
    asv = catalog_entries()['ASV']
    asv_bytes = open(os.path.join(TRANSLATIONS_DIR, 'asv.db'), 'rb').read()
    add_js = """async (entry) => {
        const db = await import('./js/db.js');
        try { await db.addTranslation(entry); return 'added'; } catch (e) { return e.message; }
    }"""

    def left_nothing(label, result):
        state = translation_state(p)
        check(result != 'added' and 'Darby' not in state['manifest'] and 'darby.db' not in state['files'],
              f'{label}: refused, no row and no file ({result})')

    p.route('**/data/translations/darby.db', lambda route: route.fulfill(status=404, body='missing'))
    left_nothing('HTTP 404', p.evaluate(add_js, darby))
    p.unroute('**/data/translations/darby.db')

    p.route('**/data/translations/darby.db', lambda route: route.fulfill(status=200, body=asv_bytes))
    left_nothing('wrong file (sha256 differs)', p.evaluate(add_js, darby))
    left_nothing('wrong file (meta differs, sha256 made to match)', p.evaluate(add_js, {**darby, 'sha256': asv['sha256']}))
    p.unroute('**/data/translations/darby.db')
    left_nothing('verse count differs', p.evaluate(add_js, {**darby, 'verse_count': 31_101}))

    # A catalog whose sha256 is wrong: the shelf shows why Add failed
    def bad_catalog(route):
        catalog = json.load(open(os.path.join(TRANSLATIONS_DIR, 'catalog.json')))
        for entry in catalog['translations']:
            if entry['id'] == 5: entry['sha256'] = '0' * 64
        route.fulfill(status=200, content_type='application/json', body=json.dumps(catalog))
    p.route('**/data/translations/catalog.json', bad_catalog)
    open_shelf(p)
    p.click(f'{shelf_item(p, 5)} .translation-shelf-add')
    p.wait_for_selector(f'{shelf_item(p, 5)} .translation-shelf-error')
    left_nothing('catalog sha256 wrong, through the shelf', p.inner_text(f'{shelf_item(p, 5)} .translation-shelf-error'))
    p.unroute('**/data/translations/catalog.json')
    p.keyboard.press('Escape')
    run.check_no_errors('bad downloads')
    run.close()


def translations_offline_and_boot(browser):
    run = OfflineRun(browser)
    p = run.page
    run.boot()
    run.worker_ready()

    # Offline: the shelf lists what's installed, Add is off, Remove works, reading works
    run.ctx.set_offline(True)
    run.reload()
    open_shelf(p)
    note = p.inner_text('#translation-shelf .translation-shelf-note')
    items = p.eval_on_selector_all('#translation-shelf .translation-shelf-item', 'items => items.map(i => i.dataset.translationId)')
    check(note == 'Connect to the internet to add translations.' and items == ['1', '2', '3', '4', '6'],
          f'offline shelf: installed only, with the reason ({items}, {note!r})')
    check(p.locator('#translation-shelf .translation-shelf-add').count() == 0, 'offline shelf: nothing to Add')
    p.click(f'{shelf_item(p, 4)} .translation-shelf-remove')
    p.click('.plan-metadata-confirm')
    p.wait_for_timeout(1000)
    check('YLT' not in translation_state(p)['manifest'] and 'ylt.db' not in translation_state(p)['files'], 'offline: Remove YLT works')
    p.keyboard.press('Escape')
    p.click('#reader-pane-a .pane-book-btn')
    p.click('#translation-row .translation-btn:has-text("BSB")')
    p.keyboard.press('Escape')
    check(p.locator('#reader-pane-a .verse').count() > 0 and p.evaluate(LABEL_JS) == 'BSB', 'offline: installed translations render')
    refused = p.evaluate("""async () => {
        const db = await import('./js/db.js');
        try { await db.addTranslation({ id: 5, filename: 'darby.db', abbreviation: 'Darby' }); return 'added'; }
        catch (e) { return e.message; }
    }""")
    check('offline' in refused, f'offline: addTranslation says why ({refused})')
    run.ctx.set_offline(False)

    # An orphan file is cleaned up at boot; other names are left alone
    p.evaluate("""async () => {
        const root = await navigator.storage.getDirectory();
        const dir = await root.getDirectoryHandle('translations');
        for (const name of ['zz-orphan.db', 'kjv.db.crswap']) {
            const writable = await (await dir.getFileHandle(name, { create: true })).createWritable();
            await writable.write(new Uint8Array([1, 2, 3]));
            await writable.close();
        }
    }""")
    # A pane saved on a translation that isn't installed falls back to KJV, label and all
    p.evaluate("""() => {
        const state = JSON.parse(localStorage.getItem('ember.pane.left.state'));
        localStorage.setItem('ember.pane.left.state', JSON.stringify({ ...state, translationId: 5 }));
    }""")
    run.reload()
    files = translation_state(p)['files']
    check('zz-orphan.db' not in files and 'kjv.db.crswap' in files, f'orphan .db removed at boot, other names kept ({files})')
    check(p.evaluate(LABEL_JS) == 'KJV' and p.evaluate("JSON.parse(localStorage.getItem('ember.pane.left.state')).translationId") == 1,
          'pane saved on an uninstalled translation: KJV, with a KJV label')
    run.check_no_errors('offline and boot')
    run.close()


def make_backup(p, path):
    with p.expect_download() as download:
        p.evaluate("import('./js/db.js').then(db => db.exportBackup())")
    download.value.save_as(path)


def restore_backup(run, path, expect_reload=True):
    p = run.page
    with p.expect_file_chooser() as chooser:
        p.evaluate("import('./js/backup.js').then(m => m.restoreFromBackup())")
    chooser.value.set_files(path)
    p.wait_for_selector('.plan-metadata-dialog')
    if expect_reload:
        with p.expect_navigation(timeout=60_000):
            p.click('.plan-metadata-confirm')
        p.wait_for_selector('#loading.hidden', state='attached', timeout=60_000)
        p.wait_for_selector('#reader-pane-a .verse', timeout=30_000)
    else:
        p.click('.plan-metadata-confirm')
        p.wait_for_timeout(1500)


def study_marks_on_john_3_16(p):
    """Note, highlight and bookmark on John 3:16 in each open translation."""
    found = {}
    for abbreviation in translation_state(p)['open']:
        p.click('#reader-pane-a .pane-book-btn')
        p.click(f'#translation-row .translation-btn:text-is("{abbreviation}")')
        p.keyboard.press('Escape')
        found[abbreviation] = p.evaluate("""() => {
            const verse = document.querySelector('#reader-pane-a .verse[data-verse-id="43003016"]');
            return !!verse && !!verse.querySelector('.note-indicator') && verse.classList.contains('verse-bookmarked')
                && verse.classList.contains('markup-highlight-yellow');
        }""")
    return found


def translations_backups(browser):
    os.makedirs(SCRATCH, exist_ok=True)
    backup_path = os.path.join(SCRATCH, 'translations-backup.db')

    # Machine A: KJV, ASV and Darby, with a note, a highlight and a bookmark on John 3:16
    a = OfflineRun(browser)
    a.boot()
    a.page.evaluate("""async (darby) => {
        const db = await import('./js/db.js');
        await db.addTranslation(darby);
        for (const id of [3, 4, 6]) await db.removeTranslation(id);
        db.saveNote('zzmoved note', [{ verseStart: 43003016 }], [], null);
        db.createMarkup(43003016, null, 'highlight', 'yellow');
        db.addBookmark(43003016, 'moved');
    }""", catalog_entries()['Darby'])
    check(translation_state(a.page)['manifest'] == ['KJV', 'ASV', 'Darby'], 'machine A: KJV, ASV, Darby')
    make_backup(a.page, backup_path)
    a.close()

    # Machine B, online: keeps its five and gains Darby
    b = OfflineRun(browser)
    b.boot()
    b.app.navigate(43, 3)
    restore_backup(b, backup_path)
    state = translation_state(b.page)
    check(state['manifest'] == ['KJV', 'ASV', 'WEB', 'YLT', 'Darby', 'BSB'] and state['open'] == state['manifest'],
          f'restore onto other set, online: all six installed and open ({state["manifest"]})')
    check(all(f in state['files'] for f in ['web.db', 'ylt.db', 'bsb.db', 'darby.db']), f'WEB, YLT, BSB kept; Darby downloaded ({state["files"]})')
    b.app.navigate(43, 3)
    marks = study_marks_on_john_3_16(b.page)
    check(len(marks) == 6 and all(marks.values()), f'note, highlight, bookmark on John 3:16 in every translation ({marks})')
    b.check_no_errors('restore, online')

    # Same set: restoring B's own backup downloads nothing and deletes nothing
    same_path = os.path.join(SCRATCH, 'translations-backup-same.db')
    make_backup(b.page, same_path)
    requests = []
    b.page.on('request', lambda r: requests.append(r.url) if '/data/translations/' in r.url and r.url.endswith('.db') else None)
    restore_backup(b, same_path)
    state = translation_state(b.page)
    check(requests == [] and len(state['files']) == 6 and len(state['manifest']) == 6,
          f'restore of the same set: nothing downloaded or deleted ({requests}, {state["files"]})')

    # Merge failure: a backup with no translations table is refused before anything is written
    broken_path = os.path.join(SCRATCH, 'translations-backup-broken.db')
    import shutil
    shutil.copy(same_path, broken_path)
    conn = sqlite3.connect(broken_path)
    conn.execute('DROP TABLE translations')
    conn.commit(); conn.close()
    core_before = b.page.evaluate("""async () => {
        const root = await navigator.storage.getDirectory();
        const bytes = new Uint8Array(await (await (await root.getFileHandle('core.db')).getFile()).arrayBuffer());
        return [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))].join(',');
    }""")
    alerts = []
    b.page.on('dialog', lambda dialog: (alerts.append(dialog.message), dialog.accept()))
    navigations = []
    b.page.on('framenavigated', lambda frame: navigations.append(frame.url) if frame == b.page.main_frame else None)
    restore_backup(b, broken_path, expect_reload=False)
    core_after = b.page.evaluate("""async () => {
        const root = await navigator.storage.getDirectory();
        const bytes = new Uint8Array(await (await (await root.getFileHandle('core.db')).getFile()).arrayBuffer());
        return [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))].join(',');
    }""")
    check(alerts and 'Restore failed' in alerts[0] and navigations == [] and core_before == core_after,
          f'merge failure: error shown, no reload, core.db unchanged ({alerts}, {navigations})')
    b.app.errors = [e for e in b.app.errors if 'restoreFromBackup: write failed' not in e]
    b.check_no_errors('restore, same set and merge failure')
    b.close()

    # Machine C, offline: its five still work; Darby is listed but hidden until it can download
    c = OfflineRun(browser)
    c.boot()
    c.worker_ready()
    c.ctx.set_offline(True)
    restore_backup(c, backup_path)
    state = translation_state(c.page)
    check(state['manifest'] == ['KJV', 'ASV', 'WEB', 'YLT', 'Darby', 'BSB'] and state['open'] == DEFAULT_SET
          and 'darby.db' not in state['files'], f'restore offline: Darby listed, hidden, not downloaded ({state})')
    c.page.click('#reader-pane-a .pane-book-btn')
    check(c.page.evaluate(ROW_JS) == DEFAULT_SET, 'restore offline: the row shows the five')
    c.page.keyboard.press('Escape')
    c.page.evaluate("""() => {
        const state = JSON.parse(localStorage.getItem('ember.pane.left.state'));
        localStorage.setItem('ember.pane.left.state', JSON.stringify({ ...state, translationId: 5 }));
    }""")
    c.reload()
    check(c.page.evaluate(LABEL_JS) == 'KJV', 'restore offline: a pane saved as Darby shows KJV with a KJV label')
    c.ctx.set_offline(False)
    c.reload()
    state = translation_state(c.page)
    check('Darby' in state['open'] and 'darby.db' in state['files'], f'back online: Darby downloads and appears ({state["open"]})')
    c.check_no_errors('restore, offline')
    c.close()
    for path in (backup_path, same_path, broken_path):
        os.remove(path)


def translations_schema(browser):
    """User data is keyed by verse, never by translation: no user table has a
    translation column, so adding or removing one can't touch it."""
    run = OfflineRun(browser)
    run.boot()
    columns = run.page.evaluate("""() => {
        const core = window.__emberTest.databases[0];
        const tables = ['notes', 'note_anchors', 'markups', 'bookmarks', 'tags', 'tag_assignments', 'studies',
                        'plans', 'plan_days', 'plan_day_scripture', 'study_templates', 'template_steps'];
        const found = {};
        for (const table of tables) {
            const result = core.exec(`PRAGMA table_info(${table})`)[0];
            found[table] = result ? result.values.map(row => row[1]) : null;
        }
        return found;
    }""")
    missing = [t for t, cols in columns.items() if cols is None]
    with_translation = {t: c for t, c in columns.items() if c and any('translation' in name for name in c)}
    check(not with_translation, f'no user-data table has a translation column ({with_translation})')
    print(f'  (tables not present, unchecked: {missing})' if missing else '', end='')
    run.close()


def translations_upgrade(browser):
    """An install from before add-ons (Wayne's): six rows, all is_bundled = 1, darby.db in
    OPFS. No migration: Darby stays installed, and Remove through the shelf works."""
    os.makedirs(SCRATCH, exist_ok=True)
    old_core = os.path.join(SCRATCH, 'translations-old-core.db')
    import shutil
    shutil.copy(os.path.join(ROOT, 'data', 'core.db'), old_core)
    conn = sqlite3.connect(old_core)
    conn.execute("INSERT INTO translations (id, filename, name, abbreviation, year, license, installed_at, is_bundled) "
                 "VALUES (5, 'darby.db', 'Darby Translation', 'Darby', '1890', 'Public Domain', 0, 1)")
    conn.commit(); conn.close()
    old_bytes = open(old_core, 'rb').read()
    os.remove(old_core)

    run = OfflineRun(browser)
    p = run.page
    p.route('**/data/core.db', lambda route: route.fulfill(status=200, body=old_bytes))
    run.boot()
    p.unroute('**/data/core.db')
    state = translation_state(p)
    check(state['manifest'] == ['KJV', 'ASV', 'WEB', 'YLT', 'Darby', 'BSB'] and state['open'] == state['manifest']
          and 'darby.db' in state['files'], f'pre-add-ons install: all six installed and open ({state})')
    p.click('#reader-pane-a .pane-book-btn')
    check('Darby' in p.evaluate(ROW_JS), 'pre-add-ons install: Darby in the row')
    sizes = lambda: p.evaluate("""async () => {
        const dir = await (await navigator.storage.getDirectory()).getDirectoryHandle('translations');
        const out = {};
        for await (const [name, handle] of dir.entries()) out[name] = (await handle.getFile()).lastModified;
        return out;
    }""")
    before = sizes()
    open_shelf(p)
    p.click(f'{shelf_item(p, 5)} .translation-shelf-remove')
    p.click('.plan-metadata-confirm')
    p.wait_for_timeout(1000)
    run.reload()
    state = translation_state(p)
    after = sizes()
    check('Darby' not in state['manifest'] and 'darby.db' not in state['files'], f'pre-add-ons install: Darby removed through the shelf, gone after reload ({state})')
    check(after == {k: v for k, v in before.items() if k != 'darby.db'}, 'pre-add-ons install: no other translation file touched')
    run.check_no_errors('upgrade')
    run.close()


def scenario_translations(browser):
    translations_catalog_matches_files()
    translations_add_remove(browser)
    translations_upgrade(browser)
    translations_bad_downloads(browser)
    translations_offline_and_boot(browser)
    translations_backups(browser)
    translations_schema(browser)
    return FAILURES


# ---------------------------------------------------------------- updating installed data files

DIGEST_HOOK_JS = """
window.__digestCalls = 0;
const realDigest = SubtleCrypto.prototype.digest;
SubtleCrypto.prototype.digest = function (...args) { window.__digestCalls++; return realDigest.apply(this, args); };
"""

UPDATE_CHECK_JS = "import('./js/db.js').then(db => db.checkForDataUpdates())"

OPFS_SHA_JS = """async (path) => {
    let directory = await navigator.storage.getDirectory();
    const parts = path.split('/');
    for (const part of parts.slice(0, -1)) directory = await directory.getDirectoryHandle(part);
    const bytes = await (await (await directory.getFileHandle(parts.at(-1))).getFile()).arrayBuffer();
    return [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))].map(b => b.toString(16).padStart(2, '0')).join('');
}"""


def sha256_of(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()


def edited_copy(source, name, sql):
    """A copy of a shipped .db with one change, as a rebuild would make."""
    import shutil
    os.makedirs(SCRATCH, exist_ok=True)
    path = os.path.join(SCRATCH, name)
    shutil.copy(source, path)
    conn = sqlite3.connect(path)
    conn.execute(sql)
    conn.commit(); conn.close()
    data = open(path, 'rb').read()
    os.remove(path)
    return data


class UpdateRun(OfflineRun):
    """A profile that counts SHA-256 calls and logs every .db and catalog request."""

    def __init__(self, browser):
        super().__init__(browser)
        self.ctx.add_init_script(DIGEST_HOOK_JS)
        self.data_requests = []
        self.new_page()

    def new_page(self):
        page = super().new_page()
        if hasattr(self, 'data_requests'):
            page.on('request', lambda r: self.data_requests.append(r.url.split('/data/')[1])
                    if '/data/' in r.url and (r.url.endswith('.db') or r.url.endswith('.json')) else None)
        return page

    def check_updates(self):
        """Reloads, then waits for that launch's update check. Returns
        (paths replaced, SHA-256 calls, .db files requested)."""
        self.data_requests.clear()
        self.reload()
        updated = self.page.evaluate(UPDATE_CHECK_JS)
        db_requests = sorted(r for r in self.data_requests if r.endswith('.db'))
        return updated, self.page.evaluate('window.__digestCalls'), db_requests

    def route_catalogs(self, translations=None, references=None):
        """Serve the catalogs with some entries changed: {filename: bytes}."""
        def patched(path, key, changes):
            catalog = json.load(open(path))
            for entry in catalog[key]:
                if entry['filename'] in changes:
                    entry['sha256'] = sha256_of(changes[entry['filename']])
                    entry['size_bytes'] = len(changes[entry['filename']])
            return json.dumps(catalog)
        self.page.unroute('**/data/translations/catalog.json')
        self.page.unroute('**/data/reference-catalog.json')
        if translations:
            body = patched(os.path.join(TRANSLATIONS_DIR, 'catalog.json'), 'translations', translations)
            self.page.route('**/data/translations/catalog.json',
                            lambda route: route.fulfill(status=200, content_type='application/json', body=body))
        if references:
            body2 = patched(os.path.join(ROOT, 'data', 'reference-catalog.json'), 'files', references)
            self.page.route('**/data/reference-catalog.json',
                            lambda route: route.fulfill(status=200, content_type='application/json', body=body2))


def reference_catalog_matches_files():
    catalog = json.load(open(os.path.join(ROOT, 'data', 'reference-catalog.json')))
    for entry in catalog['files']:
        data = open(os.path.join(ROOT, 'data', entry['filename']), 'rb').read()
        check(entry['sha256'] == sha256_of(data) and entry['size_bytes'] == len(data),
              f'reference catalog matches {entry["filename"]}')


def scenario_updates(browser):
    reference_catalog_matches_files()
    run = UpdateRun(browser)
    p = run.page
    run.boot()
    check(run.wait_for_download(), 'language.db downloaded')
    first = p.evaluate(UPDATE_CHECK_JS)
    check(first == [], f'fresh install: nothing to update ({first})')

    updated, digests, requests = run.check_updates()
    check(updated == [] and digests == 0 and requests == [],
          f'matching catalog: no file hashed or fetched on a later launch ({updated}, {digests} hashes, {requests})')

    # An install from before this (no records): each file hashed once, nothing fetched
    p.evaluate("localStorage.removeItem('ember.installedFiles')")
    updated, digests, requests = run.check_updates()
    check(updated == [] and digests == 8 and requests == [],
          f'no records yet: each of the 8 files hashed once, none fetched ({updated}, {digests} hashes, {requests})')

    # A changed translation is downloaded, checked, written, and read from the next launch
    asv_path = os.path.join(TRANSLATIONS_DIR, 'asv.db')
    new_asv = edited_copy(asv_path, 'asv-new.db',
                          "UPDATE verses SET text = 'zzupdated ' || text WHERE book = 43 AND chapter = 3 AND verse = 16")
    run.route_catalogs(translations={'asv.db': new_asv})
    p.route('**/data/translations/asv.db', lambda route: route.fulfill(status=200, body=new_asv))
    updated, digests, requests = run.check_updates()
    check(updated == ['translations/asv.db'] and requests == ['translations/asv.db'],
          f'changed ASV: downloaded and replaced ({updated}, {requests})')
    check(p.evaluate(OPFS_SHA_JS, 'translations/asv.db') == sha256_of(new_asv), 'changed ASV: the OPFS file is the new one')
    updated, digests, requests = run.check_updates()
    check(updated == [] and digests == 0 and requests == [], f'changed ASV: not fetched again ({updated}, {digests}, {requests})')
    run.app.navigate(43, 3)
    p.click('#reader-pane-a .pane-book-btn')
    p.click('#translation-row .translation-btn:has-text("ASV")')
    p.keyboard.press('Escape')
    check('zzupdated' in p.inner_text('#reader-pane-a .verse[data-verse-id="43003016"]'), 'changed ASV: the new text shows')
    p.unroute('**/data/translations/asv.db')

    # A download that doesn't match its catalog entry leaves the installed file alone
    ylt_path = os.path.join(TRANSLATIONS_DIR, 'ylt.db')
    ylt_before = p.evaluate(OPFS_SHA_JS, 'translations/ylt.db')
    new_ylt = edited_copy(ylt_path, 'ylt-new.db', "UPDATE verses SET text = 'zz' || text WHERE book = 1 AND chapter = 1 AND verse = 1")
    run.route_catalogs(translations={'asv.db': new_asv, 'ylt.db': new_ylt})  # the server still sends the old ylt.db
    updated, digests, requests = run.check_updates()
    check(updated == [] and requests == ['translations/ylt.db'] and p.evaluate(OPFS_SHA_JS, 'translations/ylt.db') == ylt_before,
          f'bad download: fetched, refused, old YLT kept ({updated}, {requests})')

    # A removed translation is never fetched
    p.evaluate("import('./js/db.js').then(db => db.removeTranslation(6))")
    run.route_catalogs(translations={'asv.db': new_asv, 'bsb.db': b'a different version'})
    updated, digests, requests = run.check_updates()
    check('translations/bsb.db' not in requests and updated == [], f'removed BSB: never fetched ({requests})')

    # A changed reference database
    new_lexicon = edited_copy(os.path.join(ROOT, 'data', 'lexicon-hebrew.db'), 'lexicon-new.db',
                              "CREATE TABLE zz_update_marker (x)")
    run.route_catalogs(translations={'asv.db': new_asv}, references={'lexicon-hebrew.db': new_lexicon})
    p.route('**/data/lexicon-hebrew.db', lambda route: route.fulfill(status=200, body=new_lexicon))
    updated, digests, requests = run.check_updates()
    check(updated == ['lexicon-hebrew.db'] and p.evaluate(OPFS_SHA_JS, 'lexicon-hebrew.db') == sha256_of(new_lexicon),
          f'changed lexicon-hebrew.db: replaced ({updated}, {requests})')
    p.unroute('**/data/lexicon-hebrew.db')
    new_context = edited_copy(os.path.join(ROOT, 'data', 'context.db'), 'context-new.db',
                              "CREATE TABLE zz_update_marker (x)")
    run.route_catalogs(translations={'asv.db': new_asv}, references={'lexicon-hebrew.db': new_lexicon, 'context.db': new_context})
    p.route('**/data/context.db', lambda route: route.fulfill(status=200, body=new_context))
    updated, digests, requests = run.check_updates()
    check(updated == ['context.db'] and p.evaluate(OPFS_SHA_JS, 'context.db') == sha256_of(new_context),
          f'changed context.db: replaced ({updated}, {requests})')
    p.unroute('**/data/context.db')

    # Offline: nothing. (Routes off first: in Firefox a routed page can't reload
    # offline through the service worker.)
    run.route_catalogs()
    run.worker_ready()
    run.ctx.set_offline(True)
    updated, digests, requests = run.check_updates()
    check(updated == [] and digests == 0, f'offline: no check ({updated}, {digests} hashes)')
    run.ctx.set_offline(False)
    run.check_no_errors('updates')
    run.close()
    return FAILURES

# ---------------------------------------------------------------- help guide
HELP_JS = """
window.__help = {
    guide: () => import('./js/help-guide.js'),
    state: () => {
        const overlay = document.getElementById('help-guide');
        const body = overlay?.querySelector('.help-guide-body');
        const current = overlay?.querySelector('.help-guide-contents a.current');
        let top = null;
        if (body) {
            const bodyTop = body.getBoundingClientRect().top;
            for (const h of body.querySelectorAll('h2, h3, h4')) {
                if (Math.abs(h.getBoundingClientRect().top - bodyTop) <= 2) { top = h.id; break; }
            }
        }
        return {
            open: !!overlay && !overlay.classList.contains('hidden'),
            scrollTop: body ? body.scrollTop : null,
            headingAtTop: top,
            current: current ? current.dataset.helpSlug : null,
            focusId: document.activeElement?.id || '',
            focusLabel: document.activeElement?.getAttribute('aria-label') || '',
        };
    },
};
"""

def help_state(p):
    return p.evaluate('window.__help.state()')

def wait_guide_rendered(p):
    p.wait_for_selector('#help-guide .help-guide-article h2', timeout=15_000)
    p.wait_for_timeout(150)

def app_state(p):
    return p.evaluate("""() => ({
        selected: [...document.querySelectorAll('.verse.selected')].map(v => v.dataset.verseId),
        paneScroll: document.querySelector('#reader-pane-a .pane-content').scrollTop,
        refTab: document.querySelector('#reference-tabs .tab-btn.active')?.dataset.tab,
        bookOverlay: !document.getElementById('book-overlay').classList.contains('hidden'),
        hash: location.hash,
    })""")

def help_popover_links(app):
    p = app.page
    sources = [
        ('#reader-help-btn', 'reader-help-popover', 'reading-scripture', 'Reader help'),
        ('#notes-panel .panel-help-btn', 'notes-help-popover', 'taking-notes', 'Notes help'),
        ('#reference-panel .panel-help-btn', 'reference-help-popover', 'the-reference-panel', 'Reference help'),
        ('#global-help-btn', 'global-help-popover', '', 'Help'),
    ]
    closers = ['escape', 'close', 'backdrop', 'escape']
    for (btn, pop, slug, label), closer in zip(sources, closers):
        p.click(btn)
        p.click(f'#{pop} .help-more-link')
        wait_guide_rendered(p)
        st = help_state(p)
        check(st['open'] and app.open_popovers() == [], f'{pop}: its link opens the guide and closes the popover')
        if slug:
            check(st['headingAtTop'] == f'help-{slug}', f'{pop}: "{slug}" heading at the top of the body ({st["headingAtTop"]})')
            check(st['current'] == slug, f'{pop}: "{slug}" marked current in the contents ({st["current"]})')
        else:
            check(st['scrollTop'] == 0, f'{pop}: the guide opens at the top (scrollTop {st["scrollTop"]})')
        if closer == 'escape':
            p.keyboard.press('Escape')
        elif closer == 'close':
            p.click('#help-guide .help-guide-close')
        else:
            p.mouse.click(8, 500)   # the 24 px margin
        st = help_state(p)
        check(not st['open'], f'{pop}: {closer} closes the guide')
        check(st['focusLabel'] == label, f'{pop}: focus returns to its ? button ({st["focusLabel"]!r})')

def help_sections_and_contents(app):
    p = app.page
    info = p.evaluate("""async () => {
        const m = await window.__help.guide();
        const manual = await m.loadManual();
        const slugs = manual.sections.map(s => s.slug);
        const sections = [...document.querySelectorAll('[data-help-section]')].map(a => a.dataset.helpSection);
        const links = manual.blocks.flatMap(function walk(b) {
            const inl = b.inline ? [b.inline] : b.items ? b.items : b.rows ? [...b.rows.flat(), ...b.head] : [];
            const out = [];
            const visit = nodes => nodes.forEach(n => { if (n.type === 'link') out.push(n.href); if (n.children) visit(n.children); });
            inl.forEach(visit);
            return out;
        });
        const contents = [...document.querySelectorAll('#help-guide .help-guide-contents a')].map(a => ({
            slug: a.dataset.helpSlug,
            level: +a.parentElement.className.match(/level-(\\d)/)[1],
            parentSlug: a.parentElement.parentElement.closest('li')?.querySelector(':scope > a')?.dataset.helpSlug || null,
        }));
        const sec = slug => manual.sections.find(s => s.slug === slug);
        return {
            title: manual.title,
            sections: manual.sections.map(s => ({ slug: s.slug, level: s.level, path: s.path })),
            slugs, dataSections: sections, links, contents,
            lexiconText: sec('the-hebrew-lexicon-strongs-and-bdb')?.text || '',
            readingHebrew: !!sec('reading-the-hebrew'),
            readingHebrewText: sec('reading-the-hebrew')?.text || '',
        };
    }""")
    slugs = set(info['slugs'])
    bad = [sct for sct in info['dataSections'] if sct and sct not in slugs]
    check(len(info['dataSections']) == 4 and bad == [], f'every data-help-section names a manual heading (bad: {bad})')
    local = [l[1:] for l in info['links'] if l.startswith('#')]
    check(len(local) >= 3 and all(l in slugs for l in local), f'every in-manual # link names a heading ({local})')
    check('the-hebrew-lexicon-strongs-and-bdb' in slugs and 'appearance--settings' in slugs,
          "GitHub slugs: Strong's and BDB, Appearance & Settings")
    check(info['title'] == 'Ember Bible Study — User Manual', f'the manual\'s H1 is the title ({info["title"]})')
    # Contents: every ##/###/#### in order, each #### under its ###.
    check([c['slug'] for c in info['contents']] == info['slugs'], 'the contents list every ##, ### and #### heading, in order')
    by_slug = {s['slug']: s for s in info['sections']}
    nested_ok = True
    last = {}
    for c in info['contents']:
        last[c['level']] = c['slug']
        if c['level'] > 2 and c['parentSlug'] != last.get(c['level'] - 1):
            nested_ok = False
    check(nested_ok, 'each ### sits under its ##, and each #### under its ###')
    check(info['readingHebrew'] and 'Ketiv' not in info['lexiconText'] and 'Ketiv' in info['readingHebrewText'],
          '"Reading the Hebrew" is its own section; the Hebrew lexicon section doesn\'t hold the Ketiv paragraph')
    # The two in-page links scroll the guide.
    for slug in ('marking-up-verses', 'bookmarks'):
        p.evaluate("window.__help.guide().then(m => m.openHelpGuide('reading-scripture'))")
        wait_guide_rendered(p)
        p.click(f'#help-guide .help-guide-article a[data-help-slug="{slug}"]:not([data-help-map])')
        p.wait_for_timeout(150)
        st = help_state(p)
        check(st['headingAtTop'] == f'help-{slug}' and st['current'] == slug, f'the #{slug} link scrolls to it ({st["headingAtTop"]})')
    # A contents entry scrolls the body.
    p.click('#help-guide .help-guide-contents a[data-help-slug="your-data"]')
    p.wait_for_timeout(150)
    check(help_state(p)['headingAtTop'] == 'help-your-data', 'a contents entry scrolls the body to it')
    p.keyboard.press('Escape')

def help_rendering(app):
    p = app.page
    p.evaluate("window.__help.guide().then(m => m.openHelpGuide('prefix-shortcuts'))")
    wait_guide_rendered(p)
    r = p.evaluate("""async () => {
        const m = await window.__help.guide();
        const article = document.querySelector('#help-guide .help-guide-article');
        const table = document.querySelector('#help-prefix-shortcuts ~ table');
        const test = m.renderManualBody(m.parseManual(
            'Escaped \\\\* star and <b>x</b> tag.\\n\\n[the pen](#marking-up-verses "map:markup-pen") and [x](javascript:alert(1)).'));
        const mapLink = test.querySelector('a[data-help-slug="marking-up-verses"]');
        const frame = document.querySelector('#help-guide .help-guide-frame').getBoundingClientRect();
        const style = getComputedStyle(article);
        return {
            rows: table ? table.tBodies[0].rows.length : -1,
            hasH: table ? table.textContent.includes('h:') : false,
            star: article.textContent.includes('love* finds loved'),
            testText: test.textContent,
            testElements: [...test.querySelectorAll('*')].map(e => e.tagName),
            mapLink: !!mapLink && mapLink.dataset.helpMap === 'markup-pen',
            frame: [frame.left, frame.top, innerWidth - frame.right, innerHeight - frame.bottom],
            articleWidth: article.getBoundingClientRect().width,
            maxWidth: parseFloat(style.maxWidth),
            fontSize: parseFloat(style.fontSize),
            bodyWidth: article.parentElement.clientWidth,
            noHash: location.hash === '',
        };
    }""")
    check(r['rows'] == 6 and r['hasH'], f'the prefix table renders with 6 body rows including h: ({r["rows"]})')
    check(r['star'], '\\* shows as * ("love* finds loved")')
    check('<b>x</b>' in r['testText'] and 'B' not in r['testElements'], f'HTML in the manual shows as text ({r["testElements"]})')
    check('(javascript:alert(1)' in r['testText'] and r['testElements'].count('A') == 1, 'a link to anything but #slug or https:// is plain text')
    check(r['mapLink'], 'a "map:" link renders as a map link')
    check(all(abs(edge - 24) <= 1 for edge in r['frame']), f'the guide fills the window less a 24 px margin ({r["frame"]})')
    check(r['articleWidth'] <= r['maxWidth'] + 0.5 and r['maxWidth'] <= 75 * r['fontSize'] and r['bodyWidth'] > r['articleWidth'],
          f'the body text is capped at its measure ({r["articleWidth"]:.0f} ≤ {r["maxWidth"]:.0f} px)')
    check(r['noHash'], 'the guide never touches location.hash')
    p.keyboard.press('Escape')
    for module in ('help-guide.js', 'help-map.js'):
        check('innerHTML' not in open(os.path.join(ROOT, 'js', module)).read(), f'{module} has no innerHTML')

def help_closing_keeps_app(app):
    p = app.page
    app.navigate(19, 119)
    app.select_verse(19119009)
    p.evaluate("document.querySelector('#reader-pane-a .pane-content').scrollTop = 900")
    p.click('#reference-tabs [data-tab="related"]')
    p.wait_for_timeout(200)
    before = app_state(p)
    for how in ('escape', 'close', 'backdrop'):
        p.click('#reader-help-btn')
        p.click('#reader-help-popover .help-more-link')
        wait_guide_rendered(p)
        # Keys don't reach the app while the guide is open.
        p.keyboard.press('ArrowDown')
        if how == 'escape':   p.keyboard.press('Escape')
        elif how == 'close':  p.click('#help-guide .help-guide-close')
        else:                 p.mouse.click(1590, 500)
        after = app_state(p)
        check(after == before, f'{how}: selection, scroll, reference tab unchanged ({after if after != before else "same"})')
    # Escape with the book picker open underneath closes only the guide.
    p.click('#reader-pane-a .pane-book-btn')
    p.wait_for_timeout(150)
    p.evaluate("window.__help.guide().then(m => m.openHelpGuide('the-bookchapter-selector'))")
    wait_guide_rendered(p)
    p.click('#help-guide .help-guide-article h2')   # a click in the guide isn't "outside" the picker
    p.keyboard.press('Escape')
    st = app_state(p)
    check(not help_state(p)['open'] and st['bookOverlay'], 'book picker underneath: Escape and clicks in the guide leave it open')
    p.keyboard.press('Escape')
    check(not app_state(p)['bookOverlay'], 'a second Escape then closes the book picker')
    # Escape with the search results open underneath.
    p.click('#search-input')
    p.keyboard.type('beginning')
    p.wait_for_selector('#search-results:not(.hidden) .search-result-item', timeout=10_000)
    p.evaluate("window.__help.guide().then(m => m.openHelpGuide(''))")
    wait_guide_rendered(p)
    p.keyboard.press('Escape')
    check(not help_state(p)['open'] and app.visible('#search-results'), 'search results underneath: Escape closes only the guide')
    p.evaluate("document.getElementById('search-input').value = ''; document.getElementById('search-input').blur()")
    p.click('#global-header', position={'x': 2, 'y': 2})

def help_search(app):
    p = app.page
    def results(query):
        p.fill('#search-input', '')
        p.click('#search-input')
        p.wait_for_timeout(300)   # the manual arrives on first focus
        p.fill('#search-input', query)
        p.wait_for_timeout(500)
        return p.evaluate("""() => [...document.querySelectorAll('#search-results .search-result-section')].map(s => ({
            heading: s.querySelector('.search-result-heading').textContent,
            items: [...s.querySelectorAll('.search-result-item')].map(i => ({
                title: i.querySelector('.search-result-ref').textContent,
                context: i.querySelector('.search-result-context')?.textContent || '',
                text: i.querySelector('.search-result-text')?.textContent || '' })),
        }))""")
    def help_titles(groups):
        g = [x for x in groups if x['heading'] == 'Help']
        return [i['title'] for i in g[0]['items']] if g else None
    groups = results('bookm')
    check(help_titles(groups) and 'Bookmarks' in help_titles(groups), f'"bookm" shows a Help result "Bookmarks" ({help_titles(groups)})')
    check(groups[-1]['heading'] == 'Help', 'the Help group comes last')
    check(help_titles(results('love')) is None, '"love" shows no Help group')
    bdb = "The Hebrew lexicon: Strong's and BDB"
    plain = results('bdb')
    check(help_titles(plain) is not None and bdb in help_titles(plain), f'"bdb" finds "{bdb}"')
    item = next(i for i in plain[-1]['items'] if i['title'] == bdb)
    check(item['context'] == 'The Reference Panel › Language' and item['text'].startswith('The Hebrew lexicon shows two dictionaries'),
          f'a Help result shows its parent and first sentence ({item["context"]!r}, {item["text"][:40]!r})')
    prefixed = results('h:bdb')
    check(len(prefixed) == 1 and prefixed[0]['heading'] == 'Help' and bdb in help_titles(prefixed), '"h:bdb" finds it, Help only')
    body = results('h:ketiv')
    check(help_titles(body) and 'Reading the Hebrew' in help_titles(body), f'"h:" searches the body too ({help_titles(body)})')
    check(len(help_titles(results('h:the'))) == 10, 'h: shows at most 10 results')
    check(len(help_titles(results('the')) or []) <= 3, 'unprefixed shows at most 3 Help results')
    shortcuts = (p.fill('#search-input', ''), p.evaluate("document.querySelector('#search-results').textContent"))[1]
    check('h:' in shortcuts and 'Help only' in shortcuts, 'the prefix shortcuts list h: Help only')
    results('bdb')
    p.click(f'#search-results .search-result-item:has-text("{bdb}")')
    wait_guide_rendered(p)
    st = help_state(p)
    check(st['open'] and st['headingAtTop'] == 'help-the-hebrew-lexicon-strongs-and-bdb' and not app.visible('#search-results'),
          f'clicking a Help result closes search and opens the guide there ({st["headingAtTop"]})')
    p.keyboard.press('Escape')

def help_offline(browser):
    ctx = browser.new_context(viewport={'width': 1600, 'height': 1000})
    ctx.add_init_script(HELP_JS)
    app = App(ctx.new_page(), ignore=is_expected_network_line)
    p = app.page
    app.boot(SW_URL)
    p.evaluate('navigator.serviceWorker.ready')
    p.wait_for_timeout(1500)
    cached = p.evaluate("""async () => {
        for (const n of await caches.keys())
            if (await (await caches.open(n)).match('./USER_MANUAL.md')) return true;
        return false;
    }""")
    check(cached, 'USER_MANUAL.md is precached')
    ctx.set_offline(True)
    p.reload()
    p.wait_for_selector('#loading.hidden', state='attached', timeout=60_000)
    p.click('#reference-panel .panel-help-btn')
    p.click('#reference-help-popover .help-more-link')
    wait_guide_rendered(p)
    st = help_state(p)
    check(st['open'] and st['headingAtTop'] == 'help-the-reference-panel', 'offline: the guide opens and renders at its section')
    ctx.set_offline(False)
    check(app.errors == [], f'offline: no console errors {app.errors[:3]}')
    ctx.close()

def help_load_failure(browser):
    ctx = browser.new_context(viewport={'width': 1600, 'height': 1000})
    ctx.add_init_script(HELP_JS)
    app = App(ctx.new_page(), ignore=lambda m: 'USER_MANUAL.md' in (m.location or {}).get('url', '') or 'USER_MANUAL' in m.text)
    p = app.page
    app.boot()
    p.route('**/USER_MANUAL.md', lambda route: route.abort())
    p.click('#global-help-btn')
    p.click('#global-help-popover .help-more-link')
    p.wait_for_selector('#help-guide .help-guide-retry', timeout=10_000)
    check("couldn't be loaded" in p.text_content('#help-guide .help-guide-status'), 'a failed load says so, with Retry')
    p.unroute('**/USER_MANUAL.md')
    p.click('#help-guide .help-guide-retry')
    wait_guide_rendered(p)
    check(help_state(p)['open'], 'Retry loads the guide')
    check(app.errors == [], f'load failure: no app console errors {app.errors[:3]}')
    ctx.close()

# ---- the app map (docs/Help_Guide_Spec.md Item 10)
def open_guide(p, slug=''):
    p.evaluate(f"window.__help.guide().then(m => m.openHelpGuide('{slug}'))")
    wait_guide_rendered(p)

def click_map_link(p, name):
    """Clicks the first map link for `name` without Playwright scrolling the body to it
    (a map link never scrolls the guide, and the test checks that)."""
    p.evaluate(f"document.querySelector('#help-guide a[data-help-map=\"{name}\"]').click()")
    p.wait_for_timeout(150)

def map_state(p, name):
    return p.evaluate("""(name) => {
        const svg = document.querySelector('#help-guide .help-map-svg');
        const rects = [...svg.querySelectorAll(`.help-map-highlight[data-target="${name}"]`)].map(r =>
            ['x', 'y', 'width', 'height'].map(a => +r.getAttribute(a)));
        const real = [...document.querySelectorAll(`[data-help-target="${name}"]`)]
            .filter(e => !e.closest('.hidden') && e.getBoundingClientRect().width > 0)
            .map(e => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; });
        const dashed = svg.querySelector('.help-map-dashed');
        const key = document.querySelector('#help-guide .help-map-key');
        return {
            viewBox: svg.getAttribute('viewBox'),
            rects, real,
            dashed: dashed ? dashed.dataset.outlined : null,
            keyLabel: key.querySelector('.help-map-key-label')?.textContent || '',
            when: key.querySelector('.help-map-key-when')?.textContent || '',
            showMe: !!key.querySelector('.help-map-show-me'),
        };
    }""", name)

def lines_up(st, tolerance=3):
    return (len(st['rects']) == len(st['real']) > 0 and
            all(abs(a - b) <= tolerance for r, e in zip(st['rects'], st['real']) for a, b in zip(r, e)))

def help_map(app):
    p = app.page
    info = p.evaluate("""async () => {
        const guide = await window.__help.guide();
        const { TARGETS } = await import('./js/help-map.js');
        const manual = await guide.loadManual();
        const slugs = new Set(manual.sections.map(s => s.slug));
        const titles = [];
        const visit = nodes => nodes.forEach(n => { if (n.type === 'link' && n.title.startsWith('map:')) titles.push(n.title.slice(4)); if (n.children) visit(n.children); });
        manual.blocks.forEach(b => (b.inline ? [b.inline] : b.items || []).forEach(visit));
        return {
            titles,
            names: Object.keys(TARGETS),
            badSections: Object.entries(TARGETS).filter(([n, t]) => !slugs.has(t.section)).map(([n]) => n),
            badAnchors: Object.entries(TARGETS).filter(([n, t]) => !document.querySelector(t.anchor)).map(([n]) => n),
        };
    }""")
    names = set(info['names'])
    unknown = sorted(set(t for t in info['titles'] if t not in names))
    check(len(info['titles']) >= 20 and unknown == [], f'every map: title in the manual names a target ({len(info["titles"])} links; unknown {unknown})')
    check(info['badSections'] == [], f'every target\'s section is a manual heading (bad: {info["badSections"]})')
    check(info['badAnchors'] == [], f'every target\'s anchor is in the page (bad: {info["badAnchors"]})')
    html = open(os.path.join(ROOT, 'index.html')).read()
    js = ''.join(open(os.path.join(ROOT, 'js', f)).read() for f in os.listdir(os.path.join(ROOT, 'js')) if f.endswith('.js') and f != 'help-map.js')
    used = set(re.findall(r'data-help-target="([^"]+)"', html)) | set(re.findall(r"helpTarget = '([^']+)'", js))
    check(used - names == set() and len(used) >= 25, f'every data-help-target has a table entry (missing: {sorted(used - names)})')
    check(names - used == set(), f'every table entry is on a real control (unused: {sorted(names - used)})')

    # Layouts: the highlight lines up with the real control.
    def check_lines_up(label, name='markup-pen'):
        open_guide(p, 'reading-scripture')
        top_before = help_state(p)['scrollTop']
        click_map_link(p, name)
        st = map_state(p, name)
        check(lines_up(st), f'{label}: the {name} highlight lines up with the real control ({st["rects"]} vs {st["real"]})')
        check(help_state(p)['scrollTop'] == top_before, f'{label}: a map link doesn\'t scroll the guide')
        check(st['viewBox'] == f'0 0 {p.viewport_size["width"]} {p.viewport_size["height"]}', f'{label}: the map has the window\'s shape')
        p.keyboard.press('Escape')
    check_lines_up('side by side')
    check_lines_up('side by side', 'resize-handles')
    p.click('#layout-toggle-btn'); p.wait_for_timeout(200)
    check_lines_up('stacked', 'tab-language')
    p.click('#layout-toggle-btn'); p.wait_for_timeout(200)
    p.click('#split-toggle-btn'); p.wait_for_timeout(300)
    check_lines_up('split reader on', 'chapter-arrows')
    p.click('#split-toggle-btn'); p.wait_for_timeout(300)
    check_lines_up('split reader off', 'chapter-arrows')
    handle = p.locator('#workspace-resize-handle').bounding_box()
    p.mouse.move(handle['x'] + 2, handle['y'] + 200); p.mouse.down()
    p.mouse.move(handle['x'] - 150, handle['y'] + 200, steps=5); p.mouse.up()
    p.wait_for_timeout(200)
    check_lines_up('after dragging a resize handle', 'tab-plans')

    # Hidden target: no study open, so + Add Note isn't on screen.
    open_guide(p, 'taking-notes')
    click_map_link(p, 'add-note')
    st = map_state(p, 'add-note')
    check(st['rects'] == [] and st['dashed'] == 'anchor' and 'open study' in st['when'] and not st['showMe'],
          f'hidden target: the anchor is outlined dashed, the when note shows, no Show me ({st["dashed"]}, {st["when"][:30]!r})')
    # The key copies the real control: ☆, no ids, inert.
    click_map_link(p, 'bookmark')
    key = p.evaluate("""() => {
        const icon = document.querySelector('#help-guide .help-map-key-icon > *');
        return { text: icon.textContent, real: document.getElementById('bookmark-btn').textContent,
                 ids: icon.querySelectorAll('[id]').length + (icon.id ? 1 : 0), inert: icon.inert,
                 hidden: icon.getAttribute('aria-hidden') };
    }""")
    check(key['text'] == key['real'] == '☆' and key['ids'] == 0 and key['inert'] and key['hidden'] == 'true',
          f'the key shows a copy of the real control, without ids, inert ({key})')
    # Map clicks.
    p.evaluate("""document.querySelector('#help-guide .help-map-target[data-target="tab-related"]')
                    .dispatchEvent(new MouseEvent('click', { bubbles: true }))""")
    p.wait_for_timeout(150)
    check(help_state(p)['headingAtTop'] == 'help-related' and map_state(p, 'tab-related')['rects'],
          'clicking a target on the map scrolls the guide to its section and highlights it')
    p.evaluate("""document.querySelector('#help-guide .help-map-region[data-region="reference"] rect')
                    .dispatchEvent(new MouseEvent('click', { bubbles: true }))""")
    p.wait_for_timeout(150)
    check(help_state(p)['headingAtTop'] == 'help-the-reference-panel', 'clicking the reference panel region scrolls to "The Reference Panel"')
    p.keyboard.press('Escape')

    # Show me: closes the guide, outlines the real control, changes nothing.
    app.navigate(1, 1)
    app.select_verse(1001003)
    before = app_state(p)
    open_guide(p, 'bookmarks')
    click_map_link(p, 'bookmark')
    p.click('#help-guide .help-map-show-me')
    p.wait_for_timeout(100)
    shown = p.evaluate("""() => ({ cls: document.getElementById('bookmark-btn').className,
                                    focus: document.activeElement?.id })""")
    check(not help_state(p)['open'] and 'help-show-me' in shown['cls'] and shown['focus'] == 'bookmark-btn',
          f'Show me closes the guide, outlines the real control and focuses it ({shown})')
    check(app_state(p) == before, 'Show me changes nothing: selection, scroll, reference tab')
    p.wait_for_timeout(1700)
    check('help-show-me' not in p.evaluate("document.getElementById('bookmark-btn').className"), 'the Show me outline goes away')

    # Resize while open; narrow windows use a drawer.
    open_guide(p, 'reading-scripture')
    p.set_viewport_size({'width': 1300, 'height': 900}); p.wait_for_timeout(300)
    check(map_state(p, 'x')['viewBox'] == '0 0 1300 900', 'resizing the window while the guide is open redraws the map')
    check(not p.is_visible('#help-guide .help-guide-map-btn'), 'wide window: no Map button, the map is a column')
    p.set_viewport_size({'width': 1000, 'height': 800}); p.wait_for_timeout(300)
    check(p.is_visible('#help-guide .help-guide-map-btn') and not p.is_visible('#help-guide .help-map'),
          'narrow window: the map column collapses behind a Map button')
    click_map_link(p, 'bookmark')
    st = map_state(p, 'bookmark')
    check(p.is_visible('#help-guide .help-map') and lines_up(st), 'narrow window: a map link opens the drawer, highlight lined up')
    p.keyboard.press('Escape')
    check(help_state(p)['open'] and not p.is_visible('#help-guide .help-map'), 'Escape closes the drawer first')
    p.click('#help-guide .help-guide-map-btn')
    check(p.is_visible('#help-guide .help-map'), 'the Map button opens the drawer')
    p.click('#help-guide .help-map-drawer-close')
    check(not p.is_visible('#help-guide .help-map'), 'the drawer\'s ✕ closes it')
    p.keyboard.press('Escape')
    check(not help_state(p)['open'], 'then Escape closes the guide')
    p.set_viewport_size({'width': 1600, 'height': 1000}); p.wait_for_timeout(300)

    # Reduced motion: no animation.
    p.emulate_media(reduced_motion='reduce')
    open_guide(p, 'bookmarks')
    click_map_link(p, 'bookmark')
    animations = p.evaluate("""() => [...document.querySelectorAll('#help-guide .pulse')].map(e => getComputedStyle(e).animationName)""")
    check(animations and all(a == 'none' for a in animations), f'reduced motion: the map highlight doesn\'t pulse ({animations})')
    p.click('#help-guide .help-map-show-me')
    p.wait_for_timeout(100)
    cls = p.evaluate("document.getElementById('bookmark-btn').className")
    check('help-show-me-steady' in cls and 'help-show-me ' not in cls + ' ', f'reduced motion: Show me is a steady outline ({cls})')
    p.emulate_media(reduced_motion='no-preference')
    p.wait_for_timeout(2100)

def scenario_help(browser):
    ctx = browser.new_context(viewport={'width': 1600, 'height': 1000})
    ctx.add_init_script(HELP_JS)
    app = App(ctx.new_page())
    app.boot()
    help_popover_links(app)
    help_sections_and_contents(app)
    help_rendering(app)
    help_closing_keeps_app(app)
    help_search(app)
    help_map(app)
    check(app.errors == [], f'no console errors {app.errors[:3]}')
    ctx.close()
    help_load_failure(browser)
    help_offline(browser)
    return FAILURES


# ---------------------------------------------------------------- fallback
# Ember without full OPFS. Each mode is shimmed into the page by an init script and
# into the storage worker by prepending it to js/storage-worker.js. The real
# getDirectory is kept as __realGetDirectory, so the test can still look at OPFS
# and prove nothing reached it the shim was meant to keep out.
FALLBACK_MODES = {
    # Older browsers: no OPFS at all.
    'no-opfs': 'delete StorageManager.prototype.getDirectory;',
    # OPFS without createWritable, as in older Safari.
    'no-writable': 'delete FileSystemFileHandle.prototype.createWritable;',
    # getDirectory there but refused, as in some private-browsing modes.
    'opfs-rejects': "StorageManager.prototype.getDirectory = function () { return Promise.reject(new DOMException('The operation is insecure.', 'SecurityError')); };",
}

FALLBACK_STASH_JS = ("self.__realGetDirectory = StorageManager.prototype.getDirectory;"
                     "self.__realCreateWritable = self.FileSystemFileHandle?.prototype.createWritable;")

IDB_CORE_JS = """() => new Promise(resolve => {
    const request = indexedDB.open('ScriptureStudy', 1);
    request.onupgradeneeded = () => request.result.createObjectStore('db');
    request.onsuccess = () => {
        const get = request.result.transaction('db').objectStore('db').get('core');
        get.onsuccess = () => { window.__idbCore = get.result ?? null; resolve(get.result ? get.result.length : 0); };
        get.onerror = () => resolve(-1);
    };
    request.onerror = () => resolve(-1);
})"""

# Sizes of what is really in OPFS, through the stashed getDirectory: { path: bytes }.
REAL_OPFS_JS = """async () => {
    const sizes = {};
    const walk = async (directory, prefix) => {
        for await (const [name, handle] of directory.entries()) {
            if (handle.kind === 'directory') await walk(handle, prefix + name + '/');
            else sizes[prefix + name] = (await handle.getFile()).size;
        }
    };
    await walk(await window.__realGetDirectory.call(navigator.storage), '');
    return sizes;
}"""


class FallbackRun(OfflineRun):
    """A fresh profile with `mode` shimmed into the page and the storage worker."""

    def __init__(self, browser, mode):
        self.mode = mode
        self.shim = FALLBACK_STASH_JS + FALLBACK_MODES[mode]
        self.worker_scripts = 0
        self.translation_bytes = []
        # Firefox serves the worker script from the service worker's cache, where
        # ctx.route can't reach it, and can't reload a routed page offline: there
        # the service worker is blocked and the offline phase skipped.
        self.firefox = browser.browser_type.name == 'firefox'
        self.ctx = browser.new_context(viewport={'width': 1600, 'height': 1000},
                                       service_workers='block' if self.firefox else 'allow')
        self.ctx.add_init_script(SQL_HOOK_JS)
        self.ctx.add_init_script(self.shim)
        self.ctx.route('**/js/storage-worker.js', self.serve_worker)
        self.requests = []
        self.lexicon_requests = []
        self.new_page()
        self.page.on('response', self.count_translation)

    def serve_worker(self, route):
        response = route.fetch()
        self.worker_scripts += 1
        route.fulfill(response=response, body=self.shim + '\n' + response.text())

    def count_translation(self, response):
        if '/data/translations/' in response.url and response.url.endswith('.db') and response.ok:
            try:
                self.translation_bytes.append(len(response.body()))
            except Exception:
                pass

    def state(self):
        return self.page.evaluate("import('./js/db.js').then(db => db.getState('fallback_probe'))")

    def set_state(self, value):
        self.page.evaluate("(value) => import('./js/db.js').then(db => db.setState('fallback_probe', value))", value)
        self.page.wait_for_timeout(2500)  # the worker's write

    def translations(self):
        return self.page.evaluate("import('./js/db.js').then(db => db.getTranslations().map(t => t.abbreviation))")

    def opfs_core_size(self):
        return self.page.evaluate(REAL_OPFS_JS).get('core.db')


# What's in the IndexedDB translation store: { filename: [bytes, sha256] }.
IDB_TRANSLATIONS_JS = """() => new Promise(resolve => {
    const request = indexedDB.open('EmberTranslations', 1);
    request.onupgradeneeded = () => { request.result.createObjectStore('files'); request.result.createObjectStore('sha256'); };
    request.onsuccess = () => {
        const tx = request.result.transaction(['files', 'sha256']);
        const result = {};
        const files = tx.objectStore('files').openCursor();
        files.onsuccess = () => {
            const cursor = files.result;
            if (!cursor) return;
            result[cursor.key] = [cursor.value.byteLength, null];
            cursor.continue();
        };
        const hashes = tx.objectStore('sha256').openCursor();
        hashes.onsuccess = () => {
            const cursor = hashes.result;
            if (!cursor) return;
            (result[cursor.key] ??= [null, null])[1] = cursor.value;
            cursor.continue();
        };
        tx.oncomplete = () => resolve(result);
    };
    request.onerror = () => resolve(null);
})"""


def fallback_mode(browser, mode):
    print(f'-- {mode}')
    run = FallbackRun(browser, mode)
    p = run.page
    run.boot()
    p.wait_for_timeout(1000)
    check(run.worker_scripts >= 1, f'{mode}: the storage worker was served with the shim ({run.worker_scripts})')
    catalog = catalog_entries()
    defaults = ['KJV', 'ASV', 'WEB', 'YLT', 'BSB']

    # Translations are kept in IndexedDB, each with the catalog's SHA-256.
    stored = p.evaluate(IDB_TRANSLATIONS_JS)
    expected = {catalog[a]['filename']: [catalog[a]['size_bytes'], catalog[a]['sha256']] for a in defaults}
    check(stored == expected, f'{mode}: the 5 default translations stored in IndexedDB with their SHA-256 ({sorted(stored or {})})')

    # Saves land in IndexedDB, never in OPFS, and survive a reload.
    run.set_state('first')
    check(p.evaluate(IDB_CORE_JS) > 1_000_000, f'{mode}: core.db saved to IndexedDB')
    run.translation_bytes.clear()
    run.reload()
    check(run.state() == 'first', f'{mode}: a save survives a reload')
    check(run.translations() == defaults, f'{mode}: the 5 default translations open ({run.translations()})')
    check(run.translation_bytes == [], f'{mode}: a later launch downloads no translation ({len(run.translation_bytes)} requests)')

    # Restore: back up 'backup', change it to 'later', restore, reload.
    run.set_state('backup')
    p.evaluate(IDB_CORE_JS)
    run.set_state('later')
    restored = p.evaluate("""async () => {
        const db = await import('./js/db.js');
        try { await db.restoreCoreDb(window.__idbCore); return 'ok'; } catch (e) { return String(e); }
    }""")
    p.wait_for_timeout(1000)
    run.reload()
    check(restored == 'ok' and run.state() == 'backup', f'{mode}: restore replaces the data ({restored}, {run.state()!r})')
    if mode == 'no-writable':
        fallback_restore_refused(run)

    # Add a translation through the same call as the shelf, and Remove it.
    added = p.evaluate("""async (entry) => {
        const db = await import('./js/db.js');
        try { await db.addTranslation(entry); return 'ok'; } catch (e) { return e.message; }
    }""", catalog['Darby'])
    check(added == 'ok', f'{mode}: Add translation works ({added})')
    p.wait_for_timeout(2500)
    run.translation_bytes.clear()
    run.reload()
    check('Darby' in run.translations() and run.translation_bytes == [],
          f'{mode}: an added translation opens after a reload, not downloaded again ({run.translations()})')
    p.evaluate("import('./js/db.js').then(db => db.removeTranslation(5))")
    p.wait_for_timeout(2500)
    run.reload()
    check('Darby' not in run.translations() and 'darby.db' not in p.evaluate(IDB_TRANSLATIONS_JS),
          f'{mode}: a removed translation is gone, file and all')

    # A changed translation is replaced, from IndexedDB's stored SHA-256.
    new_asv = edited_copy(os.path.join(TRANSLATIONS_DIR, 'asv.db'), 'asv-fallback.db',
                          "UPDATE verses SET text = 'zzupdated ' || text WHERE book = 43 AND chapter = 3 AND verse = 16")
    UpdateRun.route_catalogs(run, translations={'asv.db': new_asv})
    p.route('**/data/translations/asv.db', lambda route: route.fulfill(status=200, body=new_asv))
    run.reload()
    updated = p.evaluate(UPDATE_CHECK_JS)
    check(updated == ['translations/asv.db'] and p.evaluate(IDB_TRANSLATIONS_JS)['asv.db'] == [len(new_asv), sha256_of(new_asv)],
          f'{mode}: a changed translation is replaced in IndexedDB ({updated})')
    run.reload()
    check(p.evaluate(UPDATE_CHECK_JS) == [], f'{mode}: and not fetched again')
    p.unroute('**/data/translations/asv.db')
    UpdateRun.route_catalogs(run)

    real_opfs = p.evaluate(REAL_OPFS_JS)
    check(real_opfs == {}, f'{mode}: nothing written to OPFS ({real_opfs})')
    run.check_no_errors(f'{mode} online')

    # Offline, served by the service worker: the reader still works.
    if run.firefox:
        print(f'  skip {mode}: offline phase (Chromium only, see FallbackRun)')
        run.close()
        return
    expected_state = run.state()
    run.worker_ready()
    run.ctx.set_offline(True)
    p.reload()
    p.wait_for_selector('#loading.hidden', state='attached', timeout=60_000)
    p.wait_for_selector('#reader-pane-a .verse', timeout=30_000)
    check(run.state() == expected_state, f'{mode}: offline, the saved data loads ({run.state()!r})')
    check(run.translations() == defaults, f'{mode}: offline, every translation opens ({run.translations()})')
    run.app.navigate(43, 3)
    p.click('#reader-pane-a .pane-book-btn')
    p.click('#translation-row .translation-btn:has-text("ASV")')
    p.keyboard.press('Escape')
    check('zzupdated' in p.inner_text('#reader-pane-a .verse[data-verse-id="43003016"]'),
          f'{mode}: offline, the updated ASV shows')
    run.check_no_errors(f'{mode} offline')
    run.close()


def fallback_restore_refused(run):
    """A non-empty OPFS core.db (left from when the browser could write OPFS) would be
    read over a restore written to IndexedDB, so the restore must refuse."""
    p = run.page
    opfs_core = """async (action) => {
        const root = await window.__realGetDirectory.call(navigator.storage);
        if (action === 'remove') return root.removeEntry('core.db');
        const handle = await root.getFileHandle('core.db', { create: true });
        const writable = await window.__realCreateWritable.call(handle);
        await writable.write(new Uint8Array(4096).fill(1));
        await writable.close();
    }"""
    p.evaluate(opfs_core, 'write')
    refused = p.evaluate("""async () => {
        const db = await import('./js/db.js');
        try { await db.restoreCoreDb(window.__idbCore); return 'ok'; } catch (e) { return String(e); }
    }""")
    p.evaluate(opfs_core, 'remove')
    p.wait_for_timeout(500)
    run.reload()
    check(refused != 'ok' and 'OPFS' in refused and run.state() == 'backup',
          f'no-writable: restore refuses while a non-empty OPFS core.db would be read instead ({refused}, {run.state()!r})')


def fallback_backups_across_stores(browser):
    """A backup made where core.db lives in IndexedDB restores where it lives in
    OPFS, and the other way round, through the real Backup & Restore flow."""
    os.makedirs(SCRATCH, exist_ok=True)
    for source_mode, target_mode in ((None, 'no-writable'), ('no-writable', None)):
        label = f'{source_mode or "OPFS"} → {target_mode or "OPFS"}'
        path = os.path.join(SCRATCH, 'fallback-backup.db')
        source = FallbackRun(browser, source_mode) if source_mode else OfflineRun(browser)
        source.boot()
        source.page.evaluate("""() => import('./js/db.js').then(db => {
            db.setState('fallback_probe', 'from the backup');
            db.saveNote('zzcrossstore note', [{ verseStart: 43003016 }], [], null);
        })""")
        make_backup(source.page, path)
        source.close()

        target = FallbackRun(browser, target_mode) if target_mode else OfflineRun(browser)
        target.boot()
        target.page.evaluate("import('./js/db.js').then(db => db.setState('fallback_probe', 'before restore'))")
        target.page.wait_for_timeout(2500)
        restore_backup(target, path)
        p = target.page
        value = p.evaluate("import('./js/db.js').then(db => db.getState('fallback_probe'))")
        notes = p.evaluate("import('./js/db.js').then(db => db.getNotesForVerse(43003016).map(n => n.body))")
        check(value == 'from the backup' and any('zzcrossstore' in body for body in notes),
              f'{label}: the backup restores ({value!r}, {len(notes)} note(s) on John 3:16)')
        target.reload()
        value = p.evaluate("import('./js/db.js').then(db => db.getState('fallback_probe'))")
        check(value == 'from the backup', f'{label}: and is still there after another launch ({value!r})')
        if target_mode:
            check(p.evaluate(REAL_OPFS_JS) == {}, f'{label}: restored into IndexedDB, not OPFS')
        target.check_no_errors(label)
        target.close()
        os.remove(path)


def scenario_fallback(browser):
    for mode in FALLBACK_MODES:
        fallback_mode(browser, mode)
    fallback_backups_across_stores(browser)
    return FAILURES


BROWSER_SCENARIOS = {'offline': scenario_offline, 'lexicon': scenario_lexicon,
                     'storage': scenario_storage, 'boots': scenario_boots,
                     'controls': scenario_controls,
                     'translations': scenario_translations, 'updates': scenario_updates,
                     'help': scenario_help, 'fallback': scenario_fallback}


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__); sys.exit(2)
    if args[0] == 'dbcompare':
        failures = scenario_dbcompare(args[1], args[2])
        print(f'\n{len(failures)} failure(s)'); sys.exit(1 if failures else 0)

    server = start_server()
    try:
        with sync_playwright() as pw:
            browser = (pw.firefox if os.environ.get('EMBER_BROWSER') == 'firefox' else pw.chromium).launch()
            if args[0] in BROWSER_SCENARIOS:
                print(f'== {args[0]}')
                failures = BROWSER_SCENARIOS[args[0]](browser)
                browser.close()
                print(f'\n{len(failures)} failure(s)')
                sys.exit(1 if failures else 0)
            ctx = browser.new_context(viewport={'width': 1600, 'height': 1000})
            app = App(ctx.new_page())
            app.boot(SW_URL if args[0] == 'sw' else URL)
            print(f'== {args[0]}')
            if args[0] == 'sw':         failures = scenario_sw(app)
            elif args[0] == 'popovers': failures = scenario_popovers(app)
            elif args[0] == 'smoke':    failures = scenario_smoke(app)
            elif args[0] == 'indicators': failures = scenario_indicators(app)
            elif args[0] == 'info':       failures = scenario_info(app)
            elif args[0] == 'notes':      failures = scenario_notes(app)
            elif args[0] == 'hebrew':     failures = scenario_hebrew(app)
            elif args[0] == 'export':     failures = scenario_export(app)
            elif args[0] == 'dbsnapshot': failures = scenario_dbsnapshot(app, args[1])
            else: print('unknown scenario'); sys.exit(2)
            for e in app.errors:
                print('  ERROR ' + e)
            failures += app.errors
            browser.close()
    finally:
        server.terminate()
    print(f'\n{len(failures)} failure(s)')
    sys.exit(1 if failures else 0)


if __name__ == '__main__':
    main()
