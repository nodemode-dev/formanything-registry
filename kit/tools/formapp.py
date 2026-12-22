from __future__ import annotations

import argparse
import colorsys
import html
import json
import os
import re
import sys
import tomllib
from datetime import date
from pathlib import Path
from urllib.parse import quote

CONTRACT_VERSION = 1
REPORT_FORMAT = "form-app-contract-report"
SKIP_DIRS = {"node_modules", "venv", ".venv", "target", "dist", "build", ".git", "__pycache__"}
MAX_TEXT_BYTES = 4 * 1024 * 1024
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9.-]{1,40}\Z")
NEW_NAME_RE = re.compile(r"^[a-z][a-z0-9-]{1,31}\Z")

CLAUSES: list[tuple[str, str, str, str]] = [
    ("1.1", "MUST", "tool", "one registry name: the launcher and <app>_oc_install at the root"),
    ("1.2", "SHOULD", "tool", "a new app's registry name is lower case and is its catalogue id"),
    ("1.3", "MUST", "review", "one kind of work, network use said plainly, no tracking, looks like the family"),
    ("1.4", "MUST", "review", "built from its own public source by formcompiler in contract mode on three systems"),
    ("1.5", "SHOULD", "tool", "an app made from the template keeps none of the template's names"),
    ("1.6", "SHOULD", "tool", "the kind is the app's own, not the template's starter"),
    ("1.7", "SHOULD", "tool", "the hue and the ports are the app's own: no other family app uses them"),
    ("2.1", "MUST", "tool", "the launcher is at the root, executable, with a bash shebang"),
    ("2.2", "MUST", "tool", "the launcher handles boot, install, install-desktop, desktop dev and build, doctor, mcp, agents, help"),
    ("2.3", "SHOULD", "tool", "the launcher handles backend, frontend, build, serve, freeze, clean, version"),
    ("2.4", "MUST", "tool", "install and desktop build pass their arguments on"),
    ("2.5", "MUST", "tool", "every setup script the launcher names exists"),
    ("2.6", "MUST", "tool", "<app>.bat handles install, install-desktop and desktop"),
    ("2.7", "SHOULD", "tool", "<app>.bat handles every command of clause 2.2"),
    ("2.8", "MUST", "tool", "<app>_oc_install and its .bat twin are at the root"),
    ("2.9", "SHOULD", "tool", "build_app and build_app.bat are at the root"),
    ("2.10", "SHOULD", "tool", "setup scripts start with a bash shebang and have .bat twins"),
    ("2.11", "MUST", "review", "formcompiler's three calls run unattended and fail with a non-zero exit"),
    ("2.12", "SHOULD", "tool", "the launcher handles cli, the catalogue from a shell"),
    ("3.1", "MUST", "tool", "README.md, LICENSE, NOTICE.md, CLAUDE.md, AGENTS.md and .gitignore at the root"),
    ("3.2", "SHOULD", "tool", "CHANGELOG.md, SECURITY.md, CONTRIBUTING.md, CODE_OF_CONDUCT.md and .editorconfig at the root"),
    ("3.3", "MUST", "tool", "setup, frontend, backend, src-tauri, agents and .github/workflows exist"),
    ("3.4", "MUST", "tool", "frontend and backend keep HASHOUT_LOG.md"),
    ("3.5", "SHOULD", "tool", "src-tauri and setup keep HASHOUT_LOG.md"),
    ("3.6", "MUST", "tool", "no planning documents at the root"),
    ("3.7", "MUST", "tool", "ci.yml runs on main, compile_v* and pull requests with contents: read"),
    ("3.8", "SHOULD", "tool", "actions pinned to a commit SHA, no expression inside run scripts"),
    ("3.9", "MUST", "review", "ci.yml type-checks, builds, self-checks the engine and runs the app's consistency checks"),
    ("4.1", "MUST", "tool", "backend/app/main.py, frontend/index.html and frontend/src/main.ts exist"),
    ("4.2", "MUST", "tool", "a frozen engine entry backend/<name>_engine.py exists"),
    ("4.3", "MUST", "tool", "the engine binds to 127.0.0.1"),
    ("4.4", "MUST", "tool", "Vite's server and preview each pin a port with host false and strictPort true"),
    ("4.5", "MUST", "tool", "tauri.conf.json has productName, identifier, version and frontendDist ../frontend/dist"),
    ("4.6", "SHOULD", "tool", "the identifier is ai.nodemode.<id>"),
    ("4.7", "MUST", "tool", "one tokens file with the --z-* scale and no numeric z-index elsewhere"),
    ("4.8", "MUST", "tool", "index.html sets data-theme and boots the theme before the module script"),
    ("4.9", "SHOULD", "tool", "the first window is a hidden splash"),
    ("4.10", "MUST", "tool", "window dependencies pinned exactly and no icon library"),
    ("4.11", "MUST", "tool", "engine requirements pinned with == and the lock files present"),
    ("4.12", "MUST", "review", "the engine owns state and work; features register themselves"),
    ("4.13", "MUST", "review", "zero DOM flash under 4x CPU and network throttling"),
    ("4.14", "MUST", "review", "writes need the window key; outside agents only through MCP"),
    ("4.15", "MUST", "review", "no interface framework"),
    ("4.16", "SHOULD", "tool", "no raw colour literal in CSS outside a custom property and the dock module"),
    ("4.17", "SHOULD", "tool", "the frozen engine entry answers --selfcheck"),
    ("4.18", "SHOULD", "tool", "the preview port is the window port plus one"),
    ("4.19", "SHOULD", "tool", "the family's 26 themes, FORM-DARK the default and true black, and the accent with readable text on it"),
    ("4.20", "SHOULD", "tool", "interface size: the shell's page zoom, Zoom In, Zoom Out and Actual Size"),
    ("4.21", "SHOULD", "tool", "the Linux AppImage uses the system's Wayland and adds itself to the applications menu"),
    ("4.22", "SHOULD", "tool", "the Windows installer stops a running engine first"),
    ("4.23", "SHOULD", "tool", "the window is the family's shell: menu bar, sidebar with the brand, Home, Preferences and Help"),
    ("5.1", "MUST", "review", "one command catalogue feeds palette, MCP tools, command line and skill references"),
    ("5.2", "MUST", "review", "every command has a title, a description and a read-only flag"),
    ("5.3", "MUST", "tool", "an MCP server lists tools and a pack carries the generated tool or command reference"),
    ("5.4", "SHOULD", "tool", "ci.yml runs agents check or agents sync --check"),
    ("6.1", "MUST", "tool", ".mcp.json names a server <id>"),
    ("6.2", "SHOULD", "tool", ".codex and .cursor register the server; .claude/settings.json turns attribution off"),
    ("6.3", "MUST", "tool", "an http transport has a /mcp route in the engine"),
    ("6.4", "MUST", "review", "read-only tools change nothing; changing tools wait for approval or are confined"),
    ("6.5", "MUST", "tool", "agents sync and agents sync --check exist"),
    ("6.6", "MUST", "tool", "agents/manifest.json has the manifest's shape"),
    ("6.7", "MUST", "tool", "the manifest's app is <app>"),
    ("6.8", "MUST", "tool", "the skills folder exists, holds a pack and is the folder the entry names"),
    ("6.9", "MUST", "tool", "SKILL.md front matter: name equal to the folder, at most 64 characters; description at most 1024; no XML tags"),
    ("6.10", "MUST", "tool", "a pack holds no archive, at most 200 files, under 30 MB"),
    ("6.11", "MUST", "tool", "the manifest's skills and sub-skills match the folders"),
    ("6.12", "SHOULD", "tool", "a pack named <id>-harness and at least one other"),
    ("6.13", "SHOULD", "tool", "packs mirrored into .claude/skills and .agents/skills"),
    ("6.14", "MUST", "tool", "the dock module matches its MANIFEST.json"),
    ("6.15", "SHOULD", "tool", "dock module 2.2.1 or later, reached through frontend/src/dock-adapter.ts"),
    ("6.16", "MUST", "review", "the engine meets the dock's sixteen engine clauses"),
    ("6.17", "SHOULD", "tool", "Antigravity's server file, AGENTS.md and an always-applied Cursor rule"),
    ("6.18", "SHOULD", "tool", "launcher arms for the four agent programs and agents status"),
    ("6.19", "SHOULD", "tool", "the dock offers Claude Code, Codex, Cursor and Antigravity"),
    ("6.20", "SHOULD", "review", "each program's tab gets the address and its own token without touching the repository"),
    ("6.21", "SHOULD", "tool", "dock module 2.3.1 or later and the agent finder 1.2.0 or later"),
    ("6.22", "SHOULD", "tool", "Grok is the fifth agent program: a launcher arm, agents install and a dock tab"),
    ("7.1", "MUST", "tool", "the version keeps x.yy.z"),
    ("7.2", "MUST", "tool", "every version site holds the same version"),
    ("7.3", "SHOULD", "tool", "CHANGELOG.md has a section for the current version"),
    ("7.4", "MUST", "review", "versions are bumped by hand at every site in one commit"),
    ("8.1", "MUST", "tool", "LICENSE holds a licence; one outside the lists is marked for the owners"),
    ("8.2", "MUST", "tool", "the licence is named the same everywhere"),
    ("8.3", "MUST", "tool", "NOTICE.md has a table with a licence column"),
    ("8.4", "SHOULD", "tool", "every direct dependency is named in NOTICE.md"),
    ("8.5", "MUST", "tool", "no shipped window package only under GPL or AGPL"),
    ("8.6", "MUST", "review", "the family's licence law holds for the engine and the shell"),
    ("8.7", "MUST", "review", "an Apache-2.0 app copies only from permissive sources, credited"),
    ("8.8", "SHOULD", "tool", "the desktop shell's Cargo.toml names the same licence"),
    ("8.9", "SHOULD", "tool", "an app under another licence carries the Apache License text for the family's dock module"),
    ("9.1", "MUST", "tool", "the law of hand-made edits is stated"),
    ("9.2", "MUST", "tool", "the law of zero DOM flash is stated"),
    ("9.3", "MUST", "tool", "the law of tokens and z-index is stated"),
    ("9.4", "MUST", "tool", "the law against emoji is stated"),
    ("9.5", "MUST", "tool", "the law against the em dash is stated"),
    ("9.6", "MUST", "tool", "the law of HASHOUT logs is stated"),
    ("9.7", "MUST", "tool", "one commit identity and no attribution lines are stated"),
    ("9.8", "MUST", "tool", "no em dash in markdown"),
    ("9.9", "MUST", "tool", "no emoji or pictograph in text files"),
    ("9.10", "SHOULD", "tool", "no en dash in markdown"),
    ("9.11", "MUST", "review", "the laws are kept in the history and the code"),
    ("10.1", "MUST", "review", "functional specs from public sources only, listed in PROVENANCE.md"),
    ("10.2", "MUST", "review", "no other vendor's name in names, code, commands, tools or interface"),
    ("10.3", "MUST", "review", "the app's names are its own and not taken"),
    ("10.4", "MUST", "review", "no declined feature under another name"),
    ("10.5", "MUST", "review", "the fork credits the original repository and author; an app already in nodemode-dev is its own fork"),
    ("11.1", "MUST", "tool", "apps/<app>.json exists and is one object"),
    ("11.2", "MUST", "tool", "the entry has the new app's fields and no others"),
    ("11.3", "MUST", "tool", "app, repository, release, version file, checks and platforms are right"),
    ("11.4", "MUST", "tool", "the build is contract mode through the launcher"),
    ("11.5", "MUST", "tool", "agents names the skills folder and the MCP server truly"),
    ("11.6", "MUST", "tool", "the catalog block agrees with the shell and keeps its patterns"),
    ("11.7", "MUST", "tool", "apps/products-row.json follows its schema and agrees with the catalog block"),
    ("11.8", "MUST", "review", "formcompiler's registry check accepts the entry"),
    ("11.9", "MUST", "review", "a new app proposes state prelaunch and status in-development; the owners change them at release"),
    ("12.1", "MUST", "review", "no workflow signs or publishes; no release secret"),
    ("12.2", "SHOULD", "tool", "a kept apps/form-app.json has the app's version"),
    ("12.3", "MUST", "review", "release notes are the CHANGELOG section, plainly written"),
    ("12.4", "MUST", "review", "the candidate build installs and starts on three systems"),
]
CLAUSE = {c[0]: c for c in CLAUSES}
CONTRACT_FILE = Path(__file__).resolve().parent.parent / "CONTRACT.md"
REVIEW_LOOKS = "nothing: the tool does not check this clause, an owner does when the submission is reviewed"
REVIEW_CHANGE = "Keep the clause as written; the owner who reviews the submission checks it and says what to change."
LAW_LOOKS = "CLAUDE.md, AGENTS.md and every pack's SKILL.md, read together as one text, for the words the finding names"
LOOKS_AND_CHANGE: dict[str, tuple[str, str]] = {
    "1.1": ("the files at the root whose names end in _oc_install; when there is not exactly one, the apps/<name>.json entries that have a launcher of that name", "Keep exactly one <app>_oc_install at the root, named like the launcher, with a name that starts with a letter and holds only letters, digits, dots and hyphens."),
    "1.2": ("the registry name, and catalog.id in apps/<app>.json", "Name the launcher, <app>_oc_install and catalog.id with one lower-case word of letters, digits and hyphens."),
    "1.5": ("every text file and every path outside frontend/src/dock/, for the template's names formstarter and FormStarter, written in upper, lower or mixed case","Replace each formstarter or FormStarter the finding names with the app's own id or display name, in the file's text and in its path."),
    "2.1": ("the launcher <app> at the root: whether it is there, whether it is executable, and its first line", "Make the launcher's first line #!/usr/bin/env bash and make it executable (chmod +x, and git update-index --chmod=+x so the bit is committed)."),
    "2.2": ("the arms of the launcher's case statement, cmd=\"${1:-boot}\" with a boot arm, and dev and build arms within twelve lines after the desktop arm", "Add the missing arm to the launcher's case statement and hand the command to its script under setup/, as the template's launcher does."),
    "2.3": ("the arms of the launcher's case statement", "Add the missing arm, or give the reason the app has no such command in the submission's README.md."),
    "2.4": ("the launcher's install and desktop build arms, for \"$@\", and the setup script the desktop build arm names, for \"$@\" or an array filled from the arguments and expanded as \"${name[@]}\"", "Pass \"$@\" on in the launcher's install and desktop build arms, and in the build script hand the arguments to the desktop build as \"$@\" or through an array."),
    "2.5": ("every setup/<name> the launcher names outside its comments", "Add the missing script under setup/, or correct the name in the launcher."),
    "2.6": ("<app>.bat at the root, for the words its if \"%CMD%\"==\"...\" tests and for-in lists compare", "Add an arm to <app>.bat for each word the finding names, as the template's batch launcher does."),
    "2.7": ("<app>.bat at the root, for boot, doctor, mcp, agents and help", "Add the missing arms to <app>.bat."),
    "2.8": ("<app>_oc_install and <app>_oc_install.bat at the root", "Add the one-step install script and its batch twin at the root; an app made by formapp.py new has both."),
    "2.9": ("build_app and build_app.bat at the root", "Add the two scripts that build the installable desktop app; the kit's template has both."),
    "2.10": ("each file in setup/ with no suffix or .sh, lib.sh aside: its first line, and for one without a suffix whose name has neither macos nor linux, a .bat twin", "Make the script's first line #!/usr/bin/env bash, and write setup/<name>.bat doing the same under cmd."),
    "2.12": ("the arms of the launcher's case statement, for cli", "Add a cli arm that runs a command of the catalogue from the shell."),
    "3.1": ("README.md, LICENSE, NOTICE.md, CLAUDE.md, AGENTS.md and .gitignore at the root", "Add the missing file at the root; the kit's template has one of each to start from."),
    "3.2": ("CHANGELOG.md, SECURITY.md, CONTRIBUTING.md, CODE_OF_CONDUCT.md and .editorconfig at the root", "Add the missing file at the root; the kit's template has one of each to start from."),
    "3.3": ("the folders setup/, frontend/, backend/, src-tauri/, agents/ and .github/workflows/", "Create the missing folder with what belongs in it (the tree at the head of section 3); git does not keep an empty folder."),
    "3.4": ("frontend/HASHOUT_LOG.md and backend/HASHOUT_LOG.md", "Add the log beside the code: a title, then one entry per decision saying why the code is as it is."),
    "3.5": ("src-tauri/HASHOUT_LOG.md and setup/HASHOUT_LOG.md", "Add the log beside the code: a title, then one entry per decision saying why the code is as it is."),
    "3.6": ("DEV_PLAN.md, BUILD_NOTES.md, TEST_PLAN.md and HASHOUT_LOG.md at the root", "Move the planning document out of the repository into the planning sidecar."),
    "3.7": (".github/workflows/ci.yml: a push trigger, the words main and compile_v, a pull_request trigger, and a line contents: read", "Give ci.yml an on: block with push to main and compile_v* branches and pull_request, and a permissions: block with contents: read."),
    "3.8": ("every uses: line of every workflow, and every line of the workflows' run: scripts", "Pin each action as owner/action@<40-hex commit> # vX.Y.Z, and move each ${{ }} out of run: into an env: entry the script reads as $NAME."),
    "4.1": ("backend/app/main.py, frontend/index.html and frontend/src/main.ts", "Add the missing file; the kit's template has the smallest one that works."),
    "4.2": ("backend/<id>_engine.py, where <id> is the registry name in lower case", "Name the engine's frozen entry backend/<id>_engine.py, or add one that starts the engine."),
    "4.3": ("the text of backend/<id>_engine.py, for 127.0.0.1 and for 0.0.0.0", "Bind the engine to 127.0.0.1 in its frozen entry and remove every 0.0.0.0."),
    "4.4": ("frontend/vite.config.ts (or .mts, .js, .mjs): every host:, and the port, host and strictPort of the top-level server and preview blocks", "In both the server and the preview block set port to a number, or to a const that holds a number (optionally plus or minus a number, as in FRONTEND_PORT + 1), and set host: false and strictPort: true."),
    "4.5": ("productName, identifier, version and build.frontendDist in src-tauri/tauri.conf.json", "Set the key the finding names in tauri.conf.json: frontendDist is ../frontend/dist, the identifier lower-case words joined by dots."),
    "4.6": ("identifier in src-tauri/tauri.conf.json, against the registry name", "Set identifier to ai.nodemode.<id>, or give the reason in the submission's README.md."),
    "4.7": ("frontend/src/styles/tokens.css for a --z-* property, every other CSS file under frontend/src for a numeric z-index, and every .ts and .js file there for a numeric zIndex", "Define the layer in tokens.css as --z-<name> and write z-index: var(--z-<name>) where the number was."),
    "4.8": ("frontend/index.html: the <html> tag, and whether an inline script comes before the module script", "Put data-theme=\"dark\" on <html>, and in <head>, before the module script, an inline script that applies the saved theme."),
    "4.9": ("the first entry of app.windows in src-tauri/tauri.conf.json", "Make the first window the splash (label splash, visible false, url splash.html) and show the main window once it has painted."),
    "4.10": ("every entry of dependencies and devDependencies in frontend/package.json", "Pin the package to one exact version (1.2.3, no ^ or ~); if its name holds icon, remove it and draw the icons as inline SVG in frontend/src/ui/icons.ts."),
    "4.11": ("every line of backend/requirements.txt, and whether frontend/package-lock.json and src-tauri/Cargo.lock are there", "Pin each requirement as name==version, and commit the lock files npm and cargo write."),
    "4.16": ("every CSS declaration under frontend/src outside the tokens file and the dock module, comments and url() aside", "Define the colour as a custom property in tokens.css and write var(--name) where the literal was."),
    "4.17": ("backend/<id>_engine.py, for the word --selfcheck", "Handle --selfcheck in the frozen entry: import the engine, mount every router, print one JSON object and exit non-zero when something is missing."),
    "4.18": ("the ports of the server and preview blocks of the Vite config", "Set the preview port to the window port plus one."),
    "5.3": ("mcp.tools in agents/manifest.json, and the file names under a references/ folder in the skills folder", "Run ./<app> agents sync, which writes the tool list and the generated reference; an app with no server writes mcp: null."),
    "5.4": (".github/workflows/ci.yml, for agents check, agents.py check or agents sync --check", "Add a step to ci.yml that runs ./<app> agents check."),
    "6.1": (".mcp.json: mcpServers, a server named <id>, and whether it runs the launcher's mcp command or names a loopback /mcp address", "Register the server in .mcp.json as \"<id>\": {\"command\": \"./<app>\", \"args\": [\"mcp\"]} under mcpServers."),
    "6.2": (".codex/config.toml for [mcp_servers.<id>], .cursor/mcp.json for the server, and attribution in .claude/settings.json", "Register the server in the file the finding names, or set attribution to {\"commit\": \"\", \"pr\": \"\", \"sessionUrl\": false} in .claude/settings.json; the template has all three."),
    "6.3": ("mcp.transports in agents/manifest.json, and every Python file under backend/app for a quoted \"/mcp\"", "Mount the engine's MCP route at /mcp, or drop http from the transports the agents script writes."),
    "6.5": ("setup/agents.py, for the word sync and for --check", "Give setup/agents.py a sync command with --check (the template's is the form) and hand the launcher's agents arm to it."),
    "6.6": ("the keys and lists of agents/manifest.json, against the table in section 6", "Let ./<app> agents sync write the manifest instead of editing it by hand, and correct the agents script where it writes the key the finding names."),
    "6.7": ("app in agents/manifest.json, against the registry name", "Make the agents script write the registry name as app, then run ./<app> agents sync."),
    "6.8": ("skills/ (or else .claude/skills) for folders holding a SKILL.md, and agents.skills in apps/<app>.json", "Keep the packs as skills/<pack>/SKILL.md and name that folder in the entry's agents.skills."),
    "6.9": ("the front matter of each pack's SKILL.md: name, description, their lengths, and any XML tag in them", "Start SKILL.md with --- lines holding name: <the folder's name> (64 characters at most) and a description of at most 1024 characters, without angle-bracket tags."),
    "6.10": ("every file under each pack: archives, how many files and their total size", "Take the archive or the bulk out of the pack: unpack it, or keep it outside the skills folder."),
    "6.11": ("skills in agents/manifest.json, against the pack folders and their sub-skills/<name>/SUB-SKILL.md", "Run ./<app> agents sync so the manifest lists the packs and sub-skills as they are."),
    "6.12": ("the names of the packs in the skills folder", "Name the pack that teaches an agent to change the app's own code <id>-harness, and keep at least one other pack beside it, such as <id>-driving for using the app."),
    "6.13": ("each pack's SKILL.md against its copies in .claude/skills and .agents/skills, byte for byte", "Run ./<app> agents sync, which writes the mirrors."),
    "6.14": ("frontend/src/dock/MANIFEST.json and the SHA-256 of every file beside it", "Copy the dock module again, unchanged, from the kit's template (frontend/src/dock/), and make the change you need in the adapter outside that folder."),
    "6.15": ("the version in frontend/src/dock/MANIFEST.json, and frontend/src/dock-adapter.ts", "Copy dock module 2.2.1 or later from the kit's template and reach it through frontend/src/dock-adapter.ts."),
    "6.17": (".agents/mcp_config.json for the server, AGENTS.md for the words CLAUDE.md and ./<app> mcp, and the .mdc rules under .cursor/rules for alwaysApply: true and AGENTS.md","Add what the finding names; the template's .agents/mcp_config.json, AGENTS.md and .cursor/rules/<id>.mdc are the forms."),
    "6.18": ("the launcher's arms, the batch twin's \"%CMD%\"==\"<arm>\" tests, and setup/agents.py for a status command", "Add the arm the finding names (the template's setup/claude and its siblings start each program), its twin in <app>.bat, or a status command in setup/agents.py."),
    "6.19": ("dock.tabs in agents/manifest.json, and frontend/src/dock-adapter.ts for each program's name in quotes", "Offer the program in the dock adapter, as the template's does, then run ./<app> agents sync."),
    "7.1": ("version in src-tauri/tauri.conf.json", "Write the version as x.yy.z, such as 0.1.0 or 1.12.3: one digit, a number from 0 to 99, one digit."),
    "7.2": ("the version at each site of the table in section 7, CHANGELOG.md aside", "Write the version that src-tauri/tauri.conf.json holds at the site the finding names, by hand, in the same commit as every other site."),
    "7.3": ("CHANGELOG.md, for a ## <version> heading", "Add a ## <version> section to CHANGELOG.md saying what changed for the person."),
    "8.1": ("LICENSE: whether it is empty, still the kit's placeholder, or a text the checker recognises", "Put the full text of the app's licence in LICENSE; the kit's licences/ folder holds the texts of the listed licences."),
    "8.2": ("license in frontend/package.json, bundle.license in tauri.conf.json, catalog.licence in apps/<app>.json and licence in apps/products-row.json, against LICENSE", "Write the licence's SPDX id at the place the finding names, the same id everywhere."),
    "8.3": ("NOTICE.md, for a table header that names a licence, followed by its separator line", "Add a table to NOTICE.md whose header has a licence column, such as | Work | Licence | Where |."),
    "8.4": ("each dependency of frontend/package.json and each line of backend/requirements.txt, against the text of NOTICE.md", "Add a NOTICE.md row naming the dependency, its licence and where it is used."),
    "8.5": ("the license of every package in frontend/package-lock.json not marked dev", "Replace the package with one whose licence section 8 allows (a permissive licence, MPL unedited or LGPL kept separable), or, if the window does not ship it, move it to devDependencies."),
    "8.8": ("license of [package] in src-tauri/Cargo.toml", "Set license in src-tauri/Cargo.toml to the app's SPDX id."),
    "8.9": ("every other licence file (under a LICENSES/ folder, or named LICENSE* or COPYING*), for the Apache License 2.0's text", "Copy the kit's template LICENSE, the Apache License 2.0, to LICENSES/Apache-2.0.txt."),
    "9.1": (LAW_LOOKS, "Say in CLAUDE.md that a file changes only by a hand-made, single-region edit; the template's CLAUDE.md states all seven laws."),
    "9.2": (LAW_LOOKS, "Say in CLAUDE.md that the window shows no DOM flash or flicker; the template's CLAUDE.md states all seven laws."),
    "9.3": (LAW_LOOKS, "Say in CLAUDE.md that colours, spacing and every z-index come from the tokens file; the template's CLAUDE.md states all seven laws."),
    "9.4": (LAW_LOOKS, "Say in CLAUDE.md that no emoji is written anywhere; the template's CLAUDE.md states all seven laws."),
    "9.5": (LAW_LOOKS, "Say in CLAUDE.md that no em dash (U+2014) is written; the template's CLAUDE.md states all seven laws."),
    "9.6": (LAW_LOOKS, "Say in CLAUDE.md that reasons go into the HASHOUT_LOG.md beside the code; the template's CLAUDE.md states all seven laws."),
    "9.7": (LAW_LOOKS, "Give the commit identity in CLAUDE.md as name <address>, and say that no Co-Authored-By line is written."),
    "9.8": ("every markdown file outside the folders the checker leaves out", "Replace each em dash with an interpunct, a comma, a colon or a new sentence."),
    "9.9": ("every text file (markdown, code, JSON, TOML, YAML, shell and batch) for characters in the emoji and pictograph ranges", "Remove the character or write the word it stood for; an icon belongs in the app's icon module as SVG."),
    "9.10": ("every markdown file outside the folders the checker leaves out", "Replace each en dash with a hyphen in a range, or with a comma, a colon or a new sentence."),
    "11.1": ("apps/<app>.json", "Add the proposed entry; the template's apps/<id>.json is the form, and formapp.py entry prints it back."),
    "11.2": ("the top-level keys of apps/<app>.json, against the table in section 11", "Add the missing field, or remove the one the table does not name; the owners add their own fields."),
    "11.3": ("app, repository, release, version.file, checks and platforms in apps/<app>.json", "Set the field the finding names to what the clause says, such as release: \"draft\"."),
    "11.4": ("build.mode, build.cli, build.install, build.install_desktop and build.windows_shell in apps/<app>.json", "Set build to mode contract, cli <app>, install and install_desktop true, and windows_shell bash or cmd."),
    "11.5": ("agents in apps/<app>.json, against mcp in agents/manifest.json", "Set agents to {\"skills\": \"skills\", \"mcp\": true} for an app with a server, or mcp false when the manifest's mcp is null."),
    "11.6": ("the keys and values of catalog in apps/<app>.json, and identifier in tauri.conf.json", "Fill catalog by the patterns of the clause; catalog.identifier is the identifier in tauri.conf.json."),
    "11.7": ("apps/products-row.json, against schema/products-row.schema.json and the entry's catalog", "Write the row's id, kind, identifier, licence and project_extensions as the entry's catalog has them, and correct the field the finding names."),
    "12.2": ("apps/form-app.json, when it is there, for its version", "Set its version to the app's version, or remove the copy."),
    "1.6": ("catalog.kind in apps/<app>.json and kind in apps/products-row.json", "Write one word of your own for the kind of work the app does (editor, viewer, audio, notes), the same in both files."),
    "1.7": ("the hue in apps/products-row.json or --app-hue in frontend/src/styles/tokens.css, the window and preview ports in frontend/vite.config.ts and the engine port in backend/app/core/config.py, against kit/family.json", "Choose a hue and ports no family app uses (formapp new picks free ones), and write them at every place the template wrote its own."),
    "4.19": ("frontend/src for the family's theme ids, FORM-DARK the default and data-oled, and --accent-contrast", "Take the template's themes.css, the head script of its index.html and its ui/themes.ts (kit fix family-themes)."),
    "4.20": ("src-tauri/src/ui_scale.rs and frontend/src for the formai:ui-scale event and the zoom commands", "Take the template's ui_scale.rs, ui-scale.ts, boot-scale.ts and interface-size.ts (kit fix interface-size)."),
    "4.21": ("src-tauri/src for system_wayland.rs and desktop_entry.rs, and their calls", "Take the template's two files and their calls in main.rs (kit fixes wayland-appimage and desktop-entry)."),
    "4.22": ("src-tauri/tauri.conf.json for bundle.windows.nsis.installerHooks and the file it names", "Take the template's src-tauri/windows/hooks.nsh with the app's engine name and name it in tauri.conf.json (kit fix installer-engine-stop)."),
    "4.23": ("frontend/index.html and frontend/src for a menu bar and the words by nodemode.ai, Preferences and Help", "Take the template's shell: app.ts, ui/pages.ts, ui/menubar.ts, ui/home.ts, ui/help.ts and their styles (kit fix family-shell)."),
    "6.21": ("frontend/src/dock/MANIFEST.json's version and backend/app/services/agent_lookup.py's VERSION", "Copy the dock module 2.3.1 and the finder 1.2.0 from the template whole (kit fixes dock-2-3-1 and finder-1-2-0)."),
    "6.22": ("the launcher and its .bat twin for a grok arm, setup/agents.py for Grok's config.toml, the manifest's dock tabs and frontend/src/dock-adapter.ts for grok", "Repeat what the template does for Grok (kit fix grok)."),
}


