use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, OnceLock, PoisonError};
use std::time::{Duration, Instant};

use regex::Regex;
use serde_json::{json, Value};

use crate::config::{self, Env};
use crate::process;

pub struct Program {
    pub key: &'static str,
    pub title: &'static str,
    names: &'static [&'static str],
    install: &'static str,
    install_windows: &'static str,
    home: &'static [&'static str],
    windows: &'static [&'static str],
    mac_files: &'static [&'static str],
    windows_search: &'static [&'static str],
    real: Option<(&'static str, &'static str)>,
    pub override_var: &'static str,
}

pub const PROGRAMS: [Program; 5] = [
    Program {
        key: "claude",
        title: "Claude Code",
        names: &["claude"],
        install: "curl -fsSL https://claude.ai/install.sh | bash",
        install_windows: "irm https://claude.ai/install.ps1 | iex",
        home: &[".claude/local", ".claude/bin"],
        windows: &["home:.claude/local", "home:.claude/bin", "local:Programs/claude", "roaming:Programs/claude"],
        mac_files: &[],
        windows_search: &[],
        real: None,
        override_var: "FORMSTARTER_CLAUDE_BIN",
    },
    Program {
        key: "codex",
        title: "Codex",
        names: &["codex"],
        install: "npm install -g @openai/codex",
        install_windows: "npm install -g @openai/codex",
        home: &[],
        windows: &["local:Programs/OpenAI/Codex/bin"],
        mac_files: &["Codex.app/Contents/Resources/codex", "Codex.app/Contents/Resources/bin/codex"],
        windows_search: &[],
        real: None,
        override_var: "FORMSTARTER_CODEX_BIN",
    },
    Program {
        key: "cursor",
        title: "Cursor",
        names: &["cursor-agent", "agent"],
        install: "curl https://cursor.com/install -fsS | bash",
        install_windows: "irm 'https://cursor.com/install?win32=true' | iex",
        home: &[".local/share/cursor-agent/versions/*"],
        windows: &["local:cursor-agent"],
        mac_files: &[],
        windows_search: &[],
        real: Some(("agent", "cursor")),
        override_var: "FORMSTARTER_CURSOR_BIN",
    },
    Program {
        key: "antigravity",
        title: "Antigravity",
        names: &["agy"],
        install: "curl -fsSL https://antigravity.google/cli/install.sh | bash",
        install_windows: "irm https://antigravity.google/cli/install.ps1 | iex",
        home: &[],
        windows: &[],
        mac_files: &[],
        windows_search: &["antigravity", "agy"],
        real: None,
        override_var: "FORMSTARTER_ANTIGRAVITY_BIN",
    },
    Program {
        key: "grok",
        title: "Grok",
        names: &["grok"],
        install: "curl -fsSL https://x.ai/cli/install.sh | bash",
        install_windows: "irm https://x.ai/cli/install.ps1 | iex",
        home: &[".grok/bin"],
        windows: &["home:.grok/bin", "local:Programs/grok"],
        mac_files: &[],
        windows_search: &[],
        real: None,
        override_var: "FORMSTARTER_GROK_BIN",
    },
];

const KEEP_ENV: [&str; 4] = ["CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CONFIG_DIR"];
const MARK: &str = "__FORM_AGENT_LOOKUP__";
const RETRY: Duration = Duration::from_secs(60);
const SHELL_WAIT: Duration = Duration::from_secs(10);
pub const CHECK_WAIT: Duration = Duration::from_secs(15);
const SEP: char = if cfg!(windows) { ';' } else { ':' };
pub const REFUSAL: &str = "Windows starts this program through the command interpreter (cmd.exe), which would change or act on the text, so it was not started. Pass long or special text through standard input or a file if the program supports it, or point the setting at the program's .exe or node script so it starts without the command interpreter.";

#[derive(Clone)]
pub struct Found {
    pub program: &'static Program,
    pub path: Option<String>,
    pub how: &'static str,
    pub state: &'static str,
    pub version: Option<String>,
    pub error: String,
    pub looked: Vec<String>,
}

