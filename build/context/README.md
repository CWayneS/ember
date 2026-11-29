# Info tab copy

Text written for Ember's Info tab, built into `data/context.db` by
`scripts/build_context.py` (docs/Info_Tab_Spec.md, Items 2 and 5).

- `translations/<abbreviation>.toml`: the Translation section's About, Style and
  Notes for this version, one file per translation in
  `data/translations/catalog.json`.
- `books/<NN>-<name>.toml`: the Book section's fields, one file per book, `NN`
  being the book's number (01 Genesis … 66 Revelation).
- `1611-spelling.tsv`, `1611-glosses.tsv`: the chapter summaries' spelling list
  and glosses (see the spec's "Step 3 as built").

**Every file is a draft until `reviewed` is filled in** with who checked it and
when ("Name, 2027-01-15"). Until then the app marks it "Draft". Wayne can't check
this material himself, so the review is someone else's job (the spec's "Review").

## Conventions

- Plain text only. Scripture references are written out ("John 20:31", or
  "20:31" for the same book) and stay text in the app.
- Quotations of scripture are from the KJV, in its 1769 spelling, so they can
  be checked against Ember's own text.
- Where authorship or date is disputed, `author` and `date` give the traditional
  view and `disputed` says, plainly, what is disputed and why. Don't pick a side.
- A field left as `""` (or a list left empty) isn't shown: the tab never shows
  "—".
- `header_date` and `header_author` are the short forms for the folded header
  (`John · Gospel · c. AD 85–95 · traditionally John the apostle`); keep them to
  a few words.
- `outline`: each part gives `chapters` ("1-11", or "21" for one chapter) and a
  title. Parts are in order, the first starting at chapter 1 and the last ending
  at the book's last chapter, with no chapter left out. A part may start in the
  chapter where the one before ends ("12-25", then "25-36"), since links go to a
  chapter. The build checks all this.