def clause_key(number: str) -> tuple[int, int]:
    a, b = number.split(".")
    return int(a), int(b)


def clause_text(number: str) -> str | None:
    try:
        contract = CONTRACT_FILE.read_text(encoding="utf-8")
    except OSError:
        return None
    m = re.search(r"^- \*\*" + re.escape(number) + r"\*\* (.+)$", contract, re.MULTILINE)
    return m.group(1).strip() if m else None


STACK_FORMAT = "form-app-stack"
STACK_RECORD = "setup/stack.json"
BASE_STACK = "python"
STACK_FOLDERS = {"python": "backend", "go": "engine", "rust": "engine", "web": "frontend/src/engine"}
STACK_NAMES = {"python": "Python", "go": "Go", "rust": "Rust", "web": "web"}
ENGINE_FOLDER_RE = re.compile(r"^[a-z][a-z0-9_-]*(?:/[a-z][a-z0-9_-]*){0,4}\Z")
GO_MAIN_RE = re.compile(r"^(?:main|cmd/[A-Za-z0-9_-]+/main)\.go\Z")
STACK_LOOKS: dict[str, dict[str, tuple[str, str]]] = {
    "go": {
        "3.3": ("the folders setup/, frontend/, engine/, src-tauri/, agents/ and .github/workflows/", "Create the missing folder with what belongs in it; git does not keep an empty folder."),
        "3.4": ("frontend/HASHOUT_LOG.md and engine/HASHOUT_LOG.md", "Add the log beside the code: a title, then one entry per decision saying why the code is as it is."),
        "4.1": ("engine/go.mod, frontend/index.html and frontend/src/main.ts", "Add the missing file; the kit's Go stack has the smallest one that works."),
        "4.2": ("engine/main.go or engine/cmd/<program>/main.go, for package main", "Keep the engine's program as package main at engine/main.go or engine/cmd/<program>/main.go."),
        "4.3": ("every .go file under engine/ but the tests, for 127.0.0.1 and for 0.0.0.0", "Bind the engine to 127.0.0.1 and remove every 0.0.0.0."),
        "4.11": ("the require and replace lines of engine/go.mod, and whether engine/go.sum, frontend/package-lock.json and src-tauri/Cargo.lock are there", "Give each required module one version, take a replace that points at a folder out, and commit the lock files go, npm and cargo write."),
        "4.17": ("every .go file under engine/, for the word selfcheck", "Handle --selfcheck in the engine's program: mount every route, print one JSON object and exit non-zero when something is missing."),
        "6.3": ("mcp.transports in agents/manifest.json, and every .go file under engine/ for a quoted route /mcp", "Mount the engine's MCP route at /mcp, or drop http from the transports the agents script writes."),
        "8.4": ("each dependency of frontend/package.json and each direct require of engine/go.mod, against the text of NOTICE.md", "Add a NOTICE.md row naming the dependency, its licence and where it is used."),
    },
    "rust": {
        "3.3": ("the folders setup/, frontend/, engine/, src-tauri/, agents/ and .github/workflows/", "Create the missing folder with what belongs in it; git does not keep an empty folder."),
        "3.4": ("frontend/HASHOUT_LOG.md and engine/HASHOUT_LOG.md", "Add the log beside the code: a title, then one entry per decision saying why the code is as it is."),
        "4.1": ("engine/Cargo.toml, frontend/index.html and frontend/src/main.ts", "Add the missing file; the kit's Rust stack has the smallest one that works."),
        "4.2": ("engine/src/main.rs", "Keep the engine's program at engine/src/main.rs, or add one that starts the engine."),
        "4.3": ("every .rs file under engine/, for 127.0.0.1 and for 0.0.0.0", "Bind the engine to 127.0.0.1 and remove every 0.0.0.0."),
        "4.11": ("the dependencies of engine/Cargo.toml, and whether engine/Cargo.lock, frontend/package-lock.json and src-tauri/Cargo.lock are there", "Take each crate from the registry with a version, not from git, and commit the lock files cargo and npm write."),
        "4.17": ("every .rs file under engine/, for the word selfcheck", "Handle --selfcheck in the engine's program: mount every route, print one JSON object and exit non-zero when something is missing."),
        "6.3": ("mcp.transports in agents/manifest.json, and every .rs file under engine/ for a quoted route /mcp", "Serve the engine's MCP route at /mcp, or drop http from the transports the agents script writes."),
        "8.4": ("each dependency of frontend/package.json and of engine/Cargo.toml, against the text of NOTICE.md", "Add a NOTICE.md row naming the dependency, its licence and where it is used."),
    },
    "web": {
        "3.3": ("the folders setup/, frontend/, src-tauri/, agents/, .github/workflows/ and the engine module's folder setup/stack.json names", "Create the missing folder with what belongs in it; git does not keep an empty folder."),
        "3.4": ("frontend/HASHOUT_LOG.md", "Add the log beside the code: a title, then one entry per decision saying why the code is as it is."),
        "4.1": ("a .ts file in the engine module's folder, frontend/index.html and frontend/src/main.ts", "Add the missing file; the kit's web stack has the smallest one that works."),
        "4.2": ("src-tauri/src/main.rs, the one program of an app with no engine process", "Keep the shell's program at src-tauri/src/main.rs."),
        "4.3": ("every .rs file under src-tauri/, for 0.0.0.0", "Remove every 0.0.0.0: whatever the shell serves, it serves to this computer alone."),
        "4.11": ("whether frontend/package-lock.json and src-tauri/Cargo.lock are there", "Commit the lock files npm and cargo write."),
        "4.17": ("every .rs file under src-tauri/, for the word selfcheck", "Handle --selfcheck in the shell's program: print one JSON object and exit non-zero when something is missing."),
        "6.3": ("mcp.transports in agents/manifest.json, and every .rs file under src-tauri/ for a quoted route /mcp", "Drop http from the transports the agents script writes, or serve /mcp from the shell."),
        "8.4": ("each dependency of frontend/package.json, against the text of NOTICE.md", "Add a NOTICE.md row naming the dependency, its licence and where it is used."),
    },
}


def explain(number: str, app: str | None = None, stack: str = BASE_STACK) -> dict:
    looks, change = STACK_LOOKS.get(stack, {}).get(number) or LOOKS_AND_CHANGE.get(number, (REVIEW_LOOKS, REVIEW_CHANGE))
    if app:
        looks, change = (s.replace("<app>", app).replace("<id>", app.lower()) for s in (looks, change))
    text = clause_text(number) or f"(the clause's text was not found in {CONTRACT_FILE.name} beside the tool)"
    return {"text": text, "looked_at": looks, "change": change}


class Report:
    def __init__(self, folder: str) -> None:
        self.folder = folder
        self.app: str | None = None
        self.version: str | None = None
        self.stack = BASE_STACK
        self.checked: set[str] = set()
        self.problems: list[dict] = []
        self.marked: list[dict] = []
        self.licence: dict | None = None

    def check(self, *numbers: str) -> None:
        self.checked.update(numbers)

    def mark(self, number: str, message: str, file: str | None = None, line: int | None = None) -> None:
        self.checked.add(number)
        self.marked.append({"clause": number, "message": message, "file": file, "line": line})

    def fail(self, number: str, message: str, file: str | None = None, line: int | None = None) -> None:
        self.checked.add(number)
        _, level, _, rule = CLAUSE[number]
        self.problems.append({"clause": number, "level": level, "rule": rule, "message": message, "file": file, "line": line})

    def data(self) -> dict:
        order = {"MUST": 0, "SHOULD": 1}
        problems = sorted(self.problems, key=lambda p: (order[p["level"]], clause_key(p["clause"]), p["file"] or "", p["line"] or 0))
        must = {p["clause"] for p in problems if p["level"] == "MUST"}
        should = {p["clause"] for p in problems if p["level"] == "SHOULD"}
        review = [{"clause": c[0], "rule": c[3]} for c in CLAUSES if c[2] == "review"]
        return {
            "format": REPORT_FORMAT,
            "format_version": 1,
            "contract": CONTRACT_VERSION,
            "folder": self.folder,
            "app": self.app,
            "version": self.version,
            "stack": self.stack,
            "ok": not must,
            "counts": {"checked": len(self.checked), "must_failed": len(must), "should_failed": len(should), "review": len(review)},
            "problems": problems,
            "review": review,
            "marked": self.marked,
            "licence": self.licence,
            "explain": {c: explain(c, self.app, self.stack) for c in sorted(must | should, key=clause_key)},
        }


class App:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.name: str | None = None
        self._text: dict[str, str | None] = {}
        self._json: dict[str, object] = {}
        self._files: list[str] | None = None

    def inside(self, path: Path) -> bool:
        try:
            path.resolve().relative_to(self.root)
        except (OSError, ValueError):
            return False
        return True

    def path(self, rel: str) -> Path:
        return self.root / rel

    def is_file(self, rel: str) -> bool:
        p = self.path(rel)
        return self.inside(p) and p.is_file()

    def is_dir(self, rel: str) -> bool:
        p = self.path(rel)
        return self.inside(p) and p.is_dir()

    def text(self, rel: str) -> str | None:
        if rel not in self._text:
            value = None
            if self.is_file(rel):
                try:
                    data = self.path(rel).read_bytes()[:MAX_TEXT_BYTES]
                    value = data.decode("utf-8", errors="replace")
                except OSError:
                    value = None
            self._text[rel] = value
        return self._text[rel]

    def json(self, rel: str) -> object:
        if rel not in self._json:
            raw = self.text(rel)
            value: object = None
            if raw is not None:
                try:
                    value = json.loads(raw)
                except ValueError as e:
                    value = e
            self._json[rel] = value
        return self._json[rel]

    def files(self) -> list[str]:
        if self._files is None:
            found: list[str] = []
            for top, dirs, names in os.walk(self.root, followlinks=False):
                dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
                base = Path(top)
                for n in sorted(names):
                    p = base / n
                    if p.is_symlink() or not p.is_file():
                        continue
                    found.append(p.relative_to(self.root).as_posix())
            self._files = found
        return self._files

    def record_fault(self) -> str | None:
        if not self.is_file(STACK_RECORD):
            return None
        data = self.json(STACK_RECORD)
        if not isinstance(data, dict) or data.get("format") != STACK_FORMAT or data.get("format_version") != 1:
            return f"{STACK_RECORD} is not a {STACK_FORMAT} file, format version 1"
        if data.get("id") not in STACK_FOLDERS:
            return f"{STACK_RECORD} names the kit {data.get('id')!r}, which is not one of {', '.join(STACK_FOLDERS)}"
        engine = data.get("engine")
        if not isinstance(engine, dict) or not isinstance(engine.get("folder"), str) or not ENGINE_FOLDER_RE.match(engine["folder"]):
            return f"{STACK_RECORD} names no engine folder the checker can read"
        return None

    def stack(self) -> str:
        data = self.json(STACK_RECORD)
        return data["id"] if isinstance(data, dict) and self.record_fault() is None else BASE_STACK

    def engine_folder(self) -> str:
        data = self.json(STACK_RECORD)
        return data["engine"]["folder"] if isinstance(data, dict) and self.record_fault() is None else STACK_FOLDERS[BASE_STACK]

    def engine_sources(self) -> list[str]:
        stack, folder = self.stack(), self.engine_folder()
        if stack == "web":
            return [f for f in self.files() if f.startswith("src-tauri/") and f.endswith(".rs")]
        suffix = {"go": ".go", "rust": ".rs"}.get(stack, ".py")
        return [f for f in self.files() if f.startswith(folder + "/") and f.endswith(suffix) and not f.endswith("_test.go")]

    def engine_line(self, pattern: str) -> tuple[str, int, re.Match[str]] | None:
        for rel in self.engine_sources():
            text = self.text(rel) or ""
            m = re.search(pattern, text, re.MULTILINE)
            if m:
                return rel, text.count("\n", 0, m.start()) + 1, m
        return None


def line_of(text: str | None, pattern: str, flags: int = 0) -> int | None:
    if text is None:
        return None
    m = re.search(pattern, text, flags | re.MULTILINE)
    if not m:
        return None
    return text.count("\n", 0, m.start()) + 1


def find_name(app: App) -> str | None:
    names = sorted(p.name[: -len("_oc_install")] for p in app.root.iterdir() if p.name.endswith("_oc_install") and p.is_file())
    if len(names) == 1:
        return names[0]
    entries = sorted(p.stem for p in (app.root / "apps").glob("*.json") if p.stem not in ("products-row", "form-app")) if app.is_dir("apps") else []
    candidates = [n for n in entries if app.is_file(n)]
    if len(candidates) == 1:
        return candidates[0]
    return None