#[derive(Clone)]
struct ShellPath {
    dirs: Vec<String>,
    note: String,
    at: Instant,
}

#[derive(Clone)]
struct Checked {
    state: &'static str,
    version: Option<String>,
    error: String,
    at: Instant,
}

type Stamp = (String, Option<std::time::SystemTime>, u64);

static SHELL: Mutex<Option<ShellPath>> = Mutex::new(None);
static CHECKED: OnceLock<Mutex<HashMap<Stamp, Checked>>> = OnceLock::new();

pub fn program(key: &str) -> Option<&'static Program> {
    static TABLE: [Program; 5] = PROGRAMS;
    TABLE.iter().find(|p| p.key == key)
}

pub fn forget() {
    *SHELL.lock().unwrap_or_else(PoisonError::into_inner) = None;
    checked().lock().unwrap_or_else(PoisonError::into_inner).clear();
}

fn checked() -> &'static Mutex<HashMap<Stamp, Checked>> {
    CHECKED.get_or_init(|| Mutex::new(HashMap::new()))
}

impl Program {
    pub fn install(&self) -> &'static str {
        if cfg!(windows) { self.install_windows } else { self.install }
    }

    pub fn install_words(&self, env: &Env) -> Vec<String> {
        let line = self.install().to_string();
        if cfg!(windows) {
            return ["powershell.exe", "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command"].map(String::from).into_iter().chain([line]).collect();
        }
        vec![login_shell(env), "-l".into(), "-c".into(), line]
    }

    fn trusted(&self, path: &Path) -> bool {
        let Some((name, word)) = self.real else { return true };
        let file = plain_name(path);
        let stem = [".exe", ".cmd", ".bat"].iter().find_map(|end| file.strip_suffix(end)).unwrap_or(&file).to_string();
        stem != name || std::fs::canonicalize(path).is_ok_and(|real| real.to_string_lossy().to_lowercase().contains(word))
    }

    fn on_path(&self, path: &str) -> Option<String> {
        self.names.iter().filter_map(|name| which(name, path)).find(|hit| self.trusted(Path::new(hit)))
    }
}

fn var<'a>(env: &'a Env, name: &str) -> &'a str {
    env.get(name).map(String::as_str).unwrap_or_default()
}

pub fn runnable(path: &Path) -> bool {
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        path.metadata().is_ok_and(|m| m.is_file() && m.permissions().mode() & 0o111 != 0)
    }
    #[cfg(not(unix))]
    path.is_file()
}

pub fn which(name: &str, path: &str) -> Option<String> {
    let endings: &[&str] = if !cfg!(windows) || Path::new(name).extension().is_some() { &[""] } else { &[".exe", ".cmd", ".bat"] };
    path.split(SEP)
        .filter(|dir| !dir.is_empty() && Path::new(dir).is_absolute())
        .flat_map(|dir| endings.iter().map(move |end| Path::new(dir).join(format!("{name}{end}"))))
        .find(|file| runnable(file))
        .map(|file| file.to_string_lossy().into_owned())
}

pub fn short(path: &str) -> String {
    let home = config::home().to_string_lossy().into_owned();
    match path.strip_prefix(&home) {
        Some(rest) if !home.is_empty() && (rest.is_empty() || rest.starts_with(std::path::MAIN_SEPARATOR)) => format!("~{rest}"),
        _ => path.to_string(),
    }
}

fn versions(base: PathBuf, tail: &str) -> Vec<PathBuf> {
    let Ok(entries) = std::fs::read_dir(base) else { return Vec::new() };
    let mut kept: Vec<PathBuf> = entries.flatten().map(|e| e.path()).filter(|p| p.is_dir()).collect();
    let key = |p: &PathBuf| -> Vec<u64> {
        p.file_name().unwrap_or_default().to_string_lossy().split(|c: char| !c.is_ascii_digit()).filter_map(|n| n.parse().ok()).collect()
    };
    kept.sort_by_key(|p| std::cmp::Reverse(key(p)));
    kept.into_iter().map(|p| if tail.is_empty() { p } else { p.join(tail) }).collect()
}

