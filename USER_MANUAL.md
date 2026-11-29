# Ember Bible Study — User Manual

---

## What is Ember?

Ember is a Bible study app that runs in your browser or as an installed desktop app. It contains six full Bible translations (five installed at first, one more a click away), original-language (Hebrew/Greek) word study tools, cross-references, reading plans, and a complete note-taking system — with no account, no subscription, and no internet connection required after the first load. Everything you write stays on your device. Nothing is sent anywhere.

---

## Getting Started

### Installing the app

Ember is a Progressive Web App. Most desktop browsers will offer to install it — look for an install icon in the address bar, or check your browser's menu for an "Install" option. Once installed, Ember opens in its own window without browser chrome, just like a native app.

If you'd rather not install it, it works just as well in a browser tab.

### First launch

The first time Ember loads, it downloads the core database and the five default translations (roughly 60–65 MB total) and saves them to your device. After that, everything runs locally. Original-language data for the Language tab (about 64 MB) and the Hebrew lexicon (about 4 MB) download once, quietly in the background, a moment after that first launch finishes, so they don't slow the launch down. If you open the Language tab while it's still arriving, the tab says so and fills in when it's done. If you were offline for that moment, it downloads the next time you're connected, and until then the Language tab tells you it's waiting. Psalm titles that come from this data simply don't appear until it has arrived.

When a corrected version of a translation or of the original-language data is published, Ember fetches it quietly in the background the next time you open it while online, and uses it from the time after that. Your notes are never touched by this.

You'll land on Genesis 1 with empty study panels on the left. The loading screen disappears when the app is ready.

### Getting help

