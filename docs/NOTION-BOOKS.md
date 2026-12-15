# Notion: the books archive (D2-136)

The reading tracker reads and writes one Notion database. Today's pages are
**not** here: they are saved in Supabase `measures` (name `pages`, source
`app`, Decision Log D2-133). Notion keeps only the books.

## Database

Name: **Dani — libri** (any name works; the server finds it by id). Created 15 Dec under the "Dani" page: id `437ba5db412581b6b051d49f3926457c`.

| Property | Type | Values / notes |
|---|---|---|
| `Titolo` | Title | the book's title |
| `Pagine totali` | Number | integer, more than 0 |
| `Pagina attuale` | Number | integer, 0 to `Pagine totali`; empty is read as 0 |
| `Inizio` | Date | the day she started (no time) |
| `Fine` | Date | the day she finished; written by Dani on the last page |
| `Autore` | Text | the authors (her 15 Dec); empty is allowed |
| `Riassunto` | Text | a short summary shown on the book card (her 15 Dec); empty is allowed |
| `Stato` | Select | exactly three options: `Da leggere`, `In lettura`, `Finito`; empty is read as `Da leggere` |

Property names and option names must match exactly (case and accents): the
server looks them up by name. A row without a title or without `Pagine totali`,
or with `Pagina attuale` past the last page, is skipped (never guessed).

## What Dani does with it

- **Current book**: the row with `Stato` = `In lettura`; if several, the most
  recent `Inizio`.
- **Pages saved** (`PUT /api/books/pages`): `Pagina attuale` moves on, never
  past `Pagine totali`. On the last page: `Stato` = `Finito`, `Fine` = today.
- **New book** (`POST /api/books`): a new row with `Titolo`, `Pagine totali`,
  `Pagina attuale` = 0, `Inizio` = today, `Stato` = `In lettura`.
- **Archive** (`GET /api/books`): every row, most recent `Inizio` first.

## Setup

1. Create the database with the properties above.
2. Share it with the Dani integration (the one whose token is `NOTION_TOKEN`),
   with read, update and insert capabilities.
3. Put its id in the environment as `NOTION_BOOKS_DB_ID` (locally in `.env`,
   on Render in the service's environment). Without it, pages are still saved
   in Supabase and the book card says the archive is not connected.
