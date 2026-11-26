# Making a new app from FormStarter

FormStarter is written so that a new Form app is a copy of it with its names replaced. FormAnything does this for you when it starts a project; this page says what it does, so the result can be checked by hand.

## What gets replaced

Every name of the app is spelled one way everywhere, so each is a plain substitution:

| What | In FormStarter | Example in a new app |
| --- | --- | --- |
| Registry name, launcher, catalogue id | `formstarter` | `formblocks` |
| Display name | `FormStarter` | `FormBlocks` |
| Environment prefix | `FORMSTARTER_` | `FORMBLOCKS_` |
| Identifier | `ai.nodemode.formstarter` | `ai.nodemode.formblocks` |
| Window, preview and engine ports | 6280, 6281, 8280 | the new app's three |
| Kind and summary | `starter` and its one sentence | the new app's |

File names carry the registry name too (`formstarter`, `formstarter.bat`, `formstarter_oc_install`, `backend/formstarter_engine.py`, `apps/formstarter.json`, the two skill packs), and are renamed with it. The dock module in `frontend/src/dock/`, the `LICENSE` and binary files are copied unchanged. Installed and built folders (`node_modules`, `venv`, `dist`, `target`, `src-tauri/engine`) are never copied.

## After the copy

```sh
./<app>_oc_install          # the engine venv and the window's packages
./<app> agents sync         # the manifest, the command reference and the mirrors under the new names
./<app> doctor              # exits 0
./<app>                     # boots the engine and the window
./<app> agents check        # exits 0
python3 kit/tools/formapp.py validate <folder>   # from a FormAnything checkout: no MUST failure
```

The checker's clause 1.5 reports any file of the new app that still names `formstarter`. Then replace the notes with the app's own work: a command in `backend/app/cmd/commands/`, its pane in the window, `./<app> agents sync`, and the `HASHOUT_LOG.md` entry that says why.

## What a new app writes for itself

- Its own `README.md` sections, `CHANGELOG.md` and the icons in `src-tauri/icons`.
- Its `NOTICE.md` rows for every dependency it adds, and the credit to the family apps it came from, which stays.
- `notes_for_owner` in `apps/<app>.json` and, if it chooses another licence than Apache-2.0, the licence everywhere it is named (clause 8.2).
