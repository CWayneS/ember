# Info tab copy

Text written for Ember's Info tab, built into `data/context.db` by
`scripts/build_context.py` (docs/Info_Tab_Spec.md, Items 2 and 5).

- `translations/<abbreviation>.md`: the Translation section, one file per
  translation in `data/translations/catalog.json`.
- `books/<NN>-<name>.md`: the Book section, one file per book, `NN` being the
  book's number (01 Genesis … 66 Revelation).
- `1611-spelling.tsv`, `1611-glosses.tsv`: the chapter summaries' spelling list
  and glosses (see the spec's "Step 3 as built").

**Every entry is a draft until its `Reviewed:` line names who checked it and
when** ("Reviewed: Name, 2027-01-15"). Until then the tab says "Not yet
reviewed". Wayne can't check this material himself, so the review is someone
else's job (the spec's "Review").

## Format

```
# John

Genre: Gospel
Date: c. AD 85–95
Author: Traditionally attributed to John the apostle
Reviewed:

## Author
…paragraphs…

## Outline

1:1–18      The Word made flesh
1:19–12:50  Signs and public ministry

## Key themes

Signs and belief · Eternal life · The Word made flesh

## Key passages

- 1:1–18 — The Word became flesh
- 21:25 — A single verse
```

- A `# ` title (the book's name as in core.db, or the translation's
  abbreviation as in the catalog), then `Field: value` lines up to the first
  `## `. Translations: Name (the catalog's), Year, License, Reviewed. Books:
  Genre, Date, Author (the short forms for the folded header), Reviewed.
- Then the sections, in this order. Translations: About, Style, Notes for this
  version (a `- ` list). Books: Author, Date, Written to, Setting, Purpose,
  Summary, Outline, Key themes (separated by ` · `), Key passages.
- Prose may run over several lines; a blank line starts a new paragraph. Where
  authorship or date is disputed, the Author or Date paragraph gives the
  traditional view and says plainly what is disputed and why.
- Ranges are written without the book name, with an en dash: `1:19–12:50`,
  `1:1–18`, or one verse, `21:25`. An outline line is the range, two or more
  spaces, then its title. The outline must cover the book from 1:1 to its last
  verse, with no gap or overlap. A line of prose after the outline is shown
  under it (Song of Solomon has one).
- Curly quotes and apostrophes (’ “ ” ‘). Scripture is quoted from Ember's KJV.

## What the build checks

It stops, and ships nothing, unless every translation in the catalog and every
book has a file of this shape; every outline covers its book exactly; every
outline and key-passage range is real verses in order; and every quotation
followed by its reference (“…” (20:31), “…” (Luke 22:31)) is word for word in
Ember's KJV, in that chapter or the next. Quotations without a reference aren't
checked.