fn windows_roots(env: &Env) -> [(&'static str, PathBuf); 3] {
    let home = config::home();
    let or = |name: &str, last: &str| if var(env, name).is_empty() { home.join("AppData").join(last) } else { PathBuf::from(var(env, name)) };
    [("roaming", or("APPDATA", "Roaming")), ("local", or("LOCALAPPDATA", "Local")), ("home", home.clone())]
}

fn unique(paths: Vec<PathBuf>) -> Vec<PathBuf> {
    let mut out: Vec<PathBuf> = Vec::new();
    for path in paths {
        if !out.contains(&path) {
            out.push(path);
        }
    }
    out
}

fn folders(program: &Program, env: &Env) -> Vec<PathBuf> {
    let home = config::home();
    let mut out = Vec::new();
    for key in ["NPM_CONFIG_PREFIX", "npm_config_prefix"] {
        if !var(env, key).is_empty() {
            out.push(if cfg!(windows) { PathBuf::from(var(env, key)) } else { Path::new(var(env, key)).join("bin") });
        }
    }
    for (key, tail) in [("PNPM_HOME", ""), ("VOLTA_HOME", "bin"), ("BUN_INSTALL", "bin"), ("NVM_SYMLINK", "")] {
        if !var(env, key).is_empty() {
            out.push(if tail.is_empty() { PathBuf::from(var(env, key)) } else { Path::new(var(env, key)).join(tail) });
        }
    }
    if cfg!(windows) {
        let roots = windows_roots(env);
        let root = |name: &str| roots.iter().find(|(key, _)| *key == name).map(|(_, p)| p.clone()).unwrap_or_default();
        out.extend([home.join(".local/bin"), root("roaming").join("npm"), root("local").join("npm"), root("local").join("pnpm"), root("local").join("Volta").join("bin"), home.join(".bun/bin"), home.join(".volta/bin")]);
        out.extend(program.windows.iter().filter_map(|place| place.split_once(':')).map(|(name, rest)| rest.split('/').fold(root(name), |at, part| at.join(part))));
        return unique(out);
    }
    out.extend([".local/bin", ".npm-global/bin", ".bun/bin", ".volta/bin", ".local/share/pnpm"].map(|p| home.join(p)));
    if cfg!(target_os = "macos") {
        out.push(home.join("Library/pnpm"));
    }
    out.extend(versions(home.join(".nvm/versions/node"), "bin"));
    out.extend(versions(home.join(".local/share/fnm/node-versions"), "installation/bin"));
    out.extend(versions(home.join("Library/Application Support/fnm/node-versions"), "installation/bin"));
    out.extend(versions(home.join(".asdf/installs/nodejs"), "bin"));
    out.extend(versions(home.join(".local/share/mise/installs/node"), "bin"));
    out.extend([home.join(".asdf/shims"), home.join(".local/share/mise/shims")]);
    for place in program.home {
        match place.split_once('*') {
            Some((base, tail)) => out.extend(versions(home.join(base.trim_matches('/')), tail.trim_matches('/'))),
            None => out.push(home.join(place)),
        }
    }
    let system: &[&str] = if cfg!(target_os = "macos") { &["/opt/homebrew/bin", "/usr/local/bin", "/opt/local/bin"] } else { &["/usr/local/bin", "/usr/bin", "/snap/bin", "/home/linuxbrew/.linuxbrew/bin"] };
    out.extend(system.iter().map(PathBuf::from));
    unique(out)
}

fn searched(root: &Path, fragments: &[&str]) -> Vec<PathBuf> {
    let named = |p: &Path| fragments.iter().any(|f| p.file_name().unwrap_or_default().to_string_lossy().to_lowercase().contains(f));
    let inside = |p: &Path| -> Vec<PathBuf> {
        let mut out: Vec<PathBuf> = std::fs::read_dir(p).map(|d| d.flatten().map(|e| e.path()).filter(|p| p.is_dir()).collect()).unwrap_or_default();
        out.sort();
        out
    };
    let mut out = Vec::new();
    for one in inside(root) {
        let first = named(&one);
        let below = inside(&one).into_iter().filter(|two| first || named(two)).collect::<Vec<_>>();
        if first {
            out.push(one);
        }
        out.extend(below);
    }
    out
}

fn candidates(program: &Program, env: &Env) -> Vec<PathBuf> {
    let mut places = folders(program, env);
    if cfg!(windows) && !program.windows_search.is_empty() {
        places.extend(searched(&windows_roots(env)[1].1, program.windows_search));
    }
    let endings: &[&str] = if cfg!(windows) { &[".exe", ".cmd", ".bat"] } else { &[""] };
    let mut out: Vec<PathBuf> = unique(places).iter().flat_map(|folder| program.names.iter().flat_map(move |name| endings.iter().map(move |end| folder.join(format!("{name}{end}"))))).collect();
    if cfg!(target_os = "macos") {
        for apps in [PathBuf::from("/Applications"), config::home().join("Applications")] {
            out.extend(program.mac_files.iter().map(|inside| apps.join(inside)));
        }
    }
    out
}

pub fn login_shell(env: &Env) -> String {
    let chosen = var(env, "SHELL");
    if !chosen.is_empty() {
        return chosen.to_string();
    }
    if cfg!(target_os = "macos") && Path::new("/bin/zsh").exists() {
        return "/bin/zsh".into();
    }
    which("bash", var(env, "PATH")).unwrap_or_else(|| "/bin/sh".into())
}

fn file_name(path: &str) -> String {
    Path::new(path).file_name().unwrap_or_default().to_string_lossy().into_owned()
}

fn ask_shell(shell: &str, flags: &[&str], env: &Env) -> Option<Vec<String>> {
    let script = if file_name(shell) == "fish" { format!("printf '%s%s%s' {MARK} (string join : $PATH) {MARK}") } else { format!("printf \"%s%s%s\" {MARK} \"$PATH\" {MARK}") };
    let argv: Vec<String> = [shell].iter().chain(flags).map(|s| s.to_string()).chain(["-c".into(), script]).collect();
    let said = process::run(&argv, env, SHELL_WAIT).ok()?;
    let inside = said.out.split(MARK).nth(1)?;
    let dirs: Vec<String> = inside.split(SEP).filter(|p| !p.is_empty()).map(str::to_string).collect();
    (!dirs.is_empty()).then_some(dirs)
}

#[cfg(windows)]
fn registry_path(env: &Env) -> Vec<String> {
    use windows_sys::Win32::System::Registry::{RegGetValueW, HKEY, HKEY_CURRENT_USER, HKEY_LOCAL_MACHINE, RRF_NOEXPAND, RRF_RT_REG_EXPAND_SZ, RRF_RT_REG_SZ};
    let wide = |s: &str| s.encode_utf16().chain([0]).collect::<Vec<u16>>();
    let read = |root: HKEY, key: &str| -> Option<String> {
        let (key, name) = (wide(key), wide("Path"));
        let flags = RRF_RT_REG_SZ | RRF_RT_REG_EXPAND_SZ | RRF_NOEXPAND;
        let mut size = 0u32;
        let null = std::ptr::null_mut();
        if unsafe { RegGetValueW(root, key.as_ptr(), name.as_ptr(), flags, null, null.cast(), &mut size) } != 0 {
            return None;
        }
        let mut buffer = vec![0u16; size as usize / 2 + 1];
        size = (buffer.len() * 2) as u32;
        if unsafe { RegGetValueW(root, key.as_ptr(), name.as_ptr(), flags, null, buffer.as_mut_ptr().cast(), &mut size) } != 0 {
            return None;
        }
        Some(String::from_utf16_lossy(&buffer).trim_end_matches('\0').to_string())
    };
    let named = Regex::new("%([^%;]+)%").expect("a fixed pattern");
    let mut out: Vec<String> = Vec::new();
    for value in [read(HKEY_CURRENT_USER, "Environment"), read(HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")].into_iter().flatten() {
        let full = named.replace_all(&value, |hit: &regex::Captures| env.get(&hit[1].to_ascii_uppercase()).cloned().unwrap_or_else(|| hit[0].to_string()));
        for part in full.split(';').map(str::trim).filter(|p| !p.is_empty()) {
            if !out.iter().any(|have| have == part) {
                out.push(part.to_string());
            }
        }
    }
    out
}

#[cfg(not(windows))]
fn registry_path(_env: &Env) -> Vec<String> {
    Vec::new()
}

fn shell_path(env: &Env, fresh: bool) -> (Vec<String>, String) {
    let mut kept = SHELL.lock().unwrap_or_else(PoisonError::into_inner);
    if let Some(have) = kept.as_ref().filter(|have| !fresh && (!have.dirs.is_empty() || have.at.elapsed() < RETRY)) {
        return (have.dirs.clone(), have.note.clone());
    }
    let (dirs, note) = if cfg!(windows) {
        let dirs = registry_path(env);
        let note = if dirs.is_empty() { "the Path values in the registry (none could be read)" } else { "the Path values in the registry" };
        (dirs, note.to_string())
    } else {
        let shell = login_shell(env);
        let name = file_name(&shell);
        let wait = SHELL_WAIT.as_secs();
        if let Some(dirs) = ask_shell(&shell, &["-l", "-i"], env) {
            (dirs, format!("your shell ({name}, login and interactive)"))
        } else if let Some(dirs) = ask_shell(&shell, &["-l"], env) {
            (dirs, format!("your shell ({name}, login only: the interactive start gave no PATH within {wait} s)"))
        } else {
            (Vec::new(), format!("your shell ({name} gave no PATH within {wait} s)"))
        }
    };
    *kept = Some(ShellPath { dirs: dirs.clone(), note: note.clone(), at: Instant::now() });
    (dirs, note)
}

fn find(program: &'static Program, env: &Env, fresh: bool) -> Found {
    let mut found = Found { program, path: None, how: "", state: "missing", version: None, error: String::new(), looked: Vec::new() };
    let at = |found: &mut Found, path: String, how: &'static str| {
        found.path = Some(path);
        found.how = how;
        found.state = "found";
    };
    let given = var(env, program.override_var).trim().to_string();
    if !given.is_empty() {
        let chosen = config::expand(&given);
        if runnable(&chosen) {
            at(&mut found, chosen.to_string_lossy().into_owned(), "override");
            return found;
        }
        found.looked.push(format!("{} ({given}, which is not a program that can run)", program.override_var));
    }
    let own = var(env, "PATH");
    if let Some(hit) = program.on_path(own) {
        at(&mut found, hit, "path");
        return found;
    }
    found.looked.push(format!("PATH ({})", if own.is_empty() { "empty" } else { own }));
    let places = candidates(program, env);
    if let Some(hit) = places.iter().find(|p| runnable(p) && program.trusted(p)) {
        at(&mut found, hit.to_string_lossy().into_owned(), "folder");
        return found;
    }
    let parents = unique(places.iter().filter_map(|p| p.parent().map(Path::to_path_buf)).collect());
    found.looked.push(parents.iter().map(|p| short(&p.to_string_lossy())).collect::<Vec<_>>().join(", "));
    let (dirs, note) = shell_path(env, fresh);
    if let Some(hit) = program.on_path(&dirs.join(&SEP.to_string())) {
        at(&mut found, hit, "shell");
        return found;
    }
    found.looked.push(note);
    found
}

pub fn child_env(path: Option<&str>, base: &Env, extra: &[(&str, &str)]) -> Env {
    let mut env: Env = base.iter().filter(|(k, _)| !k.starts_with("CLAUDE") || KEEP_ENV.contains(&k.as_str())).map(|(k, v)| (k.clone(), v.clone())).collect();
    let (dirs, _) = shell_path(base, false);
    let mut parts: Vec<String> = path.and_then(|p| Path::new(p).parent()).map(|p| p.to_string_lossy().into_owned()).into_iter().collect();
    parts.extend(dirs);
    parts.extend(PROGRAMS.iter().flat_map(|p| folders(p, base)).filter(|p| p.is_dir()).map(|p| p.to_string_lossy().into_owned()));
    parts.extend(var(base, "PATH").split(SEP).map(str::to_string));
    let mut seen: Vec<String> = Vec::new();
    for part in parts {
        if !part.is_empty() && !seen.contains(&part) {
            seen.push(part);
        }
    }
    env.insert("PATH".into(), seen.join(&SEP.to_string()));
    for (name, value) in extra {
        env.insert(name.to_string(), value.to_string());
    }
    env
}

fn stamp(path: &str) -> Stamp {
    let facts = std::fs::metadata(path).ok();
    (path.to_string(), facts.as_ref().and_then(|m| m.modified().ok()), facts.map_or(0, |m| m.len()))
}

fn last_line(text: &str) -> String {
    text.lines().map(str::trim).rfind(|l| !l.is_empty() && !l.contains("use -[v]S to pass options")).unwrap_or_default().chars().take(300).collect()
}

fn version_in(text: &str) -> Option<String> {
    let mut words = text.split_whitespace();
    let first = words.clone().next();
    words.find(|w| w.chars().any(|c| c.is_ascii_digit())).or(first).map(str::to_string)
}

fn probe(path: &str, env: &Env) -> Checked {
    let broken = |error: String| Checked { state: "broken", version: None, error, at: Instant::now() };
    let words = match start_words(&[path.to_string(), "--version".into()], env) {
        Ok(words) => words,
        Err(e) => return broken(e),
    };
    match process::run(&words, env, CHECK_WAIT) {
        Ok(said) if said.code == Some(0) => Checked { state: "runs", version: version_in(&said.out), error: String::new(), at: Instant::now() },
        Ok(said) => {
            let line = [last_line(&said.err), last_line(&said.out)].into_iter().find(|l| !l.is_empty());
            broken(line.unwrap_or_else(|| said.code.map_or("it was ended by a signal".into(), |c| format!("it ended with code {c}"))))
        }
        Err(e) if e.is_empty() => broken(format!("it gave no answer to --version in {} seconds", CHECK_WAIT.as_secs())),
        Err(e) => broken(e),
    }
}

pub fn located(program: &'static Program, fresh: bool) -> Found {
    let env = config::env();
    let mut found = find(program, &env, fresh);
    let Some(path) = found.path.clone() else { return found };
    let key = stamp(&path);
    let kept = checked().lock().unwrap_or_else(PoisonError::into_inner).get(&key).cloned();
    let answer = match kept.filter(|k| !fresh && (k.state == "runs" || k.at.elapsed() < RETRY)) {
        Some(kept) => kept,
        None => {
            let made = probe(&path, &child_env(Some(&path), &env, &[]));
            checked().lock().unwrap_or_else(PoisonError::into_inner).insert(key, made.clone());
            made
        }
    };
    (found.state, found.version, found.error) = (answer.state, answer.version, answer.error);
    found
}

pub fn usable(program: &'static Program) -> Found {
    let found = located(program, false);
    if found.state == "runs" { found } else { located(program, true) }
}

fn how_said(how: &str) -> &'static str {
    match how {
        "override" => "the development override",
        "path" => "the engine's PATH",
        "folder" => "a known install folder",
        _ => "your shell's PATH",
    }
}