def check_name(app: App, r: Report) -> None:
    r.check("1.1", "1.2")
    name = find_name(app)
    if name is None:
        r.fail("1.1", "found no single <app>_oc_install at the root to name the app")
        return
    if not NAME_RE.match(name):
        r.fail("1.1", f"the registry name {name!r} does not match ^[A-Za-z][A-Za-z0-9.-]{{1,40}}$", f"{name}_oc_install")
    app.name = name
    r.app = name
    if not NEW_NAME_RE.match(name):
        r.fail("1.2", f"the registry name {name!r} is not lower case letters, digits and hyphens", f"{name}_oc_install")
    entry = app.json(f"apps/{name}.json")
    if isinstance(entry, dict) and isinstance(entry.get("catalog"), dict):
        cid = entry["catalog"].get("id")
        if cid != name:
            r.fail("1.2", f"the catalogue id {cid!r} differs from the registry name {name!r}", f"apps/{name}.json", line_of(app.text(f"apps/{name}.json"), r'"catalog"'))


LAUNCHER_MUST = ["install", "install-desktop", "desktop", "doctor", "mcp", "agents", "help"]
LAUNCHER_SHOULD = ["backend", "frontend", "build", "serve", "freeze", "clean", "version"]
BAT_MUST = ["install", "install-desktop", "desktop"]
ARM_RE = re.compile(r"^\s*([A-Za-z0-9_.\-]+(?:\s*\|\s*[A-Za-z0-9_.\-]+)*)\s*\)", re.MULTILINE)
SETUP_REF_RE = re.compile(r"setup/([A-Za-z0-9_.\-]+)")


def launcher_arms(text: str) -> dict[str, int]:
    arms: dict[str, int] = {}
    for m in ARM_RE.finditer(text):
        line = text.count("\n", 0, m.start()) + 1
        for word in m.group(1).split("|"):
            arms.setdefault(word.strip(), line)
    return arms


def arm_line(text: str, word: str, after: int = 0) -> tuple[int, str] | None:
    lines = text.splitlines()
    for i in range(after, len(lines)):
        m = ARM_RE.match(lines[i])
        if m and word in [w.strip() for w in m.group(1).split("|")]:
            return i + 1, lines[i]
    return None


ARRAY_FILL_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\+?=\(([^)]*)\)")
POSITIONAL_RE = re.compile(r"\$(?:@|[1-9]|\{(?:@|[1-9])\})")


def passes_args(body: str) -> bool:
    lines = [line for line in body.splitlines() if not line.lstrip().startswith("#")]
    if any('"$@"' in line for line in lines):
        return True
    filled = {m.group(1) for line in lines for m in ARRAY_FILL_RE.finditer(line) if POSITIONAL_RE.search(m.group(2))}
    for name in filled:
        used = f'"${{{name}[@]}}"'
        if any(used in line and not ARRAY_FILL_RE.search(line) for line in lines):
            return True
    return False


def bat_commands(text: str) -> set[str]:
    found = {m.group(1).lower() for m in re.finditer(r'=="([A-Za-z0-9_.\-]+)"', text)}
    for m in re.finditer(r"for\s+%%\w\s+in\s+\(([^)]*)\)\s+do\s+if\s+/i\s+\"%\w+%\"==\"%%\w\"", text, re.IGNORECASE):
        found.update(w.lower() for w in m.group(1).split())
    return found


def check_launcher(app: App, r: Report) -> None:
    r.check("2.1", "2.8", "2.9")
    name = app.name
    if name is None:
        return
    for rel in (f"{name}_oc_install", f"{name}_oc_install.bat"):
        if not app.is_file(rel):
            r.fail("2.8", f"{rel} is missing", rel)
    for rel in ("build_app", "build_app.bat"):
        if not app.is_file(rel):
            r.fail("2.9", f"{rel} is missing", rel)
    text = app.text(name)
    if text is None:
        r.fail("2.1", f"the launcher {name} is missing", name)
    else:
        r.check("2.2", "2.3", "2.4", "2.5")
        if not os.access(app.path(name), os.X_OK):
            r.fail("2.1", "the launcher is not executable", name)
        if text.splitlines()[:1] != ["#!/usr/bin/env bash"]:
            r.fail("2.1", "the first line is not #!/usr/bin/env bash", name, 1)
        arms = launcher_arms(text)
        if not re.search(r"\$\{1:-boot\}", text) or "boot" not in arms:
            r.fail("2.2", "no command does not boot: expected cmd=\"${1:-boot}\" and a boot arm", name)
        for word in LAUNCHER_MUST:
            if word not in arms:
                r.fail("2.2", f"no {word} arm in the command case", name)
        desk = arm_line(text, "desktop")
        build_at = None
        if desk:
            for sub in ("dev", "build"):
                found = arm_line(text, sub, desk[0])
                if not found or found[0] > desk[0] + 12:
                    r.fail("2.2", f"desktop has no {sub} sub-command", name, desk[0])
                elif sub == "build":
                    build_at = found
        for word in LAUNCHER_SHOULD:
            if word not in arms:
                r.fail("2.3", f"no {word} arm in the command case", name)
        r.check("2.12")
        if "cli" not in arms:
            r.fail("2.12", "no cli arm in the command case", name)
        inst = arm_line(text, "install")
        if inst and '"$@"' not in inst[1]:
            r.fail("2.4", "install does not pass its arguments on (\"$@\")", name, inst[0])
        if build_at:
            if '"$@"' not in build_at[1]:
                r.fail("2.4", "desktop build does not pass its arguments on (\"$@\")", name, build_at[0])
            else:
                ref = SETUP_REF_RE.search(build_at[1])
                script = f"setup/{ref.group(1)}" if ref else None
                body = app.text(script) if script else None
                if script and body is not None and not passes_args(body):
                    r.fail("2.4", "the desktop build script does not pass its arguments on to the build (\"$@\", or an array filled from them and expanded in a command)", script)
        for i, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            for m in SETUP_REF_RE.finditer(line):
                rel = f"setup/{m.group(1)}"
                if not app.is_file(rel):
                    r.fail("2.5", f"{rel} is named but missing", name, i)
    bat = app.text(f"{name}.bat")
    r.check("2.6", "2.7")
    if bat is None:
        r.fail("2.6", f"{name}.bat is missing", f"{name}.bat")
    else:
        words = bat_commands(bat)
        for word in BAT_MUST:
            if word not in words:
                r.fail("2.6", f"{name}.bat does not handle {word}", f"{name}.bat")
        for word in ["boot", "doctor", "mcp", "agents", "help"]:
            if word not in words:
                r.fail("2.7", f"{name}.bat does not handle {word}", f"{name}.bat")
    r.check("2.10")
    if app.is_dir("setup"):
        for p in sorted(app.path("setup").iterdir()):
            if not p.is_file() or p.suffix not in ("", ".sh") or p.name == "lib.sh":
                continue
            rel = f"setup/{p.name}"
            first = (app.text(rel) or "").splitlines()[:1]
            if first != ["#!/usr/bin/env bash"]:
                r.fail("2.10", "the first line is not #!/usr/bin/env bash", rel, 1)
            if p.suffix == "" and not any(k in p.name for k in ("macos", "linux")) and not app.is_file(f"{rel}.bat"):
                r.fail("2.10", f"{rel} has no .bat twin", rel)


ROOT_MUST = ["README.md", "LICENSE", "NOTICE.md", "CLAUDE.md", "AGENTS.md", ".gitignore"]
ROOT_SHOULD = ["CHANGELOG.md", "SECURITY.md", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md", ".editorconfig"]
DIRS_MUST = ["setup", "frontend", "backend", "src-tauri", "agents", ".github/workflows"]
PLANNING = ["DEV_PLAN.md", "BUILD_NOTES.md", "TEST_PLAN.md", "HASHOUT_LOG.md"]
FAMILY_ACTIONS = "nodemode-dev/formcompiler/actions/"
USES_RE = re.compile(r"^\s*-?\s*uses:\s*([^\s#]+)\s*(#.*)?$")


def run_blocks(text: str) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        m = re.match(r"^(\s*)(?:-\s*)?run:\s*(.*)$", lines[i])
        if not m:
            i += 1
            continue
        indent = len(m.group(1))
        rest = m.group(2).strip()
        if rest and rest[0] not in "|>":
            out.append((i + 1, rest))
            i += 1
            continue
        i += 1
        while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > indent):
            out.append((i + 1, lines[i]))
            i += 1
    return out


def check_layout(app: App, r: Report) -> None:
    r.check("3.1", "3.2", "3.3", "3.4", "3.5", "3.6", "3.7", "3.8")
    for rel in ROOT_MUST:
        if not app.is_file(rel):
            r.fail("3.1", f"{rel} is missing at the root", rel)
    for rel in ROOT_SHOULD:
        if not app.is_file(rel):
            r.fail("3.2", f"{rel} is missing at the root", rel)
    fault = app.record_fault()
    if fault:
        r.fail("3.3", f"{fault}, so the engine is read as Python's", STACK_RECORD)
    folder = app.engine_folder()
    for rel in [folder if d == "backend" else d for d in DIRS_MUST]:
        if not app.is_dir(rel):
            r.fail("3.3", f"the folder {rel}/ is missing", rel)
    for rel in ("frontend/HASHOUT_LOG.md",) if app.stack() == "web" else ("frontend/HASHOUT_LOG.md", f"{folder}/HASHOUT_LOG.md"):
        if not app.is_file(rel):
            r.fail("3.4", f"{rel} is missing", rel)
    for rel in ("src-tauri/HASHOUT_LOG.md", "setup/HASHOUT_LOG.md"):
        if not app.is_file(rel):
            r.fail("3.5", f"{rel} is missing", rel)
    for rel in PLANNING:
        if app.is_file(rel):
            r.fail("3.6", f"{rel} is a planning document and belongs in the sidecar", rel)
    ci_rel = ".github/workflows/ci.yml"
    ci = app.text(ci_rel)
    if ci is None:
        r.fail("3.7", "ci.yml is missing", ci_rel)
    else:
        if not re.search(r"^\s*push:", ci, re.MULTILINE) or not re.search(r"\bmain\b", ci) or "compile_v" not in ci:
            r.fail("3.7", "ci.yml does not run on a push to main and to compile_v* branches", ci_rel, line_of(ci, r"^on:"))
        if not re.search(r"^\s*pull_request:?\s*$", ci, re.MULTILINE):
            r.fail("3.7", "ci.yml does not run on pull requests", ci_rel, line_of(ci, r"^on:"))
        if not re.search(r"^\s*contents:\s*read\s*$", ci, re.MULTILINE):
            r.fail("3.7", "ci.yml does not set permissions: contents: read", ci_rel)
    if app.is_dir(".github/workflows"):
        for p in sorted(app.path(".github/workflows").iterdir()):
            if p.suffix not in (".yml", ".yaml") or not p.is_file():
                continue
            rel = f".github/workflows/{p.name}"
            text = app.text(rel) or ""
            loose = []
            for i, line in enumerate(text.splitlines(), 1):
                m = USES_RE.match(line)
                if not m or m.group(1).startswith(("./", "docker://", FAMILY_ACTIONS)):
                    continue
                ref = m.group(1).rpartition("@")[2]
                if not re.fullmatch(r"[0-9a-f]{40}", ref) or not m.group(2):
                    loose.append(i)
            if loose:
                r.fail("3.8", f"{len(loose)} action(s) not pinned to a commit SHA with a version comment", rel, loose[0])
            exprs = [n for n, line in run_blocks(text) if "${{" in line]
            if exprs:
                r.fail("3.8", f"{len(exprs)} line(s) of run scripts hold a ${{{{ }}}} expression", rel, exprs[0])


EXACT_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.\-]+)?\Z")
IDENT_RE = re.compile(r"^[a-z0-9]+(\.[a-z0-9-]+)+\Z")


def json_line(text: str | None, key: str) -> int | None:
    return line_of(text, r'"' + re.escape(key) + r'"\s*:')


def top_level_block(text: str, key: str) -> tuple[str, int] | None:
    m = re.search(r"\b" + re.escape(key) + r"\s*:\s*\{", text)
    if not m:
        return None
    depth = 0
    kept: list[str] = []
    for i in range(m.end() - 1, len(text)):
        ch = text[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return "".join(kept), m.start()
        if i >= m.end():
            kept.append(ch if depth == 1 or ch == "\n" else " ")
    return None


CSS_DECL_RE = re.compile(r"(-{0,2}[A-Za-z][A-Za-z0-9_-]*)\s*:\s*([^;{}]*)")
COLOUR_RE = re.compile(r"#[0-9A-Fa-f]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(")


def raw_colours(css: str) -> list[int]:
    blank = lambda m: re.sub(r"[^\n]", " ", m.group(0))
    css = re.sub(r"/\*.*?\*/", blank, css, flags=re.DOTALL)
    css = re.sub(r"url\([^)]*\)", blank, css)
    lines = []
    for m in CSS_DECL_RE.finditer(css):
        if m.group(1).startswith("--"):
            continue
        c = COLOUR_RE.search(m.group(2))
        if c:
            lines.append(css.count("\n", 0, m.start(2) + c.start()) + 1)
    return lines


def pinned_port(text: str, value: str) -> bool:
    m = re.fullmatch(r"([0-9]+|[A-Za-z_$][A-Za-z0-9_$]*)(?:\s*[+-]\s*[0-9]+)?", value)
    if not m:
        return False
    name = m.group(1)
    return name.isdigit() or bool(re.search(r"\bconst\s+" + re.escape(name) + r"\s*=\s*[0-9]+\s*;?\s*$", text, re.MULTILINE))


def port_number(text: str, value: str) -> int | None:
    m = re.fullmatch(r"([0-9]+|[A-Za-z_$][A-Za-z0-9_$]*)(?:\s*([+-])\s*([0-9]+))?", value)
    if not m:
        return None
    if m.group(1).isdigit():
        base = int(m.group(1))
    else:
        const = re.search(r"\bconst\s+" + re.escape(m.group(1)) + r"\s*=\s*([0-9]+)\s*;?\s*$", text, re.MULTILINE)
        if not const:
            return None
        base = int(const.group(1))
    step = int(m.group(3) or 0)
    return base - step if m.group(2) == "-" else base + step


def toml_of(text: str | None) -> dict:
    try:
        return tomllib.loads(text or "")
    except tomllib.TOMLDecodeError:
        return {}


def go_requires(text: str | None) -> list[tuple[str, str, bool, int]]:
    out = []
    block = ""
    for i, line in enumerate((text or "").splitlines(), 1):
        code, _, note = line.partition("//")
        words = code.split()
        if not words:
            continue
        if words[-1] == "(":
            block = words[0]
        elif words[0] == ")":
            block = ""
        elif block == "require" or words[0] == "require":
            words = words[1:] if words[0] == "require" else words
            out.append((words[0], words[1] if len(words) > 1 else "", "indirect" in note, i))
    return out


def crate_dependencies(text: str | None) -> dict[str, object]:
    data = toml_of(text)
    tables = [data, *(t for t in (data.get("target") or {}).values() if isinstance(t, dict))]
    found: dict[str, object] = {}
    for table in tables:
        for group in ("dependencies", "build-dependencies"):
            found.update(table.get(group) or {})
    return found


def check_other_engine(app: App, r: Report) -> None:
    stack, folder = app.stack(), app.engine_folder()
    sources = app.engine_sources()
    if stack == "web":
        if not any(f.startswith(folder + "/") and f.endswith(".ts") for f in app.files()):
            r.fail("4.1", f"{folder}/ holds no TypeScript, and the app's engine is a module there", folder)
        if not app.is_file("src-tauri/src/main.rs"):
            r.fail("4.2", "src-tauri/src/main.rs is missing", "src-tauri/src/main.rs")
    elif stack == "go":
        if not app.is_file(f"{folder}/go.mod"):
            r.fail("4.1", f"{folder}/go.mod is missing", f"{folder}/go.mod")
        if not any(GO_MAIN_RE.match(f[len(folder) + 1:]) and re.search(r"^package main\b", app.text(f) or "", re.MULTILINE) for f in sources):
            r.fail("4.2", f"no package main at {folder}/main.go or {folder}/cmd/<program>/main.go", f"{folder}/main.go")
    else:
        if not app.is_file(f"{folder}/Cargo.toml"):
            r.fail("4.1", f"{folder}/Cargo.toml is missing", f"{folder}/Cargo.toml")
        if not app.is_file(f"{folder}/src/main.rs"):
            r.fail("4.2", f"{folder}/src/main.rs is missing", f"{folder}/src/main.rs")
    if stack != "web" and not app.engine_line(r"127\.0\.0\.1"):
        r.fail("4.3", "the engine never names 127.0.0.1", folder)
    wide = app.engine_line(r"0\.0\.0\.0")
    if wide:
        r.fail("4.3", "the engine names 0.0.0.0", wide[0], wide[1])
    r.check("4.17")
    if not app.engine_line(r"(?i)self-?check"):
        r.fail("4.17", "the program does not handle --selfcheck", folder)
    if stack == "go":
        mod = app.text(f"{folder}/go.mod")
        needed = go_requires(mod)
        for name, version, _, line in needed:
            if not re.match(r"^v[0-9]+\.[0-9]+\.[0-9]+", version):
                r.fail("4.11", f"{name} names no version", f"{folder}/go.mod", line)
        local = line_of(mod, r"=>\s*\.{0,2}/")
        if local:
            r.fail("4.11", "a replace line points at a folder", f"{folder}/go.mod", local)
        if needed and not app.is_file(f"{folder}/go.sum"):
            r.fail("4.11", f"the lock file {folder}/go.sum is missing", f"{folder}/go.sum")
    elif stack == "rust":
        text = app.text(f"{folder}/Cargo.toml")
        for name, value in crate_dependencies(text).items():
            if isinstance(value, dict) and "git" in value:
                r.fail("4.11", f"{name} is taken from git, not from the registry with a version", f"{folder}/Cargo.toml", line_of(text, r"^\s*" + re.escape(name) + r"\s*="))
        if not app.is_file(f"{folder}/Cargo.lock"):
            r.fail("4.11", f"the lock file {folder}/Cargo.lock is missing", f"{folder}/Cargo.lock")


def check_engine_window(app: App, r: Report) -> None:
    r.check("4.1", "4.2", "4.3", "4.4", "4.5", "4.6", "4.7", "4.8", "4.9", "4.10", "4.11")
    python = app.stack() == BASE_STACK
    for rel in ("backend/app/main.py", "frontend/index.html", "frontend/src/main.ts"):
        if (python or not rel.startswith("backend/")) and not app.is_file(rel):
            r.fail("4.1", f"{rel} is missing", rel)
    lid = (app.name or "").lower()
    if not python:
        check_other_engine(app, r)
    engine_rel = f"backend/{lid}_engine.py"
    engine = app.text(engine_rel) if lid else None
    if not python:
        pass
    elif engine is None:
        r.fail("4.2", f"the frozen engine entry {engine_rel} is missing", engine_rel)
    else:
        if "127.0.0.1" not in engine:
            r.fail("4.3", "the frozen engine entry never names 127.0.0.1", engine_rel)
        wide = line_of(engine, r"0\.0\.0\.0")
        if wide:
            r.fail("4.3", "the frozen engine entry names 0.0.0.0", engine_rel, wide)
        r.check("4.17")
        if "--selfcheck" not in engine:
            r.fail("4.17", "the frozen engine entry does not handle --selfcheck", engine_rel)
    vite_rel = next((f"frontend/vite.config.{x}" for x in ("ts", "mts", "js", "mjs") if app.is_file(f"frontend/vite.config.{x}")), None)
    if vite_rel is None:
        r.fail("4.4", "frontend/vite.config.ts is missing", "frontend/vite.config.ts")
    else:
        vite = app.text(vite_rel) or ""
        ports: dict[str, int | None] = {}
        for m in re.finditer(r"\bhost\s*:\s*([^,\n}]+)", vite):
            if m.group(1).strip() != "false":
                r.fail("4.4", f"host is {m.group(1).strip()}, not false", vite_rel, vite.count("\n", 0, m.start()) + 1)
        for block in ("server", "preview"):
            found = top_level_block(vite, block)
            if found is None:
                r.fail("4.4", f"no {block}: {{ ... }} block the checker can read", vite_rel)
                continue
            body, at = found
            line = vite.count("\n", 0, at) + 1
            if not re.search(r"\bhost\s*:\s*false\b", body):
                r.fail("4.4", f"the {block} block does not set host: false", vite_rel, line)
            if not re.search(r"\bstrictPort\s*:\s*true\b", body):
                r.fail("4.4", f"the {block} block does not set strictPort: true", vite_rel, line)
            port = re.search(r"\bport\s*:\s*([^,\n}]+)", body)
            if port is None:
                r.fail("4.4", f"the {block} block pins no port", vite_rel, line)
            elif not pinned_port(vite, port.group(1).strip()):
                r.fail("4.4", f"the {block} port {port.group(1).strip()} is not a number or a constant set to one", vite_rel, line)
            else:
                ports[block] = port_number(vite, port.group(1).strip())
        r.check("4.18")
        if ports.get("server") is not None and ports.get("preview") is not None and ports["preview"] != ports["server"] + 1:
            r.fail("4.18", f"the preview port {ports['preview']} is not the window port {ports['server']} plus one", vite_rel, line_of(vite, r"\bpreview\s*:\s*\{"))
    conf_rel = "src-tauri/tauri.conf.json"
    conf = app.json(conf_rel)
    conf_text = app.text(conf_rel)
    if not isinstance(conf, dict):
        r.fail("4.5", "tauri.conf.json is missing or is not one JSON object", conf_rel)
    else:
        if not conf.get("productName"):
            r.fail("4.5", "productName is missing", conf_rel)
        ident = conf.get("identifier")
        if not isinstance(ident, str) or not IDENT_RE.match(ident):
            r.fail("4.5", f"identifier {ident!r} does not match ^[a-z0-9]+(\\.[a-z0-9-]+)+$", conf_rel, json_line(conf_text, "identifier"))
        elif lid and ident != f"ai.nodemode.{lid}":
            r.fail("4.6", f"identifier {ident} is not ai.nodemode.{lid}", conf_rel, json_line(conf_text, "identifier"))
        if not isinstance(conf.get("version"), str):
            r.fail("4.5", "version is missing", conf_rel)
        if (conf.get("build") or {}).get("frontendDist") != "../frontend/dist":
            r.fail("4.5", "build.frontendDist is not ../frontend/dist", conf_rel, json_line(conf_text, "frontendDist"))
        windows = ((conf.get("app") or {}).get("windows") or []) if isinstance(conf.get("app"), dict) else []
        first = windows[0] if windows and isinstance(windows[0], dict) else {}
        if first.get("label") != "splash" or first.get("visible") is not False:
            r.fail("4.9", "the first window is not a hidden splash (label splash, visible false)", conf_rel, json_line(conf_text, "windows"))
    tokens_rel = "frontend/src/styles/tokens.css"
    tokens = app.text(tokens_rel)
    if tokens is None:
        r.fail("4.7", "the tokens file is missing", tokens_rel)
    elif not re.search(r"--z-[A-Za-z0-9-]+\s*:", tokens):
        r.fail("4.7", "the tokens file defines no --z-* layer scale", tokens_rel)
    r.check("4.16")
    for rel in app.files():
        if not rel.startswith("frontend/src/") or rel == tokens_rel:
            continue
        if rel.endswith(".css"):
            n = line_of(app.text(rel), r"z-index\s*:\s*-?[0-9]")
            if n:
                r.fail("4.7", "a numeric z-index outside the tokens file", rel, n)
            if not rel.startswith("frontend/src/dock/"):
                raw = raw_colours(app.text(rel) or "")
                if raw:
                    r.fail("4.16", f"{len(raw)} raw colour literal(s) outside a custom property", rel, raw[0])
        elif rel.endswith((".ts", ".js")):
            n = line_of(app.text(rel), r"zIndex\s*[=:]\s*['\"`]?-?[0-9]")
            if n:
                r.fail("4.7", "a numeric zIndex set from script", rel, n)
    html = app.text("frontend/index.html")
    if html is not None:
        if not re.search(r"<html[^>]*\bdata-theme=", html):
            r.fail("4.8", "<html> has no data-theme attribute", "frontend/index.html", line_of(html, r"<html"))
        module = re.search(r"<script[^>]*type=[\"']module[\"'][^>]*>", html)
        inline = re.search(r"<script(?![^>]*\bsrc=)[^>]*>\s*\S", html)
        if not inline or (module and inline.start() > module.start()):
            r.fail("4.8", "no inline script boots the theme before the module script", "frontend/index.html", line_of(html, r"<script[^>]*type=[\"']module"))
    pkg_rel = "frontend/package.json"
    pkg = app.json(pkg_rel)
    pkg_text = app.text(pkg_rel)
    if not isinstance(pkg, dict):
        r.fail("4.10", "frontend/package.json is missing or is not one JSON object", pkg_rel)
    else:
        for group in ("dependencies", "devDependencies"):
            for dep, ver in (pkg.get(group) or {}).items():
                if not isinstance(ver, str) or not EXACT_RE.match(ver):
                    r.fail("4.10", f"{dep} {ver} is not pinned to an exact version", pkg_rel, json_line(pkg_text, dep))
                if "icon" in dep.lower():
                    r.fail("4.10", f"{dep} is an icon library", pkg_rel, json_line(pkg_text, dep))
    req_rel = "backend/requirements.txt"
    req = app.text(req_rel)
    if not python:
        pass
    elif req is None:
        r.fail("4.11", "backend/requirements.txt is missing", req_rel)
    else:
        for i, line in enumerate(req.splitlines(), 1):
            spec = line.split("#", 1)[0].strip()
            if not spec or spec.startswith("-"):
                continue
            if not re.match(r"^[A-Za-z0-9._\-\[\],]+\s*==\s*[0-9A-Za-z.+!\-]+(\s*;.*)?$", spec):
                r.fail("4.11", f"{spec} is not pinned with ==", req_rel, i)
    for rel in ("frontend/package-lock.json", "src-tauri/Cargo.lock"):
        if not app.is_file(rel):
            r.fail("4.11", f"the lock file {rel} is missing", rel)


MANIFEST_KEYS = ["format", "version", "app", "mcp", "skills", "dock", "extensions"]
MCP_KEYS = {"tools", "read_only", "approval_gated", "transports"}
MCP_OPTIONAL = {"dispatch", "launch"}
ITEM_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}\Z")
HOST_API_RE = re.compile(r"^(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*)){0,2}\Z")