Each panel has a [**?** button](#getting-help "map:notes-help") with a short list of what that panel does. **More in the guide →** at the bottom opens this manual inside Ember at the panel's section; the [**?** next to the search bar](#getting-help "map:global-help") opens it at the top. Its contents are down the left side, and a map of Ember as it's laid out right now is on the right (behind a **Map** button in a narrower window): a link with a dotted underline, like [the pen](#marking-up-verses "map:markup-pen"), shows where that control is, and **Show me** points at the real one. **✕**, **Escape** or a click outside the guide closes it, leaving everything as it was. You can also search it from the search bar (see [Search](#search)). It works offline, like the rest of Ember.

---

## Reading Scripture

### The layout

The screen is split into two halves. The right side is the reader. The left side holds your study panels — notes on the left, reference beside them. You can drag [the handles](#the-layout "map:resize-handles") between them to resize any of the three, and click the [**⇅** button](#the-layout "map:layout-toggle") in the notes panel header to stack notes above reference instead (**⇆** puts them side by side again). Ember remembers which you chose.

Ember is built for a desk: a large screen, a keyboard, and a mouse or trackpad. On a phone it shows a notice saying so first; **Continue anyway** opens it regardless, and the notice won't appear again on that phone.

### The reader header

At the top of the reader you'll find, from left to right:

- [**Split reader**](#reading-in-two-panes-side-by-side "map:split-reader") (the two-rectangle icon) — opens a second reading pane alongside the first, so you can read two passages (or two translations) at once. Click again to close it.
- [**One verse per line**](#the-reader-header "map:verse-lines") (the lines icon) — starts each verse on its own line instead of running them together as paragraphs, in both panes. Click again to go back. Ember remembers the choice. This is one verse per line, not the poetic line breaks of a printed Bible, which these translations don't carry.
- [**Markup tools**](#marking-up-verses "map:markup-pen") (the pen icon) — opens a strip of highlight colors, underline styles, and a circle tool for marking up a selected verse or range. See [Marking Up Verses](#marking-up-verses).
- [**☆ Bookmark**](#bookmarks "map:bookmark") — bookmarks the selected verse, or shows your bookmark list if nothing is selected. See [Bookmarks](#bookmarks).
- [**? Help**](#getting-help "map:reader-help") — a quick reference popover for the reader.
- [**⚙ Settings**](#the-reader-header "map:reader-settings") — adjust the size of the Scripture text in both panes; **Reset** puts it back.

### Switching translations

Each reading pane's top row reads like "KJV Genesis 1 ‹ ›". Click ["KJV Genesis 1"](#the-bookchapter-selector "map:book-button") to open the selector — it opens with a row of translation buttons (KJV, ASV, WEB, YLT, BSB) across the top. Click one to switch that pane to that translation without leaving your current chapter. If you're using split reader, each pane keeps its own translation independently.

### Adding and removing translations

The [**+**](#adding-and-removing-translations "map:translation-shelf") at the end of the translation row opens your Translations shelf: every translation Ember offers, with a line about each and its size.

- **Add** downloads a translation (about 8 MB each) and puts it in the row. Ember checks the file before using it. Darby starts on the shelf rather than installed.
- **Remove** takes one off your device to free the space. Your notes, highlights and bookmarks are tied to verses, not translations, so they're untouched, and you can add it back any time. A pane that was showing it switches to KJV at the same chapter.
- **KJV is always installed**, so every pane has something to fall back to.
- **Restore default translations** appears if you've removed any of the five defaults, and brings them all back.

Adding needs an internet connection; reading and removing don't. Offline, the shelf lists what you have and says so.

If you restore a backup made on another computer, you keep every translation this one already has, and any extra ones the backup lists download the next time you're online.

### Reading in two panes side by side

Click the split-reader icon in the reader header to open a second pane. Each pane navigates and switches translations independently — a common use is the same chapter in two translations, or two different passages, side by side. Click the icon again to close the second pane.

The pane you last clicked in is the active one. With two panes open it has a faint outline round its edge, and the reference panel describes what it shows.

### The chapter title

Above each chapter's text (and above a Psalm's title) is a quiet title line, such as "JOHN 3". Its two parts can be clicked separately: [the book name](#the-chapter-title "map:chapter-title") opens **Book** in the [Info tab](#info), and the chapter number opens **Chapter**. Whichever you clicked gets the same outline as a selected verse, so you can see what Info is describing. Clicking either clears any verse selection; clicking a verse, or in the margin, moves off it again. To go somewhere else, use the translation and chapter button at the top of the pane, as before.

### Navigating chapters

Click [**‹**](#navigating-chapters "map:chapter-arrows") to go back one chapter, **›** to go forward. At the end of a book, the arrows cross into the next or previous book automatically. At Genesis 1, the back arrow does nothing. At Revelation 22, the forward arrow does nothing.

Your reading position is saved automatically. When you reopen Ember, you'll return to where you left off.

### The book/chapter selector

Click the translation and chapter at the top of a pane (e.g. "KJV Genesis 1") to open the selector. It covers the workspace with a translation row at top, then all 66 books organized by testament and genre:

**Old Testament:** Law · History · Poetry & Wisdom · Prophecy

**New Testament:** Gospels · Epistles · Apocalyptic

Books appear as abbreviation buttons — hover over one to see the full name. Click a book to see its chapter grid, then click a chapter number to navigate there. The overlay closes automatically.

To close without navigating, click anywhere outside the overlay or press **Escape**.

---

## Selecting Verses

Click any verse in the reader to select it. The verse gets a subtle background highlight and a brief gold glow as it selects.

To select a range of verses, click the first verse, then **Shift+click** the last verse in the same pane — every verse in between is selected too. Clicking a different verse (without Shift) moves the selection and collapses it back to one verse.

**Clicking inside the notes or reference panel does not clear your selection.** You can move between the panels and the reader freely without losing it. The selection clears when you click in the header or anywhere else outside the two panels.

### Note and bookmark dots

If a verse has notes attached to it, a small gold dot appears under its verse number. Hover over it to see how many notes there are. A bookmarked verse gets a green dot there too; hover over it to see the bookmark's label.

---

## Marking Up Verses

Select a verse or range, then click [the pen icon](#marking-up-verses "map:markup-pen") in the reader header to open the markup strip: five highlight colors, two underline styles (solid and wavy), and a circle tool.

Click any tool to apply it to your current selection. Clicking the same tool again on the same range removes it; clicking a different color of the same type (highlight or underline) replaces it. The markup strip stays open across sessions until you close it again by clicking the pen icon.

---

## Bookmarks

Click the [**☆** button](#bookmarks "map:bookmark") in the reader header to bookmark the currently selected verse. A small prompt lets you add an optional label before saving.

If the selected verse is already bookmarked, clicking **☆** removes the bookmark immediately.

With no verse selected, clicking **☆** instead opens your bookmark list. Click any bookmark to jump to that verse, or click the **✕** next to it to remove it.

---

## Taking Notes

### How notes work

Notes belong to studies. Before you can add a note, you need a study open. Think of a study as a named document that holds a collection of notes — you might have one for a sermon series, one for a book you're working through, or one for a topic you're exploring.

### Creating a study

Click the [**+** button](#creating-a-study "map:new-study") in the notes panel tab bar. A new study called "Untitled Study" opens immediately in a tab.

### Adding a note

With a study open, click the [**+ Add Note** button](#adding-a-note "map:add-note") at the bottom of the study document. A new blank note appears and focuses automatically.

If you have a verse (or a verse range) selected when you click Add Note, the note is anchored to that selection — the reference appears as a chip above the note body (e.g. "John 3:16" or "John 3:16-17" for a range). If no verse is selected, the note is created without an anchor.

### Writing and editing

The note body is a plain text area. Just click and type. Notes save automatically 800 milliseconds after you stop typing — you don't need to press anything.

### Attaching verses to existing notes

When you have a verse selected, a [small **+** button](#attaching-verses-to-existing-notes "map:attach-verse") appears next to the anchor chips on every note in the open study. The button is labeled with the verse reference. Click it to attach that verse to the note as an additional anchor.

Clicking any anchor chip on a note navigates the reader to that verse.

### Removing verses from a note

Each anchor chip has a small **✕**. Click it to detach that verse (or range) from the note. The note itself and its text are untouched; only the link to that passage is removed. A note can be left with no anchors at all.

### Deleting a note

Click **Delete** in the note footer. You'll be asked to confirm.

---

## Using Tags

Each note has a tag area in its footer. Click the [**Add tag…** field](#using-tags "map:tag-field") and start typing.

As you type, a dropdown shows matching tags from your existing tag library (up to 8 suggestions, filtered to exclude tags already on this note). Use **↑ / ↓** to move through the list, **Enter** to apply, or **Escape** to dismiss. You can also click any suggestion directly.

If you type a tag that doesn't exist yet and press **Enter**, it's created. Tags are always stored in lowercase.

Tags appear as green-tinted chips on the note. Click a tag's name to open a tag view for that tag. Click the small **✕** on a chip to remove the tag from this note — the tag stays in your library for reuse on other notes.

---

## Studies

### The All Studies view

Click the [**All Studies** tab](#the-all-studies-view "map:all-studies") (the permanent leftmost tab in the notes panel) to see all your studies. Each row shows the study name, how many notes it contains, and when it was last modified. Studies are sorted by most recently modified first.

Click a study to open it. If it's already open in a tab, you'll switch to that tab.

### Renaming a study

The study title at the top of the document is editable — click it and type. The tab label updates as you type.

### Exporting a study to read, print or share

Click [**Export**](#exporting-a-study-to-read-print-or-share "map:export-study") at the right end of the study's title line. Ember saves the study as a web page (an `.html` file) that opens in any browser, without Ember. Each note shows the verses it's attached to, quoted in the translation your reader is showing, then your note and its tags. From the browser you can print it or save it as a PDF. A note attached to more than 30 verses (a whole chapter, say) names the passage instead of quoting it.

This is a copy for reading, not a backup: Ember can't restore from it. To export every study at once, use **Export Readable Copy** in Settings → Backup & Restore.

### Closing a study tab

Click the **✕** on the tab. This doesn't delete the study — it just closes the tab. You can reopen it from All Studies.

### Deleting a study

In the All Studies view, hover over a study to reveal the **✕** delete button on the right. Click it and confirm. Deleting a study permanently deletes all of its notes.

---

## The Reference Panel

The reference panel sits beside the notes panel (or below it, if you've stacked them). It has five tabs: [**Info**](#info "map:tab-info"), [**Tags**](#tags "map:tab-tags"), [**Related**](#related "map:tab-related"), [**Language**](#language "map:tab-language"), and [**Plans**](#plans "map:tab-plans"). Whichever tab you had open is open again the next time you start Ember.

Selecting a verse leaves the open tab alone. To have a particular tab come up every time you select a verse instead, choose it under [the panel's **⚙**](#the-reference-panel "map:reference-settings") → Default tab; **Keep** (the default) leaves the tab as it is.

Info always describes what the reader shows; see below. Tags, Related and Language need a selected verse: without one, each says "Select a verse to see…". Plans doesn't depend on a selection — see below.

### Info

Info answers "what am I reading?" It has [three sections](#info "map:info-sections") for the active pane: **Translation**, **Book** and **Chapter**. Each one's header shows its name and a one-line summary, so the tab is useful with everything folded:

- **Translation**: the abbreviation, its full name, year and license; open, a note about it: who made it and from what, its style and what it's good for, and what to know about this version in Ember.
- **Book**: the name and genre, and when it was written and by whom; open, its author, date, readers and setting, its purpose, a summary, key themes and an outline, then its testament and number of chapters. Click a part of the outline to go to its first chapter. So far only some books have these notes (Genesis, Psalms, Isaiah, John, Romans and Hebrews); the rest show their genre, testament and chapters.
- **Chapter**: the book and chapter and the first line of its 1611 summary (below); open, the whole summary, the people, peoples and places named in it, its number of verses, any headings, and your notes on the selected verse.

What you've selected in the reader decides which section is open, and folds the other two:

- Nothing selected, a verse or range, or [the chapter number](#the-chapter-title) clicked: **Chapter**. With a verse selected, its notes are listed there, with their text, tags, and a button to open the parent study.
- The book name clicked: **Book**.
- The pane switched to another translation: **Translation**. A selected verse stays selected.
- Another chapter: **Chapter**, describing it.

You can also open or fold any section yourself by clicking its header, and have more than one open. A section only shows what Ember has for it: a field with nothing in it is left out.

**People, peoples and places.** Chapter lists the people, peoples and places the chapter names, in the order they first appear, from STEPBible's list of proper names (TIPNR). Each is called what the chapter calls them: "Abram" in Genesis 12, "Abraham" from Genesis 17. Hover over a name to see who they are, in a sentence from STEPBible ("Aaron was Moses' older brother and served as the first high priest of Israel."), any other name they go by, and where they first appear in the chapter; click it to bring that verse into view. People who share a name are kept apart, so the Zechariah of 2 Chronicles 24 isn't the one in Luke 1. A long list shows its first 24 names, with "N more" for the rest. People the text doesn't name aren't listed.

**Peoples** are tribes, nations and clans: the Amorites, the Levites, the Philistines, and words like "Canaanite" or "Jew" (hover to see whom they're named after). Some names are both a man and the people descended from him. "Israel" is Jacob and the nation; "Judah", "Benjamin" and the other tribes are a son of Jacob and his tribe; "Esau" is also Edom. STEPBible's list doesn't say which a verse means, so these are always under Peoples, even where the man himself is meant (Jacob in Genesis 32), and hovering says it could be either.

The summaries and these lists come in a small file Ember downloads soon after it first starts. Until it has, for instance on a first start without a connection, Chapter leaves them out.

The WEB is shown verse-only, so its headings — Psalm 119's Hebrew letters (ALEPH, BETH…), the speakers in the Song of Songs (Beloved, Lover, Friends), and the five books of the Psalms — aren't in the reading text. When the pane shows the WEB, the Info tab lists the chapter's headings and where each falls, such as "BETH — before 119:9".

#### Book and translation notes

The notes on each translation and book are written for Ember, and are drafts: someone qualified still has to check them. Until they have, each is marked [**Draft · not yet reviewed**](#book-and-translation-notes "map:info-draft"); once checked, the mark names who checked it and when. Click the mark to open this note.

Where a book's author or date is disputed, the notes give the traditional view and say plainly what's disputed and why, without taking a side: Genesis says that many scholars see the Law as compiled from earlier sources, Isaiah that many date chapters 40–66 after the exile, and Hebrews that its author is unknown. Quotations of scripture in them are from the KJV.

Corrections reach Ember by itself: the notes come in the same small file as the chapter summaries, which Ember replaces in the background when a new one is published.

#### The 1611 chapter summaries

The 1611 King James Bible printed a short summary at the head of every chapter, and Chapter shows it as a quotation: "1 Christ teacheth Nicodemus the necessity of regeneration. 14 Of faith in his death. 16 The great love of God towards the world…". The numbers are the verses each part is about, and each starts a line of its own; click one to bring that verse into view. These are the 1611 translators' words, not Ember's, and the summaries of 1611 read some Old Testament passages as speaking of Christ and the Church (Song of Solomon 2: "The mutual love of Christ and his Church"), as Christians of their day did.

**What was changed: the spelling, and the apostrophes.** "loue" is shown as "love", "Iohn" as "John", "vnbeliefe" as "unbelief": u and v, i and j, y and i, a final or doubled letter, a printer's mark for a dropped m or n. The 1611 printed possessives without an apostrophe ("Dauids confidence in Gods grace"), so Ember adds one: "David’s confidence in God’s grace". Only to a possessive, never a plural: "strange gods" and "he casteth lots" stay as they are. Each change comes from a fixed list, mostly taken from how the 1769 edition (the King James text Ember shows) writes the same word in the verses. The words, their order and the rest of the punctuation stay as printed, and so do "-eth" endings. Where "fathers" or "kings" could be either a plural or a possessive, it's left as printed. A word the list doesn't cover is left as printed. Four obvious slips in the transcription or the print ("miraracles" for miracles) are put right in the modern spelling only.

**Original spelling.** Click [**spelling modernized**](#the-1611-chapter-summaries "map:summary-spelling") under a summary to see it as printed in 1611; click **1611 spelling** to come back. Ember remembers which you chose. Clicking [**1611 King James Bible**](#the-1611-chapter-summaries "map:summary-label") opens this note.

**Hard words** whose meaning has changed or dropped out of use keep their place and get a dotted underline; hover for the meaning: "humane" (human), "prelation" (preference), "no let" (no hindrance). The list of these is short and kept by hand, and hasn't yet been checked by a scholar.

**Square brackets** mark the only words Ember adds. Proverbs 11 to 24 have no summary of their own in the 1611; the note at Proverbs 10 covers them, so they show it, beginning "[From Proverbs 10:]".

The summaries come from Lou Burnard's transcription of the 1611 King James Bible ([github.com/lb42/KJV_1611](https://github.com/lb42/KJV_1611)), made from the page images at kingjamesbibleonline.org.

### Tags

Shows two groups of chips for the selected verse:

- **Topics** — system-assigned topics from the database (lighter styling)
- **Your Tags** — tags you've applied via notes on this verse

Clicking any chip opens a tag view for that topic or tag.

### Related

Shows cross-references for the selected verse — other passages that speak to the same theme, event, or wording. If nothing meets the default relevance bar, you'll see a note saying so, with a **Show all** button underneath if a longer tail of lower-confidence references exists. Clicking **Show all** re-lists every reference, grouped into collapsible sections by book. Click any reference to jump to it.

### Language

Shows the original Hebrew or Greek text for the selected verse (or verses, for a range selection), word by word, with an English gloss under each word. Words that read naturally as one phrase in English (like "the Word") are grouped into a single row.

Tap any row to open a card beneath it with that word's original-language spelling, its English meaning in this verse, its Strong's number, and its grammar code — without leaving your place in the verse. Only one card is open at a time; tapping a different row (or the same one again) closes it.

Tap **Click for more** on a word for its dictionary form (lemma), transliteration, and a plain-English breakdown of its grammar. At the bottom, **Show Lexicon** opens the word's dictionary entry. If the entry opens below the bottom edge of the panel, the panel glides up to show it.

**All occurrences** lists everywhere the Bible uses the same word in the same sense, counted by book (Genesis 11, Exodus 1, …). Tap a book to see its verses, each with how the word is translated there; ×2 means it appears twice in that verse, and the verse you're studying is marked *this verse*. A long book shows 100 verses at a time. Tap a verse to see it in the reader; the card stays open, so you can keep going down the list. "Same sense" follows STEPBible's numbering: אֱלֹהִים meaning "God" and אֱלֹהִים meaning "gods" are counted separately.

#### The Greek lexicon

The Greek lexicon (Abbott-Smith, for New Testament words) is laid out as an outline like the Hebrew one: numbered senses, with lettered ones indented beneath them. Its New Testament references are links that open the verse the same way. Its Old Testament references stay plain text: Abbott-Smith cites the Greek Septuagint, whose book names and verse numbers often differ from English Bibles (its "1 Kingdoms" is 1 Samuel, and most of its Psalms are numbered one lower).

#### The Hebrew lexicon: Strong's and BDB

The Hebrew lexicon shows two dictionaries, one under the other:

- **Strong's** is the simpler one, and every Hebrew word has an entry. It gives the word's meaning, where it comes from (**Derivation**), and **KJV translates as**: the English words the King James Version uses for it. Those are translations, not definitions, so they show the range of ways the word was rendered.
- **Brown-Driver-Briggs** (BDB) is the fuller scholarly dictionary, laid out as a numbered outline of the word's senses. The copy Ember uses is a volunteer transcription that is still in progress, so most entries are abridged: they carry BDB's definitions and outline, but not yet all of its references and word history. A short note under an entry says so. A few foreign words BDB prints in Arabic, Syriac or Ethiopic weren't typed in; those show as **[Arabic]** and so on.

One Strong's number sometimes covers more than one BDB entry; אַתָּה ("you") covers five. The most common one in the Hebrew Bible is shown in full, and the others are listed below it as one line each; tap a line to open it. That order is only how often each entry occurs across the whole Bible. Neither dictionary says which entry applies in the verse you're reading, so Ember doesn't mark one.

The scripture references in a BDB entry are links: tap one to open that verse in the reader. The verse is outlined for a moment but not selected, so the entry you're reading stays open. BDB numbers verses as the Hebrew Bible does, which sometimes differs from English Bibles (BDB's Joel 4:6 is Joel 3:6 in English, and in a Psalm with a title the verse numbers are often one or two higher). Ember converts each reference to the English number, so you land on the verse BDB meant. A few references that the transcription got wrong aren't links.

**To get back** to the verse you were studying, tap its reference at the top of the Language tab (for example **Exodus 13:4**). The reader returns to it, still selected, and your place in the Language tab stays as it was. This works the same after following a Greek lexicon reference or one of a word's occurrences.

A word built from pieces has its Lexicon link for the word itself, not for its prefix or suffix (the anatomy already explains those). A few rows that hold two words have a link for each. The Hebrew lexicon downloads in the background like the rest of the Language tab's data; if you tap **Show Lexicon** before it has ever arrived and you're offline, the card says so and the rest of it keeps working.

#### Reading the Hebrew

**Hebrew words are often built from pieces.** A single printed Hebrew word can carry a little word on the front ("and", "in", "the") and a pronoun on the end ("his", "them"): בְּרֵאשִׁית is "in" + "beginning", and וַיֹּאמֶר is "and" + "he said". For a word like this, **Click for more** shows its *anatomy*: one block per piece, in reading order, each with the piece's Hebrew, whether it's a **Prefix**, the **Word** itself, or a **Suffix**, what that piece means in this verse, and a plain-English breakdown of its grammar. If a piece's usual meaning differs from how it's used here, a small "General usage" line says so (בַּ is usually "in", but here "with the"). A few rows hold two written words at once; those show one group of pieces under each word.

The grammar descriptions for Hebrew verbs are deliberately careful. A Hebrew verb form doesn't fix its time on its own, so you'll read "usually past" or "often future or present … context decides" rather than a flat "past tense" or "future tense". Stems such as Piel or Hiphil are described by what they *often* do, not by a single label.

**Aramaic.** Parts of Daniel and Ezra (and one verse of Jeremiah) are written in Aramaic, not Hebrew. Those words show a small **Aramaic** label under their grammar code.

**Written vs. read (Ketiv and Qere).** In about 1,300 places the Hebrew text is read aloud one way (the *Qere*) while the consonants on the page spell something else (the *Ketiv*). Ember shows the reading, and for these words **Click for more** adds a **Written (Ketiv)** line with the written form and a note saying whether the difference changes the meaning or is only a matter of spelling.

**Other manuscripts.** Ember's Hebrew follows the Leningrad Codex, the oldest complete Hebrew Bible. Where another important source reads a word differently in a way that changes the meaning, **Click for more** names the source and shows its reading: in Psalm 22:16, for example, the Dead Sea Scrolls read כָּאֲרוּ "they dug" where Leningrad has כָּאֲרִי "like a lion". The sources are the Aleppo Codex, the Cairo Codex, the Dead Sea Scrolls, the Ben Chaim edition, BHS (the standard printed edition), and the scribes' own traditions. Differences only in accents or vowel marks aren't shown.

**Words not in the Hebrew.** A few words aren't in any Hebrew manuscript: they are supplied from the Greek Septuagint, where translators follow it (Genesis 4:8, "Let us go into the field"), or restored from a parallel passage (Joshua 21:36–37). Their English is in *italics*, and the card says where they come from.

A small **†** after a word's English means its card has one of these notes, or a Ketiv line.

### Plans

The Plans tab has two sub-tabs: **Reading Plans** and **Study Templates**. Neither depends on a verse selection.

**Reading Plans** comes pre-loaded with three plans (M'Cheyne's one-year plan and two Bible-in-a-year plans — canonical and chronological order). Click a plan to open its detail view: a **Continue →** button, a day-by-day list (☑ completed, ▶ current, ○ upcoming — click any day to jump straight to it), and Restart/Delete at the bottom. A bundled plan you delete stays deleted: Ember won't reinstall it the next time it starts. To get one back, click **Restore bundled plans** at the bottom of the list (it appears only while one is missing). It comes back fresh, at Day 1, and needs an internet connection.

Opening a day activates a bar at the very top of the screen showing the plan's title and today's passage(s). Use **◀ Prev** / **Next ▶** to move between passages within the day, which roll over into **Prev Day** / **Next Day** at the ends. Click **✕** on the bar to close it — your progress is saved, and you can resume anytime from the Plans tab.

You can also import your own plan as a JSON or CSV file with the **Import** button.

**Study Templates** offers three ready-made structures — Inductive Study, Word Study, and Passage Overview. Click one, name your study, and it opens as a new study tab, pre-filled with that template's structure.

---

## Search

[The search bar](#search "map:search-bar") is centered at the top of the screen.

Click into it to see the prefix shortcuts panel. Start typing (at least 2 characters) to run a search. Results appear in a dropdown below the bar, grouped into sections: **Scripture**, **Notes**, **Studies**, **Tags**, **Bookmarks**, and **Help**.

- **Scripture result** — navigates to that verse and selects it (searches your currently active translation)
- **Note result** — navigates to the note's verse and opens its study in a tab
- **Study result** — opens the study in a tab
- **Tag result** — opens a tag view tab
- **Bookmark result** — navigates to that bookmark
- **Help result** — opens this guide at that section. Without a prefix, Help results come from the guide's headings only; `h:` searches its text too

Scripture and notes search match whole words, so **love** finds "love" but not "glove" or "beloved". Every word you type must appear, in any order. Put words in quotes to find them as a phrase (**"in the beginning"**), and end a word with **\*** to find every word that starts with it (**love\*** finds loved, loving, lovely). In the WEB, a Psalm's title is searchable too.

Press **Escape** or click outside the results to close the overlay.

### Prefix shortcuts

You can narrow results to a single type by starting your query with a prefix:

| Prefix | Searches |
|--------|----------|
| `b:` | Scripture verses only |
| `n:` | Notes only |
| `s:` | Studies only |
| `t:` | Tags only |
| `k:` | Bookmarks only |
| `h:` | Help only: searches the guide's headings and text |

The shortcuts panel that appears when you focus the search bar is interactive — clicking a prefix row inserts it into the input so you can type right after it.

### Tag views

When you open a tag (from a chip, the reference panel, or a search result), it opens as a tab in the notes panel labeled **#tagname**. Tag views show:

- All verses in that topic (if it's a system topic), paginated 100 at a time with a "Load more" button
- All your notes with that tag, shown below the verses in read-only form

Clicking a verse reference in a tag view navigates the reader there. Clicking the study link arrow opens that study.

---

## Appearance & Settings

Click the [**☀/🌙** icon](#appearance--settings "map:theme-toggle") next to the search bar to toggle dark mode.

Each panel has a **⚙** button in its header for that panel's own settings: the reader's and the notes panel's set their font size, and the reference panel's sets its default tab. The [**⚙** next to the search bar](#appearance--settings "map:global-settings") opens global settings, covering:

- **Backup & Restore** — export your entire notes/tags/studies/bookmarks database as a single file, or restore from a previously exported one. **Export Readable Copy** saves all your studies as one web page to read, print or share, with a contents list at the top (see "Exporting a study"); with many years of notes it takes a few seconds, and the button says "Preparing…" meanwhile. Restoring asks you to confirm first, since it replaces everything currently on your device. A line here also tells you whether your browser has agreed to keep Ember's data.
- **Data & Attribution** — credits for the three externally-sourced, CC BY 4.0–licensed datasets Ember bundles (original-language word data, cross-reference data, and the Hebrew lexicon), each linked to its source.

---

## Your Data

All your notes, tags, studies, bookmarks, and markups are stored locally on your device in your browser's storage (OPFS when available, IndexedDB as a fallback). Your installed translations are kept the same way, so the Bible text works offline in either. Nothing leaves your device.

No account is required. There is no cloud sync — if you use Ember on more than one device, use Export/Restore under **Settings** to carry your data between them.

**One important caveat:** if you clear your browser's site data for Ember without exporting a backup first, your notes and studies will be permanently deleted. The app will reset as if it's the first run.

**Your browser can also clear this data by itself** if your device runs low on storage, unless it has agreed to keep it. Once you've written a note, Ember asks the browser to keep your data permanently. Chrome and Edge decide quietly, and tend to say yes for sites you use often or have installed; Firefox may ask you. Either way, export a backup regularly: it's the only thing that protects your notes if your device is lost or fails. Settings → Backup & Restore shows where you stand.

A backup file is the only thing Ember can restore from. For a copy you can read anywhere, now or in fifty years, export a readable copy too: it's an ordinary web page with your notes and the verses they're about.

Your last reading position is also saved locally and restored each time you open the app.