impl Found {
    pub fn sentence(&self) -> String {
        let title = self.program.title;
        let Some(path) = &self.path else {
            return format!("{title} was not found. Looked in: {}. Install it with: {}.", self.looked.join("; "), self.program.install());
        };
        if self.state == "broken" {
            return format!("{title} was found at {path} ({}) but does not start: {}.", how_said(self.how), self.error);
        }
        format!("{title} is at {path} ({}).", how_said(self.how))
    }

    pub fn answer(&self) -> Value {
        json!({ "installed": self.state == "runs", "path": self.path, "version": self.version, "finding": self.state, "how": self.how, "looked": self.looked, "error": self.error, "said": self.sentence() })
    }
}

fn quote(word: &str, fish: bool) -> String {
    if !word.is_empty() && word.chars().all(|c| c.is_ascii_alphanumeric() || "_@%+=:,./-".contains(c)) {
        return word.to_string();
    }
    if fish { format!("'{}'", word.replace('\\', "\\\\").replace('\'', "\\'")) } else { format!("'{}'", word.replace('\'', "'\"'\"'")) }
}

fn plain_name(path: &Path) -> String {
    let name = path.file_name().unwrap_or_default().to_string_lossy().to_lowercase();
    let name = name.strip_suffix("::$data").unwrap_or(&name);
    name.trim_end_matches([' ', '.']).to_string()
}