def names_problem(value: object) -> str | None:
    if not isinstance(value, list):
        return "is not a list"
    if any(not isinstance(v, str) or not ITEM_RE.match(v) for v in value):
        return "holds a name that does not match ^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$"
    if len(set(value)) != len(value):
        return "names one item twice"
    return None


def manifest_problems(m: dict) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for key in MANIFEST_KEYS:
        if key not in m:
            out.append((key, f"{key} is required"))
    for key in m:
        if key not in MANIFEST_KEYS:
            out.append((key, f"{key} is not a manifest key"))
    if m.get("format") != "form-agent-manifest":
        out.append(("format", "format must be form-agent-manifest"))
    if m.get("version") != 1 or isinstance(m.get("version"), bool):
        out.append(("version", "version must be 1"))
    if not isinstance(m.get("app"), str) or not m.get("app"):
        out.append(("app", "app must be the registry name"))
    mcp = m.get("mcp")
    if mcp is not None:
        if not isinstance(mcp, dict):
            out.append(("mcp", "mcp must be null or an object"))
        else:
            for key in sorted(MCP_KEYS - set(mcp)):
                out.append(("mcp", f"mcp.{key} is required"))
            launch = mcp.get("launch")
            if "launch" in mcp and (not isinstance(launch, dict) or set(launch) != {"binary", "args"} or not isinstance(launch.get("binary"), str) or not ITEM_RE.match(launch["binary"]) or not isinstance(launch.get("args"), list) or not launch["args"] or any(not isinstance(a, str) or not a for a in launch["args"])):
                out.append(("launch", "mcp.launch must be {binary, args}: the bundled program's name and the words that start its server, such as [\"run\", \"mcp\"]"))
            for key in sorted(set(mcp) - MCP_KEYS - MCP_OPTIONAL):
                out.append((key, f"mcp.{key} is not a manifest key"))
            tools = mcp.get("tools") if isinstance(mcp.get("tools"), list) else []
            for key in ("tools", "read_only", "approval_gated"):
                if key in mcp:
                    bad = names_problem(mcp[key])
                    if bad:
                        out.append((key, f"mcp.{key} {bad}"))
                    elif key != "tools" and not set(mcp[key]) <= set(tools):
                        out.append((key, f"mcp.{key} names a tool that mcp.tools does not list"))
            tr = mcp.get("transports")
            if "transports" in mcp and (not isinstance(tr, list) or not tr or len(set(map(str, tr))) != len(tr) or any(t not in ("stdio", "http") for t in tr)):
                out.append(("transports", "mcp.transports must list stdio, http or both, once each"))
            if "dispatch" in mcp:
                d = mcp["dispatch"]
                if not isinstance(d, list) or not d:
                    out.append(("dispatch", "mcp.dispatch must be a non-empty list when present"))
                else:
                    seen = set()
                    for item in d:
                        ok = isinstance(item, dict) and set(item) == {"tool", "reaches"} and item.get("tool") in tools and isinstance(item.get("reaches"), int) and not isinstance(item.get("reaches"), bool) and item["reaches"] >= 1 and item["tool"] not in seen
                        if not ok:
                            out.append(("dispatch", "each mcp.dispatch item is {tool, reaches}: a listed tool, once, and a whole number of at least 1"))
                            break
                        seen.add(item["tool"])
    skills = m.get("skills")
    if not isinstance(skills, list) or any(not isinstance(s, dict) or set(s) != {"name", "sub_skills"} or not isinstance(s.get("name"), str) or not ITEM_RE.match(s["name"]) or names_problem(s.get("sub_skills")) for s in skills):
        out.append(("skills", "skills must be a list of {name, sub_skills} with valid names"))
    dock = m.get("dock")
    if not isinstance(dock, dict) or set(dock) != {"present", "positions", "tabs"}:
        out.append(("dock", "dock must be {present, positions, tabs}"))
    else:
        pos = dock.get("positions")
        if not isinstance(dock.get("present"), bool):
            out.append(("present", "dock.present must be true or false"))
        if not isinstance(pos, list) or any(p not in ("left", "right", "bottom", "floating") for p in pos) or len(set(map(str, pos))) != len(pos):
            out.append(("positions", "dock.positions must use left, right, bottom and floating, once each"))
        bad = names_problem(dock.get("tabs"))
        if bad:
            out.append(("tabs", f"dock.tabs {bad}"))
    ext = m.get("extensions")
    if ext is not None and (not isinstance(ext, dict) or set(ext) != {"host_api"} or not isinstance(ext.get("host_api"), str) or not HOST_API_RE.match(ext["host_api"])):
        out.append(("extensions", "extensions must be null or {host_api: \"<version>\"}"))
    return out


def starts_server(server: object, name: str) -> bool:
    if not isinstance(server, dict):
        return False
    url = server.get("url")
    if isinstance(url, str):
        return bool(re.fullmatch(r"https?://(127\.0\.0\.1|localhost|\[::1\])(:[0-9]+)?/mcp/?", url))
    command, args = server.get("command"), server.get("args")
    if not isinstance(command, str) or not isinstance(args, list) or not args:
        return False
    program = re.split(r"[/\\]", command)[-1]
    return program.lower() in (name.lower(), f"{name.lower()}.bat") and (args[0] == "mcp" or args[:2] == ["run", "mcp"])


def check_agents(app: App, r: Report) -> None:
    r.check("6.1", "6.2", "6.5", "6.6", "6.7", "5.4")
    lid = (app.name or "").lower()
    mcp_conf = app.json(".mcp.json")
    if not isinstance(mcp_conf, dict) or not isinstance(mcp_conf.get("mcpServers"), dict):
        r.fail("6.1", ".mcp.json is missing or has no mcpServers", ".mcp.json")
    elif lid and lid not in mcp_conf["mcpServers"]:
        r.fail("6.1", f"mcpServers has no server named {lid}", ".mcp.json", json_line(app.text(".mcp.json"), "mcpServers"))
    elif lid and not starts_server(mcp_conf["mcpServers"][lid], app.name or ""):
        r.fail("6.1", f"the {lid} server neither runs the launcher's mcp command nor names a loopback /mcp address", ".mcp.json", json_line(app.text(".mcp.json"), lid))
    codex = app.text(".codex/config.toml")
    if codex is None or not re.search(r"^\[mcp_servers\." + re.escape(lid) + r"\]", codex, re.MULTILINE):
        r.fail("6.2", f".codex/config.toml does not register the {lid} server", ".codex/config.toml")
    cursor = app.json(".cursor/mcp.json")
    if not isinstance(cursor, dict) or lid not in (cursor.get("mcpServers") or {}):
        r.fail("6.2", f".cursor/mcp.json does not register the {lid} server", ".cursor/mcp.json")
    settings = app.json(".claude/settings.json")
    attribution = settings.get("attribution") if isinstance(settings, dict) else None
    if not isinstance(attribution, dict) or attribution.get("commit") != "" or attribution.get("pr") != "" or attribution.get("sessionUrl") is not False:
        r.fail("6.2", "attribution is not turned off (commit and pr empty, sessionUrl false)", ".claude/settings.json")
    sync_rel = "setup/agents.py"
    sync = app.text(sync_rel)
    if sync is None:
        r.fail("6.5", "the agents script setup/agents.py is missing", sync_rel)
    elif not re.search(r"\bsync\b", sync) or "--check" not in sync:
        r.fail("6.5", "the agents script does not handle sync and --check", sync_rel)
    ci = app.text(".github/workflows/ci.yml")
    if ci is not None and not re.search(r"agents(\.py)?\s+(check|sync\s+--check)\b", ci):
        r.fail("5.4", "ci.yml runs neither agents check nor agents sync --check", ".github/workflows/ci.yml")
    man_rel = "agents/manifest.json"
    man = app.json(man_rel)
    man_text = app.text(man_rel)
    if man is None:
        r.fail("6.6", "agents/manifest.json is missing", man_rel)
        return
    if not isinstance(man, dict):
        r.fail("6.6", f"agents/manifest.json is not one JSON object ({man})", man_rel)
        return
    for key, message in manifest_problems(man):
        r.fail("6.6", message, man_rel, json_line(man_text, key))
    if app.name and str(man.get("app", "")).lower() != lid:
        r.fail("6.7", f"app is {man.get('app')!r}, not {app.name!r}", man_rel, json_line(man_text, "app"))
    mcp = man.get("mcp")
    if isinstance(mcp, dict) and "http" in (mcp.get("transports") or []):
        r.check("6.3")
        if not app.engine_line(r"[\"'`](?:[A-Z]+ )?/mcp[\"'`]"):
            r.fail("6.3", "the manifest lists http but no engine route serves /mcp", man_rel, json_line(man_text, "transports"))


ARCHIVES = (".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar", ".skill")
PACK_SKIP = (".DS_Store",)
XML_TAG_RE = re.compile(r"<[A-Za-z/!?][^>]*>")
DOCK_MIN = (2, 2, 1)


def front_matter(text: str) -> dict[str, str] | None:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    out: dict[str, str] = {}
    i = 1
    while i < len(lines) and lines[i].strip() != "---":
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", lines[i])
        i += 1
        if not m:
            continue
        key, value = m.group(1), m.group(2).strip()
        if value in (">", ">-", "|", "|-", ">+", "|+"):
            block = []
            while i < len(lines) and lines[i].strip() != "---" and (not lines[i].strip() or lines[i][:1] in (" ", "\t")):
                block.append(lines[i].strip())
                i += 1
            value = (" " if value.startswith(">") else "\n").join(b for b in block if b)
        elif value.startswith('"') and value.endswith('"') and len(value) >= 2:
            try:
                value = json.loads(value)
            except ValueError:
                value = value[1:-1]
        elif value.startswith("'") and value.endswith("'") and len(value) >= 2:
            value = value[1:-1].replace("''", "'")
        out[key] = value
    if i >= len(lines):
        return None
    return out


def skills_root(app: App) -> str:
    if app.is_dir("skills") and any(p.is_dir() and (p / "SKILL.md").is_file() for p in app.path("skills").iterdir()):
        return "skills"
    return ".claude/skills"


def packs_in(app: App, root: str) -> list[str]:
    if not app.is_dir(root):
        return []
    return sorted(p.name for p in app.path(root).iterdir() if p.is_dir() and (p / "SKILL.md").is_file())


def version_tuple(v: object) -> tuple[int, ...] | None:
    if not isinstance(v, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", v):
        return None
    return tuple(int(x) for x in v.split("."))


def check_skills_dock(app: App, r: Report) -> None:
    import hashlib

    r.check("6.8", "6.9", "6.10", "6.11", "6.12", "6.13")
    lid = (app.name or "").lower()
    root = skills_root(app)
    packs = packs_in(app, root)
    if not packs:
        r.fail("6.8", "no skills folder with a pack: neither skills/ nor .claude/skills holds a folder with a SKILL.md", root)
    entry = app.json(f"apps/{app.name}.json") if app.name else None
    named = entry.get("agents", {}).get("skills") if isinstance(entry, dict) and isinstance(entry.get("agents"), dict) else None
    if isinstance(named, str) and named.rstrip("/") != root:
        r.fail("6.8", f"the entry names {named!r} as the skills folder, but the packs are in {root}", f"apps/{app.name}.json", json_line(app.text(f"apps/{app.name}.json"), "skills"))
    files = app.files()
    sub_found: dict[str, list[str]] = {}
    for pack in packs:
        rel = f"{root}/{pack}/SKILL.md"
        fm = front_matter(app.text(rel) or "")
        if fm is None:
            r.fail("6.9", "SKILL.md does not start with front matter between --- lines", rel, 1)
        else:
            name = fm.get("name")
            desc = fm.get("description")
            if not name:
                r.fail("6.9", "the front matter has no name", rel, line_of(app.text(rel), r"^---"))
            elif name != pack or len(name) > 64:
                r.fail("6.9", f"name {name!r} is not the folder's name or is over 64 characters", rel, line_of(app.text(rel), r"^name:"))
            if not desc:
                r.fail("6.9", "the front matter has no description", rel, line_of(app.text(rel), r"^---"))
            elif len(desc) > 1024:
                r.fail("6.9", f"the description is {len(desc)} characters, over 1024", rel, line_of(app.text(rel), r"^description:"))
            for key, value in (("name", name), ("description", desc)):
                if value and XML_TAG_RE.search(value):
                    r.fail("6.9", f"the {key} holds an XML tag", rel, line_of(app.text(rel), rf"^{key}:"))
        prefix = f"{root}/{pack}/"
        mine = [f for f in files if f.startswith(prefix) and not f.endswith(".pyc") and f.rsplit("/", 1)[-1] not in PACK_SKIP]
        for f in mine:
            if f.lower().endswith(ARCHIVES):
                r.fail("6.10", "an archive file in a skill pack", f)
        if len(mine) > 200:
            r.fail("6.10", f"the pack holds {len(mine)} files, over 200", f"{root}/{pack}")
        size = sum(app.path(f).stat().st_size for f in mine)
        if size >= 30 * 1024 * 1024:
            r.fail("6.10", f"the pack is {size} bytes, not under 30 MB", f"{root}/{pack}")
        subdir = f"{root}/{pack}/sub-skills"
        sub_found[pack] = sorted(p.name for p in app.path(subdir).iterdir() if p.is_dir() and (p / "SUB-SKILL.md").is_file()) if app.is_dir(subdir) else []
    if packs and f"{lid}-harness" not in packs:
        r.fail("6.12", f"no pack named {lid}-harness", root)
    if len(packs) == 1:
        r.fail("6.12", "only one pack; a harness pack and a driving pack are expected", root)
    for mirror in (".claude/skills", ".agents/skills"):
        if mirror == root:
            continue
        for pack in packs:
            src = app.path(f"{root}/{pack}/SKILL.md")
            dst_rel = f"{mirror}/{pack}/SKILL.md"
            if not app.is_file(dst_rel) or app.path(dst_rel).read_bytes() != src.read_bytes():
                r.fail("6.13", f"{pack} is not mirrored unchanged into {mirror}", dst_rel)
    man_rel = "agents/manifest.json"
    man = app.json(man_rel)
    man_text = app.text(man_rel)
    if isinstance(man, dict) and isinstance(man.get("skills"), list):
        listed = [s.get("name") for s in man["skills"] if isinstance(s, dict)]
        if listed != packs:
            r.fail("6.11", f"the manifest lists {listed} but the skills folder holds {packs}", man_rel, json_line(man_text, "skills"))
        for s in man["skills"]:
            if isinstance(s, dict) and s.get("name") in sub_found and sorted(s.get("sub_skills") or []) != sub_found[s["name"]]:
                r.fail("6.11", f"the sub-skills listed for {s['name']} are not the folders under its sub-skills/", man_rel, line_of(man_text, r'"' + re.escape(s["name"]) + r'"'))
    if isinstance(man, dict) and isinstance(man.get("mcp"), dict):
        r.check("5.3")
        if not man["mcp"].get("tools"):
            r.fail("5.3", "the manifest lists no MCP tool", man_rel, json_line(man_text, "tools"))
        refs = [f for f in files if f.startswith(f"{root}/") and "/references/" in f and re.search(r"tool|command", f.rsplit("/", 1)[-1], re.IGNORECASE)]
        if not refs:
            r.fail("5.3", "no pack carries a generated tool or command reference under references/", root)
    dock = man.get("dock") if isinstance(man, dict) else None
    if isinstance(dock, dict) and dock.get("present") is True:
        r.check("6.14", "6.15")
        folder = "frontend/src/dock"
        dm_rel = f"{folder}/MANIFEST.json"
        dm = app.json(dm_rel)
        if not isinstance(dm, dict) or dm.get("module") != "dock" or not isinstance(dm.get("files"), dict) or version_tuple(dm.get("version")) is None:
            r.fail("6.14", "the dock module's MANIFEST.json is missing or does not name module dock, a version and its files", dm_rel)
        else:
            present = sorted(p.name for p in app.path(folder).iterdir() if p.is_file() and p.name != "MANIFEST.json")
            listed = dm["files"]
            for n in present:
                if n not in listed:
                    r.fail("6.14", f"{n} is in the dock folder but not in its MANIFEST.json", f"{folder}/{n}")
                elif hashlib.sha256(app.path(f"{folder}/{n}").read_bytes()).hexdigest() != listed[n]:
                    r.fail("6.14", f"{n} differs from the SHA-256 in MANIFEST.json: the module was edited", f"{folder}/{n}")
            for n in listed:
                if n not in present:
                    r.fail("6.14", f"{n} is listed in MANIFEST.json but missing", dm_rel, line_of(app.text(dm_rel), r'"' + re.escape(n) + r'"'))
            if version_tuple(dm.get("version")) < DOCK_MIN:
                r.fail("6.15", f"the dock module is {dm.get('version')}, older than 2.2.1", dm_rel, json_line(app.text(dm_rel), "version"))
        if not app.is_file("frontend/src/dock-adapter.ts"):
            r.fail("6.15", "the dock is not reached through frontend/src/dock-adapter.ts", "frontend/src/dock-adapter.ts")


PROGRAM_ARMS = ("claude", "codex", "cursor", "antigravity")


def check_programs(app: App, r: Report) -> None:
    r.check("6.17", "6.18", "6.19")
    lid = (app.name or "").lower()
    gravity = app.json(".agents/mcp_config.json")
    servers = gravity.get("mcpServers") if isinstance(gravity, dict) else None
    if not isinstance(servers, dict) or lid not in servers:
        r.fail("6.17", f".agents/mcp_config.json does not register the {lid} server for Antigravity", ".agents/mcp_config.json")
    agents_md = app.text("AGENTS.md") or ""
    for word in ("CLAUDE.md", f"./{app.name} mcp" if app.name else ""):
        if word and word not in agents_md:
            r.fail("6.17", f"AGENTS.md does not name {word}", "AGENTS.md")
    rules = [p for p in sorted(app.path(".cursor/rules").glob("*.mdc")) if app.inside(p)] if app.is_dir(".cursor/rules") else []
    good = False
    for p in rules:
        text = app.text(p.relative_to(app.root).as_posix()) or ""
        meta = front_matter(text) or {}
        good = good or (meta.get("alwaysApply") == "true" and "AGENTS.md" in text)
    if not good:
        r.fail("6.17", "no .mdc rule under .cursor/rules applies always and sends Cursor to AGENTS.md", ".cursor/rules")
    if app.name:
        launcher = app.text(app.name) or ""
        arms = launcher_arms(launcher)
        twin = app.text(f"{app.name}.bat")
        for arm in PROGRAM_ARMS:
            if arm not in arms:
                r.fail("6.18", f"the launcher has no {arm} arm that starts that program with the app attached", app.name)
            if twin is not None and not re.search(r'"%CMD%"=="' + arm + r'"', twin, re.IGNORECASE):
                r.fail("6.18", f"the batch twin has no {arm} arm", f"{app.name}.bat")
        script = app.text("setup/agents.py") or ""
        if not re.search(r"""["']status["']""", script):
            r.fail("6.18", "the agents script has no status command", "setup/agents.py")
    man = app.json("agents/manifest.json")
    dock = man.get("dock") if isinstance(man, dict) else None
    if isinstance(dock, dict) and dock.get("present") is True:
        tabs = set(t for t in dock.get("tabs") or [] if isinstance(t, str))
        missing = [p for p in PROGRAM_ARMS if p not in tabs and not (p == "claude" and "claude-code" in tabs)]
        if missing:
            r.fail("6.19", f"the manifest's dock tabs do not name {', '.join(missing)}", "agents/manifest.json", json_line(app.text("agents/manifest.json"), "tabs"))
        adapter = app.text("frontend/src/dock-adapter.ts") or ""
        absent = [p for p in PROGRAM_ARMS if f"'{p}'" not in adapter and f'"{p}"' not in adapter]
        if absent:
            r.fail("6.19", f"frontend/src/dock-adapter.ts does not offer {', '.join(absent)}", "frontend/src/dock-adapter.ts")


FAMILY_FILE = Path(__file__).resolve().parent.parent / "family.json"
HUE_RE = re.compile(r"^#[0-9a-f]{6}\Z")
TEMPLATE_KIND = "starter"
THEME_IDS = ("form-dark", "amoled")
FINDER_MIN = (1, 2, 0)
FAMILY_DOCK_MIN = (2, 3, 1)


def load_family(path: Path = FAMILY_FILE) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"apps": [], "reserved": set()}
    if not isinstance(data, dict) or data.get("format") != "form-family" or not isinstance(data.get("apps"), list):
        return {"apps": [], "reserved": set()}
    apps = []
    for a in data["apps"]:
        if isinstance(a, dict) and isinstance(a.get("id"), str):
            ports = [p for p in a.get("ports") or [] if isinstance(p, int)]
            hue = a.get("hue") if isinstance(a.get("hue"), str) else None
            apps.append({"id": a["id"].lower(), "name": str(a.get("name") or a["id"]), "hue": hue.lower() if hue else None, "ports": ports})
    reserved = data.get("reserved_ports", {}).get("ports", []) if isinstance(data.get("reserved_ports"), dict) else []
    return {"apps": apps, "reserved": {p for p in reserved if isinstance(p, int)}}


