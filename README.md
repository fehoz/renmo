# renmo
Before renmo renames anything it shows a table of every old and new filename, and it keeps a log so the whole batch can be undone.

Terse version: pick a folder, set rules, check the table, press Apply. Changed your mind? Undo.

## Run

```
python3 app.py
```

Packaged: download `renmo.pyz` from the Releases page, then `python3 renmo.pyz`.

Prerequisite: Python 3.8+ built with Tk. If your Linux distribution splits Tk into `python3-tk`, add that package. Nothing else gets imported beyond the standard library.

## Rules

All rules are optional and combine freely. Fields left blank do nothing.

| Rule | Field | Effect |
|------|-------|--------|
| Find and replace | Find, Replace | Literal text swap in the name, extension excluded |
| Regex | Regex tick-box | Find is a regular expression; Replace can use `\1`, `\2` groups |
| Case | Case drop-down | keep, lower, UPPER or Title |
| Numbering | Numbering drop-down, start, step, pad | Adds a counter before or after the name |
| Prefix and suffix | Prefix, Suffix | Text glued to the start of the name or the end of the stem |

Extensions are never altered. `Photo.JPG` stays `.JPG` even if you pick lower case.

### Order of operations

1. Find and replace on the stem
2. Case change
3. Numbering, joined with an underscore
4. Prefix and suffix

So with find `IMG`, replace `trip`, case lower, numbering suffix, pad 3 and prefix `2026_`, the file `IMG_Beach.JPG` becomes `2026_trip_beach_001.JPG`.

Files are numbered in alphabetical order of their current names, starting from the value in start and stepping by the value in step.

## The preview table

Each file in the folder gets a row with its old name, its new name and a state:

- **ok**: will be renamed
- **same**: the rules leave this name alone, shown in grey
- **conflict**: shown in red, see below
- **empty** or **bad**: the result would be blank, or would contain a path separator

The table refreshes on every keystroke, so you never need a separate Preview button. A broken regular expression is reported in the status line instead of crashing anything.

## Conflict checking

A row is a conflict when two files would end up with the same new name, or when the new name belongs to a file that is staying put. Apply refuses to run while any conflict, empty or bad row exists. Fix the rules and the red rows clear.

What is not a conflict: swapping or rotating names inside the batch, such as `a.txt` to `b.txt` while `b.txt` goes elsewhere. renmo renames through temporary names first, then to final names, so ordering inside the batch does not matter.

## Undo

Every successful Apply writes a log of old and new names. Undo last batch reads that log and renames everything back, then deletes it. Only one batch is remembered; a second Apply replaces the first log. Undo works after you close and reopen the program, as long as the files were not moved or renamed by something else in the meantime.

## Keys

| Keys | Action |
|------|--------|
| Ctrl+O | Choose folder |
| Ctrl+Return | Apply |
| Ctrl+Z | Undo last batch |

Ctrl+Z is global to the window, so it triggers batch undo even while your cursor is in a text field.

## Data location

- Linux and macOS: `~/.config/renmo/last_batch.json`
- Windows: `%APPDATA%\renmo\last_batch.json`

That is the only thing renmo writes besides your renamed files.

## Limits

- Only the files directly inside the chosen folder. Subfolders are neither listed nor renamed.
- Folders are skipped; only regular files appear.
- Apply asks for confirmation once, and does not roll back automatically if the operating system rejects a rename partway through, for example because of a permission error. The status line reports the failure, and the log is not written in that case.
- One level of undo.
- Case-insensitive file systems (default macOS and Windows): a change that only alters letter case, like `a.txt` to `A.txt`, works because of the temporary names, but the preview cannot warn about clashes that differ only by case.
- Title case follows Python's `str.title()`, so `don't` becomes `Don'T`.

## Tips

- Try a rule on a copy of the folder first when the batch is large.
- Use the pad box for numbers that sort properly: pad 3 gives 001 to 999.
- To strip a numbering prefix, use regex with find `^\d+_` and leave Replace empty.

## Recipes

| Goal | Settings |
|------|----------|
| Replace spaces with dashes | Find a single space, Replace `-` |
| Number holiday photos | Numbering suffix, start 1, pad 3, prefix `holiday_` |
| Lower-case everything | Case set to lower, nothing else |
| Swap "Last, First" order | Regex on, Find `(\w+), (\w+)`, Replace `\2 \1` |
| Add a date tag at the end | Suffix `_2026-12-17` |
| Drop trailing copy markers | Regex on, Find ` \(\d+\)$`, Replace left empty |

## Questions

**Does it touch hidden files?** Yes, any regular file in the folder is listed, including dotfiles. Leave them alone by giving a rule that does not match them, or move them out first.

**What happens to the extension when I use regex?** Nothing. The pattern sees only the stem, so `\.jpg$` will never match.

**Why did Apply say nothing to apply?** Either every row is marked same, or the table is empty because no folder is chosen yet.

## Roadmap

- Recursive mode with a folder-depth setting.
- Several remembered batches.
- Date-from-file and EXIF-based name tokens.

## Licence

MIT.