fn batch_file(path: &str) -> bool {
    let name = plain_name(Path::new(path));
    name.ends_with(".cmd") || name.ends_with(".bat")
}

struct Shims {
    script: Regex,
    exe: Regex,
    sets: Regex,
    prog: Regex,
    value: Regex,
}

fn shims() -> &'static Shims {
    static SHIMS: OnceLock<Shims> = OnceLock::new();
    SHIMS.get_or_init(|| {
        let made = |text: &str| Regex::new(text).expect("a fixed pattern");
        let beside = |ext: &str| format!(r#""%(?:~dp0|dp0%)\\?([^"%\r\n]+?\.{ext})""#);
        let runner = r#"(?:"%_prog%"|(node|bun)(?:\.exe)?|"%(?:~dp0|dp0%)\\?(node|bun)\.exe")"#;
        Shims {
            script: made(&format!(r"(?im)(?:^|&)[ \t]*@?{runner}[ \t]+{}[ \t]+%\*[ \t\r]*$", beside("(?:js|cjs|mjs)"))),
            exe: made(&format!(r"(?im)(?:^|&)[ \t]*@?{}[ \t]+%\*[ \t\r]*$", beside("exe"))),
            sets: made(r#"(?i)\bset[ \t]+"?([A-Za-z_]\w*)="#),
            prog: made(r#"(?i)\bset[ \t]+"?_prog=([^"\r\n]*)"#),
            value: made(r"(?i)^(?:%(?:~dp0|dp0%)\\?)?(node|bun)(?:\.exe)?$"),
        }
    })
}

fn runner_of(text: &str, named: &[String]) -> Option<String> {
    let mut stems: Vec<String> = named.iter().filter(|w| !w.is_empty()).map(|w| w.to_lowercase()).collect();
    if named.iter().any(String::is_empty) {
        for hit in shims().prog.captures_iter(text) {
            stems.push(shims().value.captures(hit[1].trim())?[1].to_lowercase());
        }
    }
    stems.sort();
    stems.dedup();
    if stems.len() == 1 { stems.pop() } else { None }
}

fn shim_target(shim: &str, env: &Env) -> Option<Vec<String>> {
    let folder = Path::new(shim).parent()?;
    let raw = std::fs::read(shim).ok()?;
    let text = String::from_utf8_lossy(&raw[..raw.len().min(65_536)]).into_owned();
    if shims().sets.captures_iter(&text).any(|hit| !["dp0", "_prog", "pathext", "node_path"].contains(&hit[1].to_lowercase().as_str())) {
        return None;
    }
    let beside = |rel: &str| rel.replace('\\', "/").split('/').filter(|p| !p.is_empty()).fold(folder.to_path_buf(), |at, part| at.join(part));
    let mut named = Vec::new();
    let mut scripts = Vec::new();
    for hit in shims().script.captures_iter(&text) {
        named.push(hit.get(1).or(hit.get(2)).map(|m| m.as_str().to_string()).unwrap_or_default());
        scripts.push(beside(&hit[3]));
    }
    let scripts = unique(scripts);
    let exes = unique(shims().exe.captures_iter(&text).map(|hit| beside(&hit[1])).collect());
    match (scripts.as_slice(), exes.as_slice()) {
        ([script], []) if script.is_file() => {
            let runner = runner_of(&text, &named)?;
            let own = folder.join(format!("{runner}.exe"));
            let found = if own.is_file() { own.to_string_lossy().into_owned() } else { which(&runner, var(env, "PATH"))? };
            Some(vec![found, script.to_string_lossy().into_owned()])
        }
        ([], [exe]) if exe.is_file() && !["node.exe", "bun.exe"].contains(&plain_name(exe).as_str()) => Some(vec![exe.to_string_lossy().into_owned()]),
        _ => None,
    }
}

fn spaced(word: &str) -> bool {
    word.contains([' ', '\t'])
}

fn cmd_safe(words: &[String]) -> Result<(), String> {
    for (at, word) in words.iter().enumerate() {
        if word.chars().any(|c| "&|<>^()!%\"".contains(c) || c < ' ' || c == '\x7f') {
            let what = if at == 0 { "The path of this program" } else { "A word for this program" };
            return Err(format!("{what} has one of & | < > ^ ( ) ! % \" or a control character. {REFUSAL}"));
        }
    }
    if spaced(&words[0]) && (words[0].contains('@') || words[1..].iter().any(|w| w.is_empty() || spaced(w))) {
        return Err(format!("The path of this program has a space, and the command interpreter would drop its quotes when an @ is in it or another word has a space or is empty. {REFUSAL}"));
    }
    Ok(())
}

#[cfg(windows)]
fn short_name(path: &str) -> String {
    use windows_sys::Win32::Storage::FileSystem::GetShortPathNameW;
    let wide: Vec<u16> = path.encode_utf16().chain([0]).collect();
    let mut buffer = vec![0u16; 32_768];
    let n = unsafe { GetShortPathNameW(wide.as_ptr(), buffer.as_mut_ptr(), buffer.len() as u32) } as usize;
    if n == 0 || n >= buffer.len() {
        return path.to_string();
    }
    let made = String::from_utf16_lossy(&buffer[..n]);
    if spaced(&made) { path.to_string() } else { made }
}

#[cfg(not(windows))]
fn short_name(path: &str) -> String {
    path.to_string()
}

pub fn start_words(words: &[String], env: &Env) -> Result<Vec<String>, String> {
    if !cfg!(windows) {
        let shell = login_shell(env);
        let fish = file_name(&shell) == "fish";
        let line = words.iter().map(|w| quote(w, fish)).collect::<Vec<_>>().join(" ");
        return Ok(vec![shell, "-l".into(), "-c".into(), format!("exec {line}")]);
    }
    if !batch_file(&words[0]) {
        return Ok(words.to_vec());
    }
    if let Some(direct) = shim_target(&words[0], env).filter(|d| !batch_file(&d[0])) {
        return Ok(direct.into_iter().chain(words[1..].iter().cloned()).collect());
    }
    let mut words = words.to_vec();
    if let Err(refused) = cmd_safe(&words) {
        let shorter: Vec<String> = words.iter().map(|w| if spaced(w) { short_name(w) } else { w.clone() }).collect();
        if shorter == words {
            return Err(refused);
        }
        cmd_safe(&shorter)?;
        words = shorter;
    }
    let comspec = var(env, "COMSPEC");
    Ok([if comspec.is_empty() { "cmd.exe".to_string() } else { comspec.to_string() }, "/c".into()].into_iter().chain(words).collect())
}