def hue_distance(a: str, b: str) -> int:
    x, y = int(a[1:], 16), int(b[1:], 16)
    return max(abs(((x >> s) & 255) - ((y >> s) & 255)) for s in (16, 8, 0))


def app_ports(app: App) -> dict[str, int]:
    found: dict[str, int] = {}
    vite_rel = next((f"frontend/vite.config.{x}" for x in ("ts", "mts", "js", "mjs") if app.is_file(f"frontend/vite.config.{x}")), None)
    vite = app.text(vite_rel) if vite_rel else None
    if vite:
        for block in ("server", "preview"):
            got = top_level_block(vite, block)
            port = re.search(r"\bport\s*:\s*([^,\n}]+)", got[0]) if got else None
            n = port_number(vite, port.group(1).strip()) if port else None
            if n is not None:
                found["window" if block == "server" else "preview"] = n
    if app.stack() != BASE_STACK:
        line = app.engine_line(r"(?i)\b(?:default|engine)_?port\b[^=\n]*=\s*\"?([0-9]{4,5})\b") if app.stack() != "web" else None
        if line:
            found["engine"] = int(line[2].group(1))
        return found
    config = app.text("backend/app/core/config.py") or ""
    m = re.search(r"^[A-Z_]*PORT[A-Z_]*\s*=\s*(?:int\([^)]*?)?([0-9]{4,5})\b", config, re.MULTILINE)
    if m:
        found["engine"] = int(m.group(1))
    return found


def app_hue(app: App) -> str | None:
    row = app.json("apps/products-row.json")
    if isinstance(row, dict) and isinstance(row.get("hue"), str):
        return row["hue"].lower()
    m = re.search(r"--app-hue\s*:\s*(#[0-9a-fA-F]{6})\b", app.text("frontend/src/styles/tokens.css") or "")
    return m.group(1).lower() if m else None


def finder_file(app: App) -> str:
    return "backend/app/services/agent_lookup.py" if app.stack() == BASE_STACK else "setup/agent_lookup.py"


def finder_version(app: App) -> tuple[int, ...] | None:
    m = re.search(r"^VERSION\s*=\s*[\"']([0-9.]+)[\"']", app.text(finder_file(app)) or "", re.MULTILINE)
    return version_tuple(m.group(1)) if m else None


def check_family(app: App, r: Report) -> None:
    r.check("1.6", "1.7", "4.19", "4.20", "4.21", "4.22", "4.23", "6.21", "6.22")
    lid = (app.name or "").lower()
    entry_rel = f"apps/{app.name}.json"
    entry = app.json(entry_rel) if app.name else None
    cat = entry.get("catalog") if isinstance(entry, dict) and isinstance(entry.get("catalog"), dict) else {}
    row = app.json("apps/products-row.json")
    for rel, value, text in ((entry_rel, cat.get("kind"), app.text(entry_rel)), ("apps/products-row.json", row.get("kind") if isinstance(row, dict) else None, app.text("apps/products-row.json"))):
        if value == TEMPLATE_KIND and lid != "formstarter":
            r.fail("1.6", f"the kind is still the template's {TEMPLATE_KIND!r}", rel, json_line(text, "kind"))
    family = load_family()
    others = [a for a in family["apps"] if a["id"] != lid]
    hue = app_hue(app) or next((a["hue"] for a in family["apps"] if a["id"] == lid and a["hue"]), None)
    if hue is None:
        r.fail("1.7", "no hue: neither apps/products-row.json's hue nor --app-hue in the tokens file", "apps/products-row.json")
    elif not HUE_RE.match(hue) and hue != "spectrum":
        r.fail("1.7", f"the hue {hue} is not #rrggbb", "apps/products-row.json", json_line(app.text("apps/products-row.json"), "hue"))
    elif HUE_RE.match(hue):
        near = [a for a in others if a["hue"] and HUE_RE.match(a["hue"]) and hue_distance(hue, a["hue"]) < 12]
        if near:
            r.fail("1.7", f"the hue {hue} is {near[0]['name']}'s ({near[0]['hue']}) or too close to it", "apps/products-row.json", json_line(app.text("apps/products-row.json"), "hue"))
    if lid != "formstarter":
        taken = {p: a["name"] for a in others for p in a["ports"]}
        engine_at = "backend/app/core/config.py" if app.stack() == BASE_STACK else app.engine_folder()
        for role, port in sorted(app_ports(app).items()):
            if port in taken:
                r.fail("1.7", f"the {role} port {port} is {taken[port]}'s", "frontend/vite.config.ts" if role != "engine" else engine_at)
            elif port in family["reserved"]:
                r.fail("1.7", f"the {role} port {port} is reserved in kit/family.json (the template's own, or an outside program's)", "frontend/vite.config.ts" if role != "engine" else engine_at)
    styles = "\n".join(app.text(f) or "" for f in app.files() if f.startswith("frontend/src/") and f.endswith((".css", ".ts")) and not f.startswith("frontend/src/dock/"))
    html = app.text("frontend/index.html") or ""
    for theme in THEME_IDS:
        if not re.search(r"[\"']" + theme + r"[\"']", styles):
            r.fail("4.19", f"the window does not offer the family theme {theme}", "frontend/src")
    if not re.search(r"form-dark", html):
        r.fail("4.19", "index.html's head script does not start in FORM-DARK", "frontend/index.html", line_of(html, r"<script>"))
    if "--accent-contrast" not in styles:
        r.fail("4.19", "no --accent-contrast: text on the accent is not chosen for the accent", "frontend/src/styles")
    window = styles + "\n" + html
    for word, what in ((r"menubar", "menu bar"), (r"by nodemode\.ai", "brand line saying by nodemode.ai"), (r"Preferences", "Preferences"), (r"\bHelp\b", "Help")):
        if not re.search(word, window):
            r.fail("4.23", f"the window has no {what}", "frontend/src")
    rust = "\n".join(app.text(f) or "" for f in app.files() if f.startswith("src-tauri/src/") and f.endswith(".rs"))
    if not app.is_file("src-tauri/src/ui_scale.rs") or "ui_scale_set" not in rust:
        r.fail("4.20", "the shell has no ui_scale.rs with ui_scale_set registered", "src-tauri/src/ui_scale.rs")
    if "formai:ui-scale" not in styles:
        r.fail("4.20", "the window has no ui-scale.ts (event formai:ui-scale)", "frontend/src")
    if not re.search(r"Actual Size", styles):
        r.fail("4.20", "no Actual Size command (Ctrl or Cmd and 0)", "frontend/src")
    if "BUNDLED_WAYLAND" not in rust:
        r.fail("4.21", "the shell does not use the system's Wayland in the AppImage (system_wayland.rs)", "src-tauri/src")
    if "desktop_entry_status" not in rust:
        r.fail("4.21", "the shell does not add the AppImage to the applications menu (desktop_entry.rs)", "src-tauri/src")
    conf = app.json("src-tauri/tauri.conf.json")
    hooks = (((conf.get("bundle") or {}).get("windows") or {}).get("nsis") or {}).get("installerHooks") if isinstance(conf, dict) else None
    if not isinstance(hooks, str) or not app.is_file(f"src-tauri/{hooks}"):
        r.fail("4.22", "bundle.windows.nsis.installerHooks names no hooks file that stops the engine", "src-tauri/tauri.conf.json")
    elif "taskkill" not in (app.text(f"src-tauri/{hooks}") or ""):
        r.fail("4.22", "the installer hooks do not end the engine with taskkill", f"src-tauri/{hooks}")
    dm = app.json("frontend/src/dock/MANIFEST.json")
    dock_v = version_tuple(dm.get("version")) if isinstance(dm, dict) else None
    if dock_v is not None and dock_v < FAMILY_DOCK_MIN:
        r.fail("6.21", f"the dock module is {dm.get('version')}, older than 2.3.1", "frontend/src/dock/MANIFEST.json", json_line(app.text("frontend/src/dock/MANIFEST.json"), "version"))
    finder = finder_version(app)
    if app.is_file(finder_file(app)) and (finder is None or finder < FINDER_MIN):
        r.fail("6.21", "the agent finder is older than 1.2.0", finder_file(app), line_of(app.text(finder_file(app)), r"^VERSION"))
    if app.name:
        if "grok" not in launcher_arms(app.text(app.name) or ""):
            r.fail("6.22", "the launcher has no grok arm", app.name)
        twin = app.text(f"{app.name}.bat")
        if twin is not None and not re.search(r'"%CMD%"=="grok"', twin, re.IGNORECASE):
            r.fail("6.22", "the batch twin has no grok arm", f"{app.name}.bat")
    if not re.search(r"\.grok", app.text("setup/agents.py") or ""):
        r.fail("6.22", "agents install does not register the server in Grok's ~/.grok/config.toml", "setup/agents.py")
    man = app.json("agents/manifest.json")
    dock = man.get("dock") if isinstance(man, dict) else None
    if isinstance(dock, dict) and dock.get("present") is True:
        if "grok" not in (dock.get("tabs") or []):
            r.fail("6.22", "the manifest's dock tabs do not name grok", "agents/manifest.json", json_line(app.text("agents/manifest.json"), "tabs"))
        if "'grok'" not in (app.text("frontend/src/dock-adapter.ts") or ""):
            r.fail("6.22", "frontend/src/dock-adapter.ts does not offer grok", "frontend/src/dock-adapter.ts")


FAMILY_VERSION_RE = re.compile(r"^[0-9]\.(?:0|[1-9][0-9]?)\.[0-9](?:-(?:beta|rc)\.[0-9]+)?\Z")


def engine_versions(app: App) -> list[tuple[str, object, int | None]]:
    stack, folder = app.stack(), app.engine_folder()
    if stack == "web":
        return []
    if stack == "go":
        got = app.engine_line(r"(?i)^\s*(?:(?:const|var)\s+)?version(?:\s+string)?\s*=\s*\"([^\"]*)\"")
        return [(got[0], got[2].group(1), got[1])] if got else [(folder, None, None)]
    if stack == "rust":
        toml, lock = f"{folder}/Cargo.toml", app.text(f"{folder}/Cargo.lock")
        package = toml_of(app.text(toml)).get("package")
        package = package if isinstance(package, dict) else {}
        row = r'^name = "' + re.escape(str(package.get("name"))) + r'"\nversion = "([^"]*)"'
        m = re.search(row, lock or "", re.MULTILINE)
        return [(toml, package.get("version"), line_of(app.text(toml), r"^version\s*=")), (f"{folder}/Cargo.lock", m.group(1) if m else None, line_of(lock, row))]
    init = app.text("backend/app/__init__.py")
    m = re.search(r'^__version__\s*=\s*["\']([^"\']*)["\']', init or "", re.MULTILINE)
    return [("backend/app/__init__.py", m.group(1) if m else None, line_of(init, r"^__version__"))]


def check_versions(app: App, r: Report) -> None:
    r.check("7.1", "7.2", "7.3")
    conf_rel = "src-tauri/tauri.conf.json"
    conf = app.json(conf_rel)
    version = conf.get("version") if isinstance(conf, dict) else None
    if not isinstance(version, str):
        r.fail("7.1", "src-tauri/tauri.conf.json gives no version", conf_rel)
        return
    r.version = version
    conf_text = app.text(conf_rel)
    if not FAMILY_VERSION_RE.match(version):
        r.fail("7.1", f"{version} is not x.yy.z: a single digit, a number up to 99 and a single digit, none with a leading 0", conf_rel, json_line(conf_text, "version"))
    sites: list[tuple[str, object, int | None]] = []
    cargo = app.text("src-tauri/Cargo.toml")
    crate = None
    if cargo is not None:
        pkg = re.search(r"^\[package\]\s*$(.*?)(?=^\[|\Z)", cargo, re.MULTILINE | re.DOTALL)
        body = pkg.group(1) if pkg else ""
        m = re.search(r'^version\s*=\s*"([^"]*)"', body, re.MULTILINE)
        n = re.search(r'^name\s*=\s*"([^"]*)"', body, re.MULTILINE)
        crate = n.group(1) if n else None
        sites.append(("src-tauri/Cargo.toml", m.group(1) if m else None, line_of(cargo, r'^version\s*=')))
    else:
        sites.append(("src-tauri/Cargo.toml", None, None))
    lock = app.text("src-tauri/Cargo.lock")
    if lock is not None and crate:
        m = re.search(r'^name = "' + re.escape(crate) + r'"\nversion = "([^"]*)"', lock, re.MULTILINE)
        sites.append(("src-tauri/Cargo.lock", m.group(1) if m else None, line_of(lock, r'^name = "' + re.escape(crate) + r'"$')))
    else:
        sites.append(("src-tauri/Cargo.lock", None, None))
    pkg = app.json("frontend/package.json")
    sites.append(("frontend/package.json", pkg.get("version") if isinstance(pkg, dict) else None, json_line(app.text("frontend/package.json"), "version")))
    plock = app.json("frontend/package-lock.json")
    plock_text = app.text("frontend/package-lock.json")
    if isinstance(plock, dict):
        sites.append(("frontend/package-lock.json", plock.get("version"), json_line(plock_text, "version")))
        root_pkg = (plock.get("packages") or {}).get("") if isinstance(plock.get("packages"), dict) else None
        sites.append(("frontend/package-lock.json", root_pkg.get("version") if isinstance(root_pkg, dict) else None, line_of(plock_text, r'^\s*"":\s*\{')))
    else:
        sites.append(("frontend/package-lock.json", None, None))
    vts = app.text("frontend/src/version.ts")
    m = re.search(r"^export const VERSION = '([^']*)';", vts or "", re.MULTILINE)
    sites.append(("frontend/src/version.ts", m.group(1) if m else None, line_of(vts, r"^export const VERSION")))
    sites.extend(engine_versions(app))
    for rel, found, line in sites:
        if found is None:
            r.fail("7.2", f"no version found where the site keeps it (expected {version})", rel, line)
        elif found != version:
            r.fail("7.2", f"{found} differs from {version} in tauri.conf.json", rel, line)
    log = app.text("CHANGELOG.md")
    if log is not None and not re.search(r"^##\s+v?" + re.escape(version) + r"\b", log, re.MULTILINE):
        r.fail("7.3", f"no ## {version} section", "CHANGELOG.md")


RECOGNISED = ("Apache-2.0", "MIT", "BSD-2-Clause", "BSD-3-Clause", "ISC", "MPL-2.0", "GPL-3.0", "AGPL-3.0")
LISTED = ("Apache-2.0", "MIT", "BSD-2-Clause", "BSD-3-Clause", "ISC", "MPL-2.0", "GPL-3.0-only", "GPL-3.0-or-later")


LICENCE_PLACEHOLDER = "LICENSE PLACEHOLDER"
LICENCE_TITLES = (
    ("apache license", "Apache-2.0", "version 2.0"),
    ("gnu affero general public license", "AGPL-3.0", "version 3"),
    ("gnu lesser general public license", None, ""),
    ("gnu library general public license", None, ""),
    ("gnu general public license", "GPL-3.0", "version 3"),
    ("mozilla public license", "MPL-2.0", "2.0"),
)


def licence_of(text: str) -> str | None:
    head = " ".join(text[:6000].split())
    low = head.lower()
    titled = sorted((low.find(title), name, needs) for title, name, needs in LICENCE_TITLES if title in low)
    if titled:
        _, name, needs = titled[0]
        return name if name and needs in low else None
    if "permission is hereby granted, free of charge" in low:
        return "MIT"
    if "permission to use, copy, modify, and/or distribute" in low:
        return "ISC"
    if "redistribution and use in source and binary forms" in low:
        return "BSD-3-Clause" if "neither the name" in low else "BSD-2-Clause"
    return None


def same_licence(detected: str, named: object) -> bool:
    if not isinstance(named, str):
        return False
    if named == detected:
        return True
    return detected in ("GPL-3.0", "AGPL-3.0") and named in (f"{detected}-only", f"{detected}-or-later")


def only_gpl(expression: object) -> bool:
    if not isinstance(expression, str) or not expression.strip():
        return False
    text = expression.replace("(", " ").replace(")", " ")
    choices = re.split(r"\s+OR\s+", text.strip(), flags=re.IGNORECASE)
    for choice in choices:
        atoms = [a.strip() for a in re.split(r"\s+AND\s+", choice, flags=re.IGNORECASE) if a.strip()]
        if not any(re.match(r"^A?GPL", a, re.IGNORECASE) for a in atoms):
            return False
    return True


def named_in(notice: str, dep: str) -> bool:
    low = notice.lower()
    dep = dep.lower()
    last = dep.rsplit("/", 1)[-1]
    scope = dep[1:].split("/", 1)[0] if dep.startswith("@") and "/" in dep else None
    tries = {dep, last, last.replace("-", " "), last.replace("_", "-"), last.replace("-", "_")}
    if scope and scope in low and last.replace("-", " ") in low:
        return True
    return any(t and re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])", low) for t in tries)


def check_licences(app: App, r: Report) -> None:
    r.check("8.1", "8.2", "8.3", "8.4", "8.5")
    text = app.text("LICENSE")
    detected = licence_of(text) if text is not None else None
    if text is not None and not text.strip():
        r.fail("8.1", "LICENSE is empty", "LICENSE", 1)
    elif text is not None and text.lstrip().startswith(LICENCE_PLACEHOLDER):
        r.fail("8.1", "LICENSE is still the kit's placeholder for an unlisted licence: replace the whole file with the full text of the app's licence", "LICENSE", 1)
    elif text is not None and detected is None:
        r.mark("8.1", f"LICENSE is not a text the checker recognises ({', '.join(RECOGNISED)}); it is not refused, and the owners decide on it at review", "LICENSE", 1)
    names: list[tuple[str, object, int | None]] = []
    pkg = app.json("frontend/package.json")
    if isinstance(pkg, dict):
        names.append(("frontend/package.json", pkg.get("license"), json_line(app.text("frontend/package.json"), "license")))
    conf = app.json("src-tauri/tauri.conf.json")
    bundle_lic = (conf.get("bundle") or {}).get("license") if isinstance(conf, dict) and isinstance(conf.get("bundle"), dict) else None
    if bundle_lic is not None:
        names.append(("src-tauri/tauri.conf.json", bundle_lic, json_line(app.text("src-tauri/tauri.conf.json"), "license")))
    if app.name:
        entry = app.json(f"apps/{app.name}.json")
        if isinstance(entry, dict) and isinstance(entry.get("catalog"), dict):
            names.append((f"apps/{app.name}.json", entry["catalog"].get("licence"), json_line(app.text(f"apps/{app.name}.json"), "licence")))
    row = app.json("apps/products-row.json")
    if isinstance(row, dict):
        names.append(("apps/products-row.json", row.get("licence"), json_line(app.text("apps/products-row.json"), "licence")))
    first_rel, first = next(((rel, n) for rel, n, _ in names if isinstance(n, str) and n), (None, None))
    declared = []
    for rel, named, line in names:
        agrees = True
        if detected and not same_licence(detected, named):
            agrees = False
            r.fail("8.2", f"names the licence {named!r} but LICENSE is {detected}", rel, line)
        elif not detected and named != first:
            agrees = False
            r.fail("8.2", f"names the licence {named!r} but {first_rel} names {first!r}", rel, line)
        declared.append({"file": rel, "line": line, "licence": named if isinstance(named, str) else None, "agrees": agrees})
    r.check("8.8")
    cargo = app.text("src-tauri/Cargo.toml")
    pkg_block = re.search(r"^\[package\]\s*$(.*?)(?=^\[|\Z)", cargo or "", re.MULTILINE | re.DOTALL)
    crate_lic = re.search(r'^license\s*=\s*"([^"]*)"', pkg_block.group(1), re.MULTILINE) if pkg_block else None
    if crate_lic:
        named = crate_lic.group(1)
        cargo_line = line_of(cargo, r'^license\s*=')
        if detected and not same_licence(detected, named):
            r.fail("8.8", f"names the licence {named!r} but LICENSE is {detected}", "src-tauri/Cargo.toml", cargo_line)
        elif not detected and first is not None and named != first:
            r.fail("8.8", f"names the licence {named!r} but {first_rel} names {first!r}", "src-tauri/Cargo.toml", cargo_line)
    r.check("8.9")
    if text is not None and detected != "Apache-2.0" and app.is_file("frontend/src/dock/MANIFEST.json"):
        kept = [rel for rel in app.files() if rel != "LICENSE" and (rel.startswith("LICENSES/") or "/LICENSES/" in rel or re.match(r"^(?:LICEN[CS]E|COPYING)", rel.rsplit("/", 1)[-1], re.IGNORECASE))]
        if not any(licence_of(app.text(rel) or "") == "Apache-2.0" for rel in kept):
            r.fail("8.9", "LICENSE is not the Apache License 2.0, and no other licence file holds its text, which the family's dock module in frontend/src/dock/ (and any file taken from the template) is under: add it as LICENSES/Apache-2.0.txt", "LICENSE", 1)
    placeholder = text is not None and text.lstrip().startswith(LICENCE_PLACEHOLDER)
    r.licence = {"file": detected, "present": text is not None, "placeholder": placeholder, "declared": declared}
    marked = set()
    for rel, named, line in names:
        if isinstance(named, str) and named and named not in LISTED and named not in marked:
            marked.add(named)
            r.mark("8.1", f"names the licence {named}, which is not on the registry's list ({', '.join(LISTED)}); it is not refused, and the owners decide on it at review", rel, line)
    notice = app.text("NOTICE.md")
    if notice is not None:
        lines = notice.splitlines()
        table = any(re.match(r"^\s*\|.*licen[cs]e.*\|\s*$", lines[i], re.IGNORECASE) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]) for i in range(len(lines) - 1))
        if not table:
            r.fail("8.3", "no table with a licence column", "NOTICE.md")
        pkg = app.json("frontend/package.json")
        if isinstance(pkg, dict):
            for dep in pkg.get("dependencies") or {}:
                if not named_in(notice, dep):
                    r.fail("8.4", f"the window dependency {dep} is not named in NOTICE.md", "frontend/package.json", json_line(app.text("frontend/package.json"), dep))
        folder = app.engine_folder()
        if app.stack() == "go":
            for dep, _, indirect, line in go_requires(app.text(f"{folder}/go.mod")):
                if not indirect and not named_in(notice, re.sub(r"/v[0-9]+\Z", "", dep)):
                    r.fail("8.4", f"the engine dependency {dep} is not named in NOTICE.md", f"{folder}/go.mod", line)
        elif app.stack() == "rust":
            crates = app.text(f"{folder}/Cargo.toml")
            for dep in crate_dependencies(crates):
                if not named_in(notice, dep):
                    r.fail("8.4", f"the engine dependency {dep} is not named in NOTICE.md", f"{folder}/Cargo.toml", line_of(crates, r"^\s*" + re.escape(dep) + r"\s*="))
        req = app.text("backend/requirements.txt") if app.stack() == BASE_STACK else None
        for i, line in enumerate((req or "").splitlines(), 1):
            spec = line.split("#", 1)[0].strip()
            if not spec or spec.startswith("-"):
                continue
            dep = re.split(r"[\s=<>!~;\[]", spec, maxsplit=1)[0]
            if dep and not named_in(notice, dep):
                r.fail("8.4", f"the engine dependency {dep} is not named in NOTICE.md", "backend/requirements.txt", i)
    plock = app.json("frontend/package-lock.json")
    if isinstance(plock, dict) and isinstance(plock.get("packages"), dict):
        plock_text = app.text("frontend/package-lock.json")
        for key, info in plock["packages"].items():
            if not key or not isinstance(info, dict) or info.get("dev"):
                continue
            if only_gpl(info.get("license")):
                r.fail("8.5", f"{key.rsplit('node_modules/', 1)[-1]} ships under {info.get('license')} only", "frontend/package-lock.json", line_of(plock_text, r'"' + re.escape(key) + r'"\s*:'))


LAWS = [
    ("9.1", "hand-made, surgical or single-region edits", [r"SEDO|surgical|single[- ]region|hand[- ]made|hand edits?|one region"]),
    ("9.2", "DOM flash or flicker", [r"flash|flicker"]),
    ("9.3", "tokens and z-index", [r"tokens?\b", r"z-index"]),
    ("9.4", "emoji", [r"emoji"]),
    ("9.5", "the em dash or U+2014", [r"em[- ]dash|U\+2014"]),
    ("9.6", "HASHOUT_LOG", [r"HASHOUT"]),
    ("9.7", "a commit identity as name <address> and Co-Authored-By", [r"[A-Za-z0-9._-]+\s*<[^<>@\s]+@[^<>\s]+>", r"Co-Authored-By"]),
]
TEXT_SUFFIXES = (".md", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".css", ".html", ".json", ".py", ".rs", ".toml", ".yml", ".yaml", ".sh", ".bat")
PICTOGRAPH_RE = re.compile("[" + "".join(f"{chr(a)}-{chr(b)}" for a, b in ((0x1F000, 0x1FAFF), (0x2600, 0x27BF), (0x2B00, 0x2BFF))) + chr(0xFE0F) + "]")
EM_DASH = chr(0x2014)
EN_DASH = chr(0x2013)


def check_laws(app: App, r: Report) -> None:
    r.check("9.1", "9.2", "9.3", "9.4", "9.5", "9.6", "9.7", "9.8", "9.9", "9.10")
    root = skills_root(app)
    law_files = ["CLAUDE.md", "AGENTS.md"] + [f"{root}/{p}/SKILL.md" for p in packs_in(app, root)]
    corpus = "\n".join(app.text(f) or "" for f in law_files)
    for number, what, patterns in LAWS:
        for pattern in patterns:
            if not re.search(pattern, corpus, re.IGNORECASE):
                r.fail(number, f"CLAUDE.md, AGENTS.md and the packs' SKILL.md never name {what}", "CLAUDE.md")
                break
    for rel in app.files():
        name = rel.rsplit("/", 1)[-1]
        if not name.endswith(TEXT_SUFFIXES) or app.path(rel).stat().st_size > MAX_TEXT_BYTES:
            continue
        text = app.text(rel) or ""
        if rel.endswith(".md"):
            n = line_of(text, EM_DASH)
            if n:
                r.fail("9.8", f"{text.count(EM_DASH)} em dash(es) in markdown", rel, n)
            n = line_of(text, EN_DASH)
            if n:
                r.fail("9.10", f"{text.count(EN_DASH)} en dash(es) in markdown", rel, n)
        m = PICTOGRAPH_RE.search(text)
        if m:
            r.fail("9.9", f"an emoji or pictograph (U+{ord(m.group(0)):04X})", rel, text.count("\n", 0, m.start()) + 1)


TEMPLATE_ID = "formstarter"


def check_template_names(app: App, r: Report) -> None:
    r.check("1.5")
    if (app.name or "").lower() == TEMPLATE_ID or app.path("kit/template/TEMPLATE.json").is_file():
        return
    pattern = re.compile(re.escape(TEMPLATE_ID), re.IGNORECASE)
    for rel in app.files():
        if rel.startswith("frontend/src/dock/") or app.path(rel).stat().st_size > MAX_TEXT_BYTES:
            continue
        name = rel.rsplit("/", 1)[-1]
        if not (name.endswith(TEXT_SUFFIXES + (".txt", ".lock", ".gitignore")) or "." not in name):
            continue
        text = app.text(rel) or ""
        m = pattern.search(text)
        if m:
            r.fail("1.5", f"{len(pattern.findall(text))} mention(s) of the template's name {m.group(0)}", rel, text.count("\n", 0, m.start()) + 1)
        elif pattern.search(rel):
            r.fail("1.5", "the path still carries the template's name", rel)


SCHEMA_DIR = Path(__file__).resolve().parent.parent / "schema"
ENTRY_FIELDS = ["app", "repository", "title", "enabled", "release", "version", "checks", "platforms", "toolchain", "build", "setup", "post_build", "artifacts", "extras", "assets", "notes", "updater", "signing", "agents", "catalog"]
ENTRY_OPTIONAL = ["notes_for_owner"]
PLATFORMS = {"macos-arm64", "macos-x64", "macos-universal", "linux-x64", "linux-arm64", "windows-x64", "windows-x86", "windows-arm64"}
CATALOG_FIELDS = ["id", "name", "kind", "summary", "identifier", "licence", "state"]
PY_TYPE = {"object": dict, "array": list, "string": str, "null": type(None), "integer": int}


def fits_type(value: object, kind: str) -> bool:
    if kind == "boolean":
        return value is True or value is False
    want = PY_TYPE.get(kind)
    return want is None or (isinstance(value, want) and not isinstance(value, bool))


def string_faults(text: str, schema: dict, label: str):
    pattern = schema.get("pattern")
    if pattern is not None and re.search(pattern, text) is None:
        yield f"{label} {text!r} does not match {pattern}"
    if len(text) < schema.get("minLength", 0):
        yield f"{label} is empty"
    limit = schema.get("maxLength")
    if limit is not None and len(text) > limit:
        yield f"{label} is over {limit} characters"


def list_faults(items: list, schema: dict, label: str):
    if len(items) < schema.get("minItems", 0):
        yield f"{label} has too few items"
    if schema.get("uniqueItems"):
        seen = [json.dumps(x, sort_keys=True) for x in items]
        if len(set(seen)) < len(seen):
            yield f"{label} repeats an item"
    each = schema.get("items")
    if isinstance(each, dict):
        for n in range(len(items)):
            yield from walk_schema(items[n], each, f"{label}[{n}]")


def object_faults(obj: dict, schema: dict, where: str):
    lead = f"{where}." if where else ""
    yield from (f"{lead}{k} is required" for k in schema.get("required", []) if k not in obj)
    fields = schema.get("properties", {})
    closed = schema.get("additionalProperties") is False
    for k in obj:
        if k in fields:
            yield from walk_schema(obj[k], fields[k], lead + k)
        elif closed:
            yield f"{lead}{k} is not a field of this file"


def walk_schema(value: object, schema: dict, where: str):
    label = where or "the row"
    if "const" in schema and value != schema["const"]:
        yield f"{label} must be {schema['const']!r}"
    if "enum" in schema and value not in schema["enum"]:
        yield f"{label} must be one of {', '.join(str(x) for x in schema['enum'])}"
    kind = schema.get("type")
    if kind and not fits_type(value, kind):
        yield f"{label} must be of type {kind}"
    elif isinstance(value, str):
        yield from string_faults(value, schema, label)
    elif isinstance(value, list):
        yield from list_faults(value, schema, label)
    elif isinstance(value, dict):
        yield from object_faults(value, schema, where)


def schema_errors(value: object, schema: dict, where: str = "") -> list[str]:
    return list(walk_schema(value, schema, where))


def check_entry(app: App, r: Report) -> None:
    r.check("11.1", "11.7", "12.2")
    name = app.name
    if name is None:
        return
    rel = f"apps/{name}.json"
    entry = app.json(rel)
    text = app.text(rel)
    if entry is None:
        r.fail("11.1", f"{rel} is missing", rel)
    elif not isinstance(entry, dict):
        r.fail("11.1", f"{rel} is not one JSON object ({entry})", rel)
    else:
        r.check("11.2", "11.3", "11.4", "11.5", "11.6")
        for key in ENTRY_FIELDS:
            if key not in entry:
                r.fail("11.2", f"{key} is missing", rel)
        for key in entry:
            if key not in ENTRY_FIELDS and key not in ENTRY_OPTIONAL:
                r.fail("11.2", f"{key} is not a field a new app writes", rel, json_line(text, key))
        if entry.get("app") != name:
            r.fail("11.3", f"app is {entry.get('app')!r}, not {name!r}", rel, json_line(text, "app"))
        if not isinstance(entry.get("repository"), str) or not re.fullmatch(r"nodemode-dev/[A-Za-z0-9._-]+", entry["repository"]):
            r.fail("11.3", f"repository {entry.get('repository')!r} is not nodemode-dev/<repo>", rel, json_line(text, "repository"))
        if entry.get("release") != "draft":
            r.fail("11.3", f"release is {entry.get('release')!r}, not draft", rel, json_line(text, "release"))
        version = entry.get("version")
        if not isinstance(version, dict) or version.get("file") != "src-tauri/tauri.conf.json":
            r.fail("11.3", "version.file is not src-tauri/tauri.conf.json", rel, json_line(text, "version"))
        checks = entry.get("checks")
        if not isinstance(checks, list) or not checks:
            r.fail("11.3", "checks names no workflow", rel, json_line(text, "checks"))
        else:
            for c in checks:
                if not isinstance(c, str) or not app.is_file(f".github/workflows/{c}"):
                    r.fail("11.3", f"checks names {c!r}, which is not under .github/workflows/", rel, json_line(text, "checks"))
        for p in entry.get("platforms") if isinstance(entry.get("platforms"), list) else []:
            if not isinstance(p, str) or p.rstrip("?").partition("=")[0] not in PLATFORMS:
                r.fail("11.3", f"platform {p!r} is not on the list", rel, json_line(text, "platforms"))
        build = entry.get("build") if isinstance(entry.get("build"), dict) else {}
        if build.get("mode") != "contract":
            r.fail("11.4", f"build.mode is {build.get('mode')!r}, not contract", rel, json_line(text, "mode"))
        if build.get("cli") != name:
            r.fail("11.4", f"build.cli is {build.get('cli')!r}, not the launcher {name!r}", rel, json_line(text, "cli"))
        for key in ("install", "install_desktop"):
            if build.get(key) is not True:
                r.fail("11.4", f"build.{key} is not true", rel, json_line(text, key))
        if build.get("windows_shell") not in ("bash", "cmd"):
            r.fail("11.4", "build.windows_shell is not bash or cmd", rel, json_line(text, "windows_shell"))
        agents = entry.get("agents")
        man = app.json("agents/manifest.json")
        if not isinstance(agents, dict) or not isinstance(agents.get("skills"), str) or not isinstance(agents.get("mcp"), bool):
            r.fail("11.5", "agents is not {skills: <folder>, mcp: true or false}", rel, json_line(text, "agents"))
        elif isinstance(man, dict) and "mcp" in man and agents["mcp"] != (man["mcp"] is not None):
            r.fail("11.5", f"agents.mcp is {str(agents['mcp']).lower()} but the manifest's mcp is {'null' if man['mcp'] is None else 'an object'}", rel, json_line(text, "mcp"))
        cat = entry.get("catalog") if isinstance(entry.get("catalog"), dict) else None
        if cat is None:
            r.fail("11.6", "catalog is missing", rel)
        else:
            for key in CATALOG_FIELDS:
                if key not in cat:
                    r.fail("11.6", f"catalog.{key} is missing", rel, json_line(text, "catalog"))
            conf = app.json("src-tauri/tauri.conf.json")
            ident = conf.get("identifier") if isinstance(conf, dict) else None
            if "identifier" in cat and cat["identifier"] != ident:
                r.fail("11.6", f"catalog.identifier {cat['identifier']!r} is not the shell's identifier {ident!r}", rel, json_line(text, "identifier"))
            if "id" in cat and not (isinstance(cat["id"], str) and NEW_NAME_RE.match(cat["id"])):
                r.fail("11.6", f"catalog.id {cat['id']!r} does not match ^[a-z][a-z0-9-]{{1,31}}$", rel, json_line(text, "id"))
            if "kind" in cat and not (isinstance(cat["kind"], str) and re.fullmatch(r"[a-z][a-z-]{1,23}", cat["kind"])):
                r.fail("11.6", f"catalog.kind {cat['kind']!r} does not match ^[a-z][a-z-]{{1,23}}$", rel, json_line(text, "kind"))
            if "state" in cat and cat["state"] not in ("prelaunch", "public", "live"):
                r.fail("11.6", f"catalog.state {cat['state']!r} is not prelaunch, public or live", rel, json_line(text, "state"))
            exts = cat.get("project_extensions", [])
            if not isinstance(exts, list) or any(not isinstance(x, str) or not re.fullmatch(r"\.[a-z0-9]+", x) for x in exts):
                r.fail("11.6", "catalog.project_extensions holds an extension that does not match ^\\.[a-z0-9]+$", rel, json_line(text, "project_extensions"))
    row_rel = "apps/products-row.json"
    row = app.json(row_rel)
    row_text = app.text(row_rel)
    if row is None:
        r.fail("11.7", f"{row_rel} is missing", row_rel)
    elif isinstance(row, ValueError):
        r.fail("11.7", f"{row_rel} is not JSON ({row})", row_rel)
    else:
        try:
            schema = json.loads((SCHEMA_DIR / "products-row.schema.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            r.fail("11.7", f"the kit's products row schema cannot be read ({e})", row_rel)
            schema = None
        if schema is not None:
            for message in schema_errors(row, schema):
                key = message.split(" ", 1)[0].split(".")[0].split("[")[0]
                r.fail("11.7", message, row_rel, json_line(row_text, key))
        cat = entry.get("catalog") if isinstance(entry, dict) and isinstance(entry.get("catalog"), dict) else None
        if isinstance(row, dict) and cat is not None:
            for key in ("id", "kind", "identifier", "licence"):
                if row.get(key) != cat.get(key):
                    r.fail("11.7", f"{key} is {row.get(key)!r} but the entry's catalog has {cat.get(key)!r}", row_rel, json_line(row_text, key))
            if sorted(row.get("project_extensions") or []) != sorted(cat.get("project_extensions") or []):
                r.fail("11.7", "project_extensions differ from the entry's catalog", row_rel, json_line(row_text, "project_extensions"))
    fa = app.json("apps/form-app.json")
    if isinstance(fa, dict) and r.version and fa.get("version") != r.version:
        r.fail("12.2", f"version is {fa.get('version')!r}, not {r.version}", "apps/form-app.json", json_line(app.text("apps/form-app.json"), "version"))


CHECKS = [check_name, check_template_names, check_launcher, check_layout, check_engine_window, check_agents, check_skills_dock, check_programs, check_family, check_versions, check_licences, check_laws, check_entry]


def validate(folder: Path, shown: str) -> dict:
    r = Report(shown)
    if not folder.is_dir():
        r.fail("1.1", "the folder does not exist")
        return r.data()
    app = App(folder)
    r.stack = app.stack()
    for fn in CHECKS:
        fn(app, r)
    return r.data()


def print_report(data: dict) -> None:
    head = f"Form App Contract {data['contract']} · {data['app'] or '(no app found)'}"
    if data["version"]:
        head += f" {data['version']}"
    print(f"{head} · {data['folder']}")
    for level in ("MUST", "SHOULD"):
        rows = [p for p in data["problems"] if p["level"] == level]
        if not rows:
            continue
        print(f"\n{level} {'failed' if level == 'MUST' else 'not held'}")
        for i, p in enumerate(rows):
            where = ""
            if p["file"]:
                where = f" · {p['file']}" + (f":{p['line']}" if p["line"] else "")
            print(f"  {p['clause']:<5} {p['rule']}: {p['message']}{where}")
            told = (data.get("explain") or {}).get(p["clause"])
            if told and (i + 1 == len(rows) or rows[i + 1]["clause"] != p["clause"]):
                print(f"        to change: {told['change']}")
    if data.get("marked"):
        print("\nmarked for the owners' decision")
        for p in data["marked"]:
            where = f" · {p['file']}" + (f":{p['line']}" if p["line"] else "") if p["file"] else ""
            print(f"  {p['clause']:<5} {p['message']}{where}")
    print("\nleft to review by an owner")
    for item in data["review"]:
        print(f"  {item['clause']:<5} {item['rule']}")
    lic = data.get("licence")
    if lic:
        if not lic["present"]:
            reads = "there is no LICENSE"
        elif lic["placeholder"]:
            reads = "LICENSE is still the kit's placeholder"
        elif lic["file"]:
            reads = f"LICENSE reads {lic['file']}" + (" (the same text for -only and -or-later)" if lic["file"] in ("GPL-3.0", "AGPL-3.0") else "")
        else:
            reads = "LICENSE is a text the checker does not recognise"
        named = "; ".join(f"{d['licence'] or '(none)'} in {d['file']}" + ("" if d["agrees"] else ", which differs") for d in lic["declared"]) or "named nowhere the checker reads"
        print(f"\nlicence: {reads}; declared {named}")
    c = data["counts"]
    verdict = "passes every MUST clause the tool checks" if data["ok"] else "fails"
    print(f"\n{verdict}: {c['must_failed']} MUST failed, {c['should_failed']} SHOULD not held, {c['checked']} clauses checked, {c['review']} left to review")
    if data["problems"]:
        first = data["problems"][0]["clause"]
        print(f"the whole clause and what the checker read: python3 -I {sys.argv[0]} validate {data['folder']} --explain {first}")


def print_explained(number: str, told: dict, data: dict | None) -> None:
    _, level, by, rule = CLAUSE[number]
    checked = "checked by the tool" if by == "tool" else "checked by an owner at review"
    print(f"Clause {number} · {level} · {checked} · {rule}\n")
    print(f"  {told['text']}\n")
    print(f"What the checker reads: {told['looked_at']}.")
    if data is not None:
        rows = [p for p in data["problems"] if p["clause"] == number]
        if rows:
            print(f"\nIn {data['folder']}:")
            for p in rows:
                where = f" · {p['file']}" + (f":{p['line']}" if p["line"] else "") if p["file"] else ""
                print(f"  {p['message']}{where}")
        elif by == "tool":
            print(f"\nIn {data['folder']}: the clause holds.")
    print(f"\nWhat to change: {told['change']}")


def cmd_explain(args: argparse.Namespace) -> int:
    wanted = []
    for number in args.explain:
        if number not in CLAUSE:
            print(f"formapp: {number} is not a clause of the Form App Contract {CONTRACT_VERSION}; clauses run from 1.1 to 12.4, as CONTRACT.md numbers them", file=sys.stderr)
            return 2
        wanted.append(number)
    data = validate(Path(args.folder), args.folder) if args.folder else None
    if args.json:
        out = {n: {"clause": n, "level": CLAUSE[n][1], "checked_by": CLAUSE[n][2], "rule": CLAUSE[n][3], **explain(n, stack=data["stack"] if data else BASE_STACK)} for n in wanted}
        if data is not None:
            for n in wanted:
                out[n]["problems"] = [p for p in data["problems"] if p["clause"] == n]
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0
    for i, number in enumerate(wanted):
        if i:
            print("\n" + "-" * 40 + "\n")
        print_explained(number, explain(number, stack=data["stack"] if data else BASE_STACK), data)
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    if args.explain:
        return cmd_explain(args)
    if not args.folder:
        print("formapp: validate needs the app's folder, or --explain <clause> to read a clause", file=sys.stderr)
        return 2
    data = validate(Path(args.folder), args.folder)
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        print_report(data)
    return 0 if data["ok"] else 1


def cmd_entry(args: argparse.Namespace) -> int:
    folder = Path(args.folder)
    if not folder.is_dir():
        print(f"formapp: {args.folder} is not a folder", file=sys.stderr)
        return 1
    app = App(folder)
    name = find_name(app)
    if name is None:
        print("formapp: found no single <app>_oc_install at the root to name the app", file=sys.stderr)
        return 1
    entry = app.json(f"apps/{name}.json")
    if entry is None:
        print(f"formapp: apps/{name}.json is missing", file=sys.stderr)
        return 1
    if not isinstance(entry, dict):
        print(f"formapp: apps/{name}.json is not one JSON object ({entry})", file=sys.stderr)
        return 1
    print(json.dumps(entry, indent=2, ensure_ascii=False))
    return 0


TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "template"
TEMPLATE_MAP = "TEMPLATE.json"
TEMPLATE_FIELDS = ["id", "name", "env_prefix", "identifier", "window_port", "preview_port", "engine_port", "version", "kind", "summary", "licence", "hue"]
TOKEN_MATCHES = {"text", "number", "keyed"}


class NewError(Exception):
    pass


def load_template(template: Path) -> dict:
    if template.is_symlink() or not template.is_dir():
        raise NewError(f"the template folder {template} is missing")
    path = template / TEMPLATE_MAP
    if path.is_symlink() or not path.is_file():
        raise NewError(f"{path} is missing: the template declares its tokens there")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise NewError(f"{path} cannot be read as JSON ({e})")
    if not isinstance(data, dict) or data.get("format") != "form-app-template" or data.get("format_version") != 1:
        raise NewError(f"{path} is not a form-app-template file, format version 1")
    ident = data.get("template")
    if not isinstance(ident, dict) or any(k not in ident for k in TEMPLATE_FIELDS):
        raise NewError(f"{path}: template must give {', '.join(TEMPLATE_FIELDS)}")
    tokens = data.get("tokens")
    if not isinstance(tokens, list) or not tokens:
        raise NewError(f"{path}: tokens must be a non-empty list")
    for t in tokens:
        if not isinstance(t, dict) or not isinstance(t.get("token"), str) or not t["token"] or t.get("match") not in TOKEN_MATCHES or not isinstance(t.get("field"), str):
            raise NewError(f"{path}: each token needs token, field and a match of text, number or keyed")
        if t["match"] == "keyed" and (not isinstance(t.get("keys"), list) or not t["keys"]):
            raise NewError(f"{path}: the keyed token {t['token']!r} names no keys")
    for key in ("names", "locks"):
        if not isinstance(data.get(key), list):
            raise NewError(f"{path}: {key} must be a list")
    for key in ("verbatim", "never_copied"):
        if not isinstance(data.get(key), dict):
            raise NewError(f"{path}: {key} must be an object")
    return data


def under(rel: str, prefixes: list[str]) -> bool:
    return any(rel == p.rstrip("/") or rel.startswith(p.rstrip("/") + "/") for p in prefixes)


def never_copied(rel: str, is_dir: bool, rules: dict) -> bool:
    if rel in rules.get("kept", []):
        return False
    name = rel.rsplit("/", 1)[-1]
    if is_dir and name in rules.get("folders", []):
        return True
    if under(rel, rules.get("paths", [])) and not any(k.startswith(rel + "/") for k in rules.get("kept", [])):
        return True
    if not is_dir and (name in rules.get("files", []) or name.endswith(tuple(rules.get("suffixes", [])))):
        return True
    return False


def plan_copy(template: Path, data: dict) -> list[tuple[str, str]]:
    rules = data["never_copied"]
    verbatim = data["verbatim"]
    locks = set(data["locks"])
    plan: list[tuple[str, str]] = []
    for top, dirs, names in os.walk(template, followlinks=False):
        base = Path(top)
        kept_dirs = []
        for d in sorted(dirs):
            rel = (base / d).relative_to(template).as_posix()
            if (base / d).is_symlink():
                raise NewError(f"the template holds a symbolic link at {rel}; new never follows one")
            if not never_copied(rel, True, rules):
                kept_dirs.append(d)
        dirs[:] = kept_dirs
        for n in sorted(names):
            p = base / n
            rel = p.relative_to(template).as_posix()
            if p.is_symlink():
                raise NewError(f"the template holds a symbolic link at {rel}; new never follows one")
            if not p.is_file() or never_copied(rel, False, rules):
                continue
            if rel in locks:
                kind = "lock"
            elif under(rel, verbatim.get("folders", [])) or rel in verbatim.get("files", []) or n.lower().endswith(tuple(verbatim.get("suffixes", []))):
                kind = "verbatim"
            else:
                kind = "renamed"
            plan.append((rel, kind))
    return plan


STACKS_DIR = Path(__file__).resolve().parent.parent / "stacks"
STACK_FILE = "STACK.json"
STACK_SCHEMA = "stack.schema.json"
SKILL_MIRRORS = (".claude/skills", ".agents/skills")
LOCK_NAMES = {"Cargo.lock", "go.sum", "package-lock.json"}


def load_stack(stack_id: str, stacks: Path = STACKS_DIR) -> dict:
    if stack_id not in STACK_FOLDERS:
        raise NewError(f"there is no starter kit {stack_id!r}: the kits are {', '.join(STACK_FOLDERS)}")
    folder = stacks / stack_id
    path = folder / STACK_FILE
    if stacks.is_symlink() or folder.is_symlink() or path.is_symlink() or not path.is_file():
        raise NewError(f"the starter kit {stack_id} is missing: {path} is not there")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        schema = json.loads((SCHEMA_DIR / STACK_SCHEMA).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise NewError(f"{path} cannot be read as JSON ({e})")
    faults = schema_errors(data, schema)
    if faults:
        raise NewError(f"{path}: {faults[0]}")
    if data["id"] != stack_id:
        raise NewError(f"{path} names the id {data['id']!r}, not its folder's")
    copies = data.get("copy", {})
    if any(not isinstance(to, str) for to in copies.values()):
        raise NewError(f"{path}: copy names a file for each file")
    for rel in [*data.get("without", []), *data.get("locks", []), *copies, *copies.values()]:
        if "\\" in rel or any(p in ("", ".", "..") for p in rel.rstrip("/").split("/")):
            raise NewError(f"{path}: {rel!r} is not a path inside the app")
    return data


def load_stacks() -> list[dict]:
    return [load_stack(stack_id) for stack_id in STACK_FOLDERS if (STACKS_DIR / stack_id / STACK_FILE).is_file()]


def lay_over(template: Path, data: dict, stack: dict, stacks: Path = STACKS_DIR) -> tuple[list[tuple[str, str]], dict[str, Path]]:
    base = plan_copy(template, data)
    without = stack.get("without", [])
    for gone in without:
        if not any(under(rel, [gone]) for rel, _ in base):
            raise NewError(f"the {stack['id']} kit leaves out {gone}, which the template does not hold")
    kinds = {rel: kind for rel, kind in base if not under(rel, without)}
    sources = {rel: template / rel for rel in kinds}
    for rel, to in stack.get("copy", {}).items():
        kind = dict(base).get(rel)
        if kind is None:
            raise NewError(f"the {stack['id']} kit copies {rel}, which the template does not hold")
        kinds[to], sources[to] = kind, template / rel
    files = stacks / stack["id"] / "files"
    if files.is_symlink() or (files.exists() and not files.is_dir()):
        raise NewError(f"{files} is not a folder; new never follows a link")
    if files.is_dir():
        locks = set(stack.get("locks", []))
        for rel, kind in plan_copy(files, data):
            if rel == STACK_RECORD:
                raise NewError(f"the {stack['id']} kit holds {STACK_RECORD}, which new writes itself")
            kinds[rel] = "lock" if rel in locks or rel.rsplit("/", 1)[-1] in LOCK_NAMES else kind
            sources[rel] = files / rel
    for rel in [r for r in kinds if under(r, list(SKILL_MIRRORS))]:
        del kinds[rel], sources[rel]
    for rel in [r for r in kinds if r.startswith("skills/")]:
        for mirror in SKILL_MIRRORS:
            to = mirror + rel[len("skills"):]
            kinds[to], sources[to] = kinds[rel], sources[rel]
    return sorted(kinds.items()), sources


def stack_record(stack: dict) -> str:
    return json.dumps({k: v for k, v in stack.items() if k not in ("without", "copy", "locks")}, indent=2, ensure_ascii=False) + "\n"


STACK_HINTS = {
    "python": "ai model models learning llm ocr pdf document documents spreadsheet table tables data dataset csv notebook science scientific statistics chart charts image images photo photos imaging transcribe transcription language text writing editor research",
    "go": "server servers sync syncing network networking proxy tunnel remote ssh ftp download downloads downloader monitor monitoring scheduler queue daemon backup backups upload share sharing dns port ports api gateway webhook webhooks",
    "rust": "fast speed performance realtime gpu graphics render rendering 3d audio video codec encode encoding decode compression compress huge large gigabytes memory simulation physics engine engines dsp binary parser index indexing",
    "web": "html css page pages static viewer view calculator converter timer clock counter helper simple tiny widget widgets checklist preview cheatsheet reference single browser offline",
}
STACK_NAMED = {"python": r"\bpython\b", "go": r"\bgolang\b|\b(?:in|with|using) go\b", "rust": r"\brust\b", "web": r"\b(?:plain|vanilla|only|just) (?:html|typescript|javascript)\b|\bno engine\b"}
STACK_PLAIN = set("and or the a of with for that must very small large heavy tools tool apps app libraries library files file line command at once start single".split())


def suggest_stack(text: str, kind: str, stacks: list[dict]) -> dict:
    said = f"{kind} {text}".lower()
    words = re.findall(r"[a-z0-9]+", said)
    best, best_score, best_hits = None, 0, []
    for stack in stacks:
        own = set(STACK_HINTS.get(stack["id"], "").split())
        own |= {w for phrase in stack["good_for"] for w in re.findall(r"[a-z0-9]+", phrase.lower())} - STACK_PLAIN
        against = {w for phrase in stack["not_for"] for w in re.findall(r"[a-z0-9]+", phrase.lower())} - STACK_PLAIN - own
        hits = [w for w in dict.fromkeys(words) if w in own]
        named = re.search(STACK_NAMED[stack["id"]], said)
        score = 2 * len(hits) - 2 * len(against & set(words)) + (10 if named else 0)
        if kind and kind.lower() in own:
            score += 1
        if score > best_score:
            best, best_score, best_hits = stack, score, [named.group(0)] if named else hits
    if best is None:
        base = next((s for s in stacks if s["id"] == BASE_STACK), stacks[0])
        return {"id": base["id"], "why": f"Nothing you wrote points to one kit, so this is the {base['name']}, the one most Form apps use."}
    shown = [f"\u201c{w}\u201d" for w in best_hits[:3]]
    listed = shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + " and " + shown[-1]
    return {"id": best["id"], "why": f"You wrote {listed}, and the {best['name']} suits {', '.join(best['good_for'][:2])}."}


def cmd_stacks(args: argparse.Namespace) -> int:
    try:
        stacks = load_stacks()
        if not stacks:
            raise NewError(f"no starter kit was found in {STACKS_DIR}")
    except (NewError, OSError) as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False) if args.json else f"formapp stacks: {e}", file=sys.stdout if args.json else sys.stderr)
        return 1
    chosen = suggest_stack(args.text or "", args.kind or "", stacks) if args.text or args.kind else None
    if args.json:
        fields = ("id", "name", "summary", "good_for", "not_for", "languages", "needs")
        out = {"stacks": [{k: s[k] for k in fields} for s in stacks], "default": BASE_STACK}
        print(json.dumps({**out, "suggested": chosen} if chosen else out, indent=2, ensure_ascii=False))
        return 0
    for s in stacks:
        print(f"{s['id']:<8} {s['name']}{' (the default)' if s['id'] == BASE_STACK else ''}: {s['summary']}")
        print(f"         good for {', '.join(s['good_for'])}")
        if s["not_for"]:
            print(f"         not for {', '.join(s['not_for'])}")
    if chosen:
        print(f"\nsuggested: {chosen['id']}. {chosen['why']}")
    return 0


FREE_TEXT = {"summary"}
LANGUAGES = {
    ".ts": "script", ".tsx": "script", ".js": "script", ".mjs": "script", ".cjs": "script", ".json": "json", ".py": "python", ".rs": "rust", ".go": "go",
    ".toml": "toml", ".yml": "yaml", ".yaml": "yaml", ".html": "markup", ".svg": "markup", ".xml": "markup", ".plist": "markup",
    ".md": "markdown", ".mdc": "markdown", ".sh": "shell", ".bat": "batch", ".cmd": "batch",
}
SPECIAL = set("\"'\\<>&`$%*[]|~^{}")


def language_of(rel: str, text: str) -> str:
    name = rel.rsplit("/", 1)[-1].lower()
    if "." not in name:
        return "shell" if re.match(r"#!.*sh\b", text) else ""
    return LANGUAGES.get("." + name.rsplit(".", 1)[1], "")


def open_quote(before: str, quotes: str) -> str:
    held, skip = "", False
    for c in before:
        if skip:
            skip = False
        elif c == "\\" and held != "'":
            skip = True
        elif held:
            held = "" if c == held else held
        elif c in quotes:
            held = c
    return held


def escaped(value: str, chars: str) -> str:
    return "".join("\\" + c if c in chars else c for c in value)


def in_yaml(value: str, before: str, after: str) -> str | None:
    quote = open_quote(before, "\"'")
    if quote == '"':
        return escaped(value, '\\"')
    if quote == "'":
        return value.replace("'", "''")
    return '"' + escaped(value, '\\"') + '"' if re.search(r"(?:[:-])\s+\Z", before) and not after.strip() else None


def in_script(value: str, before: str) -> str | None:
    quote = open_quote(before, "\"'`")
    return escaped(value, "\\`$" if quote == "`" else "\\" + quote) if quote else None


def in_markdown(value: str, source: str, start: int, before: str, after: str) -> str | None:
    if source.startswith("---\n") and start < source.find("\n---", 4):
        return in_yaml(value, before, after)
    if before.count("`") % 2:
        return None if "`" in value else value
    if before.rfind("<") > before.rfind(">"):
        return html.escape(value)
    value = re.sub(r"([\\`*\[\]|~])|((?<![A-Za-z0-9])_|_(?![A-Za-z0-9]))", r"\\\g<0>", value)
    return re.sub(r"&(?=#?\w+;)", "&amp;", value).replace("<", "&lt;").replace(">", "&gt;")


def in_markup(value: str, source: str, start: int, before: str) -> str | None:
    head = source[:start].lower()
    if head.rfind("<script") > head.rfind("</script"):
        said = in_script(value, before)
        return said.replace("<", "\\x3c") if said is not None else None
    return html.escape(value)


def in_batch(value: str, before: str) -> str | None:
    value = value.replace("%", "%%")
    if open_quote(before.replace("\\", "/"), '"'):
        return None if '"' in value else value
    return re.sub(r"[\^&<>|\"]", r"^\g<0>", value)


def in_quoted(value: str, language: str, before: str) -> str | None:
    quote = open_quote(before, "\"'`" if language in ("go", "shell") else "\"" if language in ("json", "rust") else "\"'")
    if language == "rust" and re.search(r"r#*\"[^\"]*\Z", before):
        return None
    if language == "shell":
        return escaped(value, '\\"$`') if quote == '"' else value.replace("'", "'\\''") if quote == "'" else None
    if quote == "`" or (language == "toml" and quote == "'"):
        return None if quote in value else value
    return escaped(value, "\\" + quote) if quote else None


def as_literal(value: str, language: str, source: str, start: int, end: int) -> str | None:
    before = source[source.rfind("\n", 0, start) + 1:start]
    after = source[end:].split("\n", 1)[0]
    if language == "markdown":
        said = in_markdown(value, source, start, before, after)
    elif language == "markup":
        said = in_markup(value, source, start, before)
    elif language == "yaml":
        said = in_yaml(value, before, after)
    elif language == "script":
        said = in_script(value, before)
    elif language == "batch":
        said = in_batch(value, before)
    else:
        said = in_quoted(value, language, before) if language else None
    return value if said is None and not SPECIAL.intersection(value) else said


class Renamer:
    def __init__(self, tokens: list[dict], values: dict[str, str], names: list[str]) -> None:
        self.values = values
        self.text = self._compile(tokens, locks=False)
        self.lock = self._compile([t for t in tokens if t.get("locks")], locks=True)
        self.path = self._compile([t for t in tokens if t["token"] in names and t["match"] == "text"], locks=False)

    def _compile(self, tokens: list[dict], locks: bool) -> tuple[re.Pattern[str], dict[str, dict]] | None:
        parts = []
        by_group: dict[str, dict] = {}
        for i, t in enumerate(tokens):
            if t["field"] not in self.values:
                raise NewError(f"TEMPLATE.json: the token {t['token']!r} names the field {t['field']!r}, which new does not know")
            word = re.escape(t["token"])
            if t["match"] == "number":
                pattern = rf"(?<![0-9]){word}(?![0-9])"
            elif t["match"] == "keyed":
                keys = "|".join(re.escape(k) for k in t["keys"])
                pattern = rf"(?P<k{i}>[\"']?(?:{keys})[\"']?\s*[:=]\s*[\"']){word}(?=[\"'])"
            else:
                pattern = word
            parts.append(f"(?P<t{i}>{pattern})")
            by_group[f"t{i}"] = t
        if not parts:
            return None
        return re.compile("|".join(parts)), by_group

    def _apply(self, compiled: tuple[re.Pattern[str], dict[str, dict]] | None, text: str, rel: str = "") -> str:
        if compiled is None:
            return text
        pattern, by_group = compiled
        language = language_of(rel, text)

        def swap(m: re.Match[str]) -> str:
            group = next(g for g, t in by_group.items() if m.group(g) is not None)
            t = by_group[group]
            prefix = m.group("k" + group[1:]) if t["match"] == "keyed" else ""
            value = self.values[t["field"]]
            if t["field"] in FREE_TEXT:
                said = as_literal(value, language, text, m.start(), m.end())
                if said is None:
                    raise NewError(f"{rel} writes the {t['field']} at line {text.count(chr(10), 0, m.start()) + 1} where these characters cannot be written safely: the template must keep it inside double quotes there")
                return said
            return prefix + value

        return pattern.sub(swap, text)

    def contents(self, text: str, kind: str, rel: str) -> str:
        return self._apply(self.lock if kind == "lock" else self.text, text, rel)

    def rel(self, rel: str) -> str:
        return "/".join(self._apply(self.path, part) for part in rel.split("/"))


NEW_ID_RE = re.compile(r"^[a-z][a-z0-9]{1,31}\Z")
DISPLAY_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]{1,39}\Z")
KIND_RE = re.compile(r"^[a-z][a-z-]{1,23}\Z")
SUMMARY_BANNED = {EM_DASH, EN_DASH}
LICENCES_DIR = Path(__file__).resolve().parent.parent / "licences"
LICENCES_INDEX = "LICENCES.json"
SPDX_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+-]{1,40}\Z")
COPYLEFT_FAMILIES = ("GPL-", "LGPL-", "AGPL-", "MPL-", "EPL-", "EUPL-", "CDDL-", "OSL-", "CC-BY-SA-")


def load_licences(folder: Path) -> dict:
    path = folder / LICENCES_INDEX
    if path.is_symlink() or not path.is_file():
        raise NewError(f"{path} is missing: the kit lists the licences new can write there")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise NewError(f"{path} cannot be read as JSON ({e})")
    if not isinstance(data, dict) or data.get("format") != "form-app-licences" or data.get("format_version") != 1 or not isinstance(data.get("licences"), list):
        raise NewError(f"{path} is not a form-app-licences file, format version 1")
    rows = {}
    for row in data["licences"]:
        if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not isinstance(row.get("name"), str) or not isinstance(row.get("fill", {}), dict):
            raise NewError(f"{path}: each licence needs an id, a name and a fill object")
        if row.get("text") is not None and not isinstance(row["text"], str):
            raise NewError(f"{path}: the text of {row['id']} is neither a file name nor null")
        rows[row["id"]] = row
    unlisted = data.get("unlisted")
    if not isinstance(unlisted, dict) or not isinstance(unlisted.get("text"), str):
        raise NewError(f"{path}: unlisted must name the placeholder text")
    return {"rows": rows, "unlisted": unlisted}


def licence_text(folder: Path, name: str) -> str:
    path = folder / name
    if "/" in name or "\\" in name or name.startswith(".") or path.is_symlink() or not path.is_file():
        raise NewError(f"the licence text {path} is missing")
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise NewError(f"the licence text {path} cannot be read ({e})")


def filled(text: str, fill: dict, values: dict[str, str]) -> str:
    for placeholder, value in fill.items():
        if isinstance(placeholder, str) and isinstance(value, str) and placeholder:
            text = text.replace(placeholder, value.format(**values))
    return text


def is_copyleft(licence: str, row: dict | None) -> bool:
    return bool(row["copyleft"]) if row is not None else licence.startswith(COPYLEFT_FAMILIES)


def licence_notes(licence: str, row: dict | None) -> list[str]:
    notes = []
    if row is None:
        notes.append(f"{licence} is not on the registry's list, so LICENSE is a placeholder that you must replace with the full text of {licence}, and the owners decide on the licence at review.")
    if is_copyleft(licence, row):
        notes.append(f"{licence} is a copyleft licence, so this app cannot share code with the family's Apache-2.0 apps, and the owners weigh the licence at review.")
    return notes


def badge_label(licence: str) -> str:
    return quote(licence.replace("-", "--").replace("_", "__").replace(" ", "_"), safe="-_.")


def statement_part(value: object) -> str | None:
    if isinstance(value, str):
        return value
    if isinstance(value, list) and value and all(isinstance(piece, str) for piece in value):
        return "".join(value)
    return None


def licence_statements(sources: dict[str, Path], without: list[str], block: dict, words: dict[str, str]) -> dict[str, list[tuple[str, str]]]:
    statements = block.get("statements", [])
    if not isinstance(statements, list):
        raise NewError(f"{TEMPLATE_MAP}: licence.statements must be a list")
    edits: dict[str, list[tuple[str, str]]] = {}
    for s in statements:
        text = statement_part(s.get("text")) if isinstance(s, dict) else None
        new = statement_part(s.get("with")) if isinstance(s, dict) else None
        if text is None or not text or new is None or not isinstance(s.get("files"), list) or not s["files"]:
            raise NewError(f"{TEMPLATE_MAP}: each licence statement needs files, text and with (a string, or a list of strings joined with nothing between them)")
        s = {**s, "text": text}
        for key, word in words.items():
            new = new.replace("{" + key + "}", word)
        for rel in s["files"]:
            path = sources.get(rel) if isinstance(rel, str) else None
            if path is None and isinstance(rel, str) and under(rel, without):
                continue
            if path is None or path.is_symlink() or not path.is_file():
                raise NewError(f"{TEMPLATE_MAP}: the licence statement's file {rel} is not in the template")
            count = path.read_text(encoding="utf-8").count(s["text"])
            if count != 1:
                raise NewError(f"{TEMPLATE_MAP}: {rel} holds the licence statement {s['text'][:60]!r} {count} times, not once")
            edits.setdefault(rel, []).append((s["text"], new))
    return edits


def licence_plan(template: Path, sources: dict[str, Path], without: list[str], data: dict, values: dict[str, str], licences: dict, folder: Path) -> dict:
    block = data.get("licence")
    if not isinstance(block, dict) or not isinstance(block.get("file"), str) or not isinstance(block.get("holder"), str):
        raise NewError(f"{TEMPLATE_MAP}: licence must name the licence file and the copyright holder")
    kept_as = block.get("kept_as")
    if kept_as is not None and (not isinstance(kept_as, str) or not kept_as or kept_as.startswith("/") or any(p in ("", ".", "..") for p in kept_as.split("/"))):
        raise NewError(f"{TEMPLATE_MAP}: licence.kept_as must be a relative path inside the new app")
    licence = values["licence"]
    row = licences["rows"].get(licence)
    if licence == str(data["template"]["licence"]):
        return {"overrides": {}, "added": {}, "edits": {}, "row": row}
    source = template / block["file"]
    if source.is_symlink() or not source.is_file():
        raise NewError(f"the template's licence file {block['file']} is missing")
    added = {kept_as: source.read_bytes()} if kept_as else {}
    fill_values = {"year": str(date.today().year), "holder": block["holder"], "id": licence}
    if row is not None and row.get("text"):
        text = filled(licence_text(folder, row["text"]), row.get("fill", {}), fill_values)
    elif row is not None:
        raise NewError(f"{LICENCES_INDEX} gives {licence} no text, and the template's own licence is {data['template']['licence']}")
    else:
        unlisted = licences["unlisted"]
        text = filled(licence_text(folder, unlisted["text"]), unlisted.get("fill", {}), fill_values)
    words = {"id": licence, "name": row["name"] if row is not None else f"licence {licence}", "badge": badge_label(licence)}
    edits = licence_statements(sources, without, block, words)
    if block["file"] in edits:
        raise NewError(f"{TEMPLATE_MAP}: a licence statement names {block['file']}, which new writes whole")
    return {"overrides": {block["file"]: text.encode("utf-8")}, "added": added, "edits": edits, "row": row}


def port_value(label: str, value: int) -> int:
    if not 1024 <= value <= 65535:
        raise NewError(f"the {label} port {value} is outside 1024 to 65535")
    return value


FIRST_WINDOW, FIRST_ENGINE, PORT_STEP, PORT_TRIES = 6300, 8300, 10, 160


def own_kind(app_id: str) -> str:
    rest = app_id[4:] if app_id.startswith("form") else app_id
    rest = re.sub(r"[0-9]", "", rest)
    return rest if KIND_RE.match(rest) and rest != TEMPLATE_KIND else "app"


def free_ports(taken: set[int]) -> tuple[int, int]:
    for n in range(PORT_TRIES):
        window, engine = FIRST_WINDOW + n * PORT_STEP, FIRST_ENGINE + n * PORT_STEP
        if not {window, window + 1, engine} & taken:
            return window, engine
    raise NewError("no free block of ports was found from 6300 to 7900: give --window-port and --engine-port")


def hue_ink(hue: str) -> str:
    n = int(hue[1:], 16)

    def lin(c: int) -> float:
        s = c / 255
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    lum = 0.2126 * lin((n >> 16) & 255) + 0.7152 * lin((n >> 8) & 255) + 0.0722 * lin(n & 255)
    return "#000000" if (lum + 0.05) / 0.05 >= 1.05 / (lum + 0.05) else "#ffffff"


def hsl_hex(h: float, s: float, l: float) -> str:
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))


def pick_hue(given: str | None, app_id: str, family: dict) -> str:
    hues = [(a["name"], a["hue"]) for a in family["apps"] if a["hue"] and HUE_RE.match(a["hue"])]
    if given is not None:
        hue = given.lower()
        if not HUE_RE.match(hue):
            raise NewError(f"the hue {given!r} is not a colour written #rrggbb")
        near = [(name, h) for name, h in hues if hue_distance(hue, h) < 12]
        if near:
            raise NewError(f"the hue {hue} is {near[0][0]}'s ({near[0][1]}) or too close to it: choose another")
        return hue
    seed = sum(ord(c) * (i + 1) for i, c in enumerate(app_id))
    free: list[str] = []
    best, gap = "", -1
    for step in range(72):
        for sat in (0.72, 0.55):
            for light in (0.66, 0.6, 0.72):
                hue = hsl_hex((step * 5) / 360, sat, light)
                far = min((hue_distance(hue, h) for _, h in hues), default=255)
                if far >= 40:
                    free.append(hue)
                if far > gap:
                    best, gap = hue, far
    return free[seed % len(free)] if free else best


def new_values(args: argparse.Namespace, data: dict, taken: set[str], family: dict) -> dict[str, str]:
    base = data["template"]
    app_id = args.id
    if not NEW_NAME_RE.match(app_id):
        raise NewError(f"the id {app_id!r} does not match the catalogue pattern ^[a-z][a-z0-9-]{{1,31}}$")
    if not NEW_ID_RE.match(app_id):
        raise NewError(f"the id {app_id!r} holds a hyphen: the template writes the id inside Python, Rust and tool names, so new takes lower-case letters and digits only")
    if app_id == base["id"]:
        raise NewError(f"the id {app_id!r} is the template's own")
    if app_id in taken:
        raise NewError(f"the id {app_id!r} is taken by a family app")
    name = args.name
    if not DISPLAY_NAME_RE.match(name):
        raise NewError(f"the name {name!r} is not one word of letters and digits starting with a letter, 2 to 40 characters (FormDemo, not \"Form Demo\")")
    if name.lower() == str(base["name"]).lower():
        raise NewError(f"the name {name!r} is the template's own")
    identifier = args.identifier or f"ai.nodemode.{app_id}"
    if not IDENT_RE.match(identifier):
        raise NewError(f"the identifier {identifier!r} does not match ^[a-z0-9]+(\\.[a-z0-9-]+)+$")
    if identifier == base["identifier"]:
        raise NewError(f"the identifier {identifier!r} is the template's own")
    kind = args.kind or own_kind(app_id)
    if not KIND_RE.match(kind):
        raise NewError(f"the kind {kind!r} does not match ^[a-z][a-z-]{{1,23}}$")
    if kind == str(base["kind"]):
        raise NewError(f"the kind {kind!r} is the template's own: give one word for the kind of work the app does, such as editor, viewer or audio")
    summary = str(base["summary"]) if args.summary is None else args.summary
    if not 1 <= len(summary) <= 160 or not summary.isprintable() or SUMMARY_BANNED.intersection(summary) or PICTOGRAPH_RE.search(summary):
        raise NewError("the summary is one printable line of 1 to 160 characters, without the dashes U+2013 and U+2014 and without pictographs; quotes, apostrophes, backslashes and the other signs are allowed")
    licence = args.licence or str(base["licence"])
    if not SPDX_ID_RE.match(licence):
        raise NewError(f"the licence {licence!r} is not an SPDX id as the registry's submission takes one: a letter or digit, then 1 to 40 letters, digits, dots, plus signs and hyphens (MIT, GPL-3.0-only, EUPL-1.2)")
    taken_ports = {p: a["name"] for a in family["apps"] for p in a["ports"]}
    reserved = family["reserved"] | {int(base["window_port"]), int(base["preview_port"]), int(base["engine_port"])}
    given = {p for p in (args.window_port, args.window_port + 1 if args.window_port else None, args.engine_port) if p}
    free_window, free_engine = free_ports(set(taken_ports) | reserved | given)
    window = free_window if args.window_port is None else args.window_port
    engine = free_engine if args.engine_port is None else args.engine_port
    window = port_value("window", window)
    preview = port_value("preview", window + 1)
    engine = port_value("engine", engine)
    if engine in (window, preview):
        raise NewError(f"the engine port {engine} is the window port {window} or the preview port {preview}")
    for label, port in (("window", window), ("preview", preview), ("engine", engine)):
        if port in taken_ports:
            raise NewError(f"the {label} port {port} is {taken_ports[port]}'s: leave the ports out and new picks free ones, or give others")
        if port in reserved:
            raise NewError(f"the {label} port {port} is reserved (the template's own, or an outside program's): leave the ports out and new picks free ones, or give others")
    hue = pick_hue(args.hue, app_id, family)
    return {
        "hue": hue,
        "hue_page": f"--accent-color:{hue};--text-on-accent:{hue_ink(hue)}",
        "id": app_id,
        "name": name,
        "env": app_id.upper(),
        "identifier": identifier,
        "kind": kind,
        "summary": summary,
        "licence": licence,
        "window_port": str(window),
        "preview_port": str(preview),
        "engine_port": str(engine),
    }


def family_ids(path: Path) -> set[str]:
    try:
        raw = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise NewError(f"the family ids file {path} cannot be read ({e})")
    try:
        data = json.loads(raw)
    except ValueError:
        return {line.split("#", 1)[0].strip().lower() for line in raw.splitlines() if line.split("#", 1)[0].strip()}
    if isinstance(data, dict):
        data = data.get("apps", [])
    if not isinstance(data, list):
        raise NewError(f"the family ids file {path} is JSON but neither a list nor an object with apps")
    found: set[str] = set()
    for item in data:
        if isinstance(item, str):
            found.add(item.lower())
        elif isinstance(item, dict):
            for key in ("id", "app"):
                if isinstance(item.get(key), str):
                    found.add(item[key].lower())
    return found


def is_binary(data: bytes) -> bool:
    if b"\x00" in data[:8192]:
        return True
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return True
    return False


def open_destination(dest: Path, kits: list[Path]) -> Path:
    if os.path.islink(dest):
        raise NewError(f"{dest} is a symbolic link; new never follows one")
    for kit in kits:
        if dest.resolve().is_relative_to(kit.resolve()):
            raise NewError(f"{dest} is inside the kit's own {kit.name} folder")
    if dest.exists():
        if not dest.is_dir():
            raise NewError(f"{dest} exists and is not a folder")
        if any(dest.iterdir()):
            raise NewError(f"{dest} exists and is not empty")
    else:
        parent = dest.absolute().parent
        if not parent.is_dir():
            raise NewError(f"the folder {parent} does not exist")
        os.mkdir(dest)
    return dest.resolve()


def make_dirs(root: Path, rel_dir: str) -> None:
    at = root
    for part in [p for p in rel_dir.split("/") if p]:
        at = at / part
        if os.path.islink(at):
            raise NewError(f"{at} became a symbolic link while new was writing")
        if not at.exists():
            os.mkdir(at)
        elif not at.is_dir():
            raise NewError(f"{at} is not a folder")


def write_new(sources: dict[str, Path], root: Path, plan: list[tuple[str, str]], renamer: Renamer, chosen: dict) -> list[str]:
    overrides, added, edits = chosen["overrides"], chosen["added"], chosen["edits"]
    unplanned = sorted(set(edits) - {rel for rel, kind in plan if kind in ("renamed", "lock")})
    if unplanned:
        raise NewError(f"{TEMPLATE_MAP}: the licence statements name {', '.join(unplanned)}, which new does not copy with its names replaced")
    targets: dict[str, str] = {}
    for rel, _ in plan:
        out = renamer.rel(rel)
        parts = out.split("/")
        if out.startswith("/") or any(p in ("", ".", "..") for p in parts):
            raise NewError(f"{rel} would be written as {out!r}, outside the new folder")
        if out in targets:
            raise NewError(f"{rel} and {targets[out]} would both be written as {out}")
        targets[out] = rel
    for out in added:
        if out in targets:
            raise NewError(f"{out} is written from the template's {targets[out]} and would be written again by new itself")
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    written: list[str] = []
    jobs: list[tuple[str, bytes, int]] = []
    for rel, kind in plan:
        src = sources[rel]
        data = overrides[rel] if rel in overrides else src.read_bytes()
        if rel not in overrides and kind != "verbatim" and not is_binary(data):
            text = data.decode("utf-8")
            for old, new in edits.get(rel, []):
                text = text.replace(old, new, 1)
            data = renamer.contents(text, kind, rel).encode("utf-8")
        jobs.append((renamer.rel(rel), data, src.lstat().st_mode & 0o777))
    jobs.extend((out, data, 0o644) for out, data in sorted(added.items()))
    for out, data, mode in jobs:
        target = root / out
        make_dirs(root, out.rpartition("/")[0])
        try:
            target.parent.resolve().relative_to(root)
        except ValueError:
            raise NewError(f"{out} would be written outside {root}")
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | nofollow | getattr(os, "O_BINARY", 0), mode)
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.chmod(target, mode)
        written.append(out)
    return sorted(written)


def cmd_new(args: argparse.Namespace) -> int:
    template = Path(args.template) if args.template else TEMPLATE_DIR
    try:
        data = load_template(template)
        family = load_family()
        taken = (family_ids(Path(args.family_ids)) if args.family_ids else set()) | {a["id"] for a in family["apps"]}
        values = new_values(args, data, taken, family)
        licences = load_licences(LICENCES_DIR)
        stack = load_stack(args.stack)
        plan, sources = lay_over(template, data, stack)
        chosen = licence_plan(template, sources, stack.get("without", []), data, values, licences, LICENCES_DIR)
        overrides, licence_row = chosen["overrides"], chosen["row"]
        renamer = Renamer(data["tokens"], values, data["names"])
        chosen["added"][STACK_RECORD] = renamer.contents(stack_record(stack), "renamed", STACK_RECORD).encode("utf-8")
        absent = sorted(set(overrides) - {rel for rel, _ in plan})
        if absent:
            raise NewError(f"{TEMPLATE_MAP} names {', '.join(absent)} as the licence file, but the template holds no such file")
        root = open_destination(Path(args.dest), [template, STACKS_DIR])
        files = write_new(sources, root, plan, renamer, chosen)
    except (NewError, OSError) as e:
        if args.json:
            print(json.dumps({"error": str(e)}, ensure_ascii=False))
        else:
            print(f"formapp new: {e}", file=sys.stderr)
        return 1
    notes = licence_notes(values["licence"], licence_row)
    if args.json:
        print(json.dumps({"path": str(root), "id": values["id"], "name": values["name"], "stack": stack["id"], "files": files, "licence": values["licence"], "kind": values["kind"], "hue": values["hue"], "ports": {"window": int(values["window_port"]), "preview": int(values["preview_port"]), "engine": int(values["engine_port"])}, "notes": notes}, indent=2, ensure_ascii=False))
        return 0
    print(f"made {root}: {values['name']} ({values['id']}) from the {data['template']['name']} template, {stack['name']}")
    print(f"  identifier {values['identifier']} · window {values['window_port']} · preview {values['preview_port']} · engine {values['engine_port']} · kind {values['kind']} · hue {values['hue']} · licence {values['licence']}")
    print(f"  {len(files)} files; nothing was installed, built or regenerated")
    for note in notes:
        print(f"note: {note}")
    print(f"next: cd {root} && ./{values['id']}_oc_install, then ./{values['id']} doctor")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="formapp", description="Check a Form app folder against the Form App Contract. Reads files only; runs nothing from the folder.")
    ap.add_argument("--version", action="version", version=f"Form App Contract {CONTRACT_VERSION}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate", help="check every clause the tool can check and print one report; exit 1 when a MUST clause fails")
    v.add_argument("folder", nargs="?", help="the app's folder; with --explain it may be left out")
    v.add_argument("--json", action="store_true", help="print the report as JSON (schema/contract-report.schema.json)")
    v.add_argument("--explain", action="append", metavar="CLAUSE", help="print the clause's text from CONTRACT.md, what the checker reads for it, what it found in the folder and what to change; may be given more than once")
    v.set_defaults(fn=cmd_validate)
    e = sub.add_parser("entry", help="print the app's proposed registry entry, apps/<app>.json")
    e.add_argument("folder")
    e.set_defaults(fn=cmd_entry)
    n = sub.add_parser("new", help="copy the app template into a new folder under a new name; installs, builds and regenerates nothing")
    n.add_argument("dest", help="the new app's folder: must not exist, or be empty")
    n.add_argument("--id", required=True, help="the catalogue id, launcher and registry name: lower-case letters and digits")
    n.add_argument("--name", required=True, help="the display name, one word: FormDemo")
    n.add_argument("--stack", choices=list(STACK_FOLDERS), default=BASE_STACK, help="the starter kit: what the engine is written in (default python; stacks says what each is good for)")
    n.add_argument("--identifier", help="the bundle identifier (default ai.nodemode.<id>)")
    n.add_argument("--kind", help="the catalogue kind, one word for the kind of work (default the id without form, or app; never the template's starter)")
    n.add_argument("--hue", help="the app's hue, its accent and its colour in FormPortal, #rrggbb (default one chosen from the id, far from every family app's hue in kit/family.json)")
    n.add_argument("--summary", help="the one-line catalogue summary (default the template's)")
    n.add_argument("--licence", "--license", dest="licence", help="the SPDX id of the app's licence (default the template's, Apache-2.0); the kit writes the text of Apache-2.0, MIT, BSD-2-Clause, BSD-3-Clause, ISC, MPL-2.0, GPL-3.0-only and GPL-3.0-or-later, and for any other id a placeholder LICENSE the author replaces")
    n.add_argument("--window-port", type=int, help="the window's port; the preview takes the next one (default, with the engine's: the first block from 6300 and 8300, in steps of ten, that no family app in kit/family.json uses)")
    n.add_argument("--engine-port", type=int, help="the engine's port (default as for the window's)")
    n.add_argument("--family-ids", help="a file of more ids the family's apps already use, beside kit/family.json's: one per line, or JSON (a list of ids, or of objects with id or app, or an object with apps)")
    n.add_argument("--json", action="store_true", help="print {path, id, name, files, licence, notes} as JSON, or {error} when nothing was made")
    n.add_argument("--template", help=argparse.SUPPRESS)
    n.set_defaults(fn=cmd_new)
    s = sub.add_parser("stacks", help="list the starter kits new can make an app from, and suggest one for an idea")
    s.add_argument("--for", dest="text", metavar="TEXT", help="what the app is meant to do, in plain words: also prints the kit that suits it and why")
    s.add_argument("--kind", help="the app's kind, one word, read together with --for")
    s.add_argument("--json", action="store_true", help="print {stacks, default, suggested} as JSON, or {error}")
    s.set_defaults(fn=cmd_stacks)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
