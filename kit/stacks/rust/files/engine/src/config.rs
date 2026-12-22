use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::Arc;

use sha2::{Digest, Sha256};

use crate::{APP_NAME, ENGINE_PORT, PREVIEW_PORT, WINDOW_PORT};

pub type Env = BTreeMap<String, String>;

pub struct Asset {
    pub bytes: Vec<u8>,
    pub mime: String,
}

pub type Pages = Arc<dyn Fn(&str) -> Option<Asset> + Send + Sync>;

#[derive(Clone)]
pub struct Config {
    pub data: PathBuf,
    pub source: &'static str,
    pub host: String,
    pub port: u16,
    pub desktop: bool,
    pub pages: Option<Pages>,
    pub packs: PathBuf,
    pub key_on_stdout: bool,
    pub claim: String,
    pub shell: u32,
    pub cors: Vec<String>,
    pub source_tree: Option<PathBuf>,
}

pub fn env() -> Env {
    std::env::vars_os()
        .filter_map(|(k, v)| Some((k.into_string().ok()?, v.into_string().ok()?)))
        .map(|(k, v)| if cfg!(windows) { (k.to_ascii_uppercase(), v) } else { (k, v) })
        .collect()
}

pub fn var(name: &str) -> String {
    std::env::var(name).unwrap_or_default().trim().to_string()
}

pub fn home() -> PathBuf {
    let name = if cfg!(windows) { "USERPROFILE" } else { "HOME" };
    std::env::var_os(name).map(PathBuf::from).unwrap_or_else(|| PathBuf::from("."))
}

pub fn expand(path: &str) -> PathBuf {
    match path.strip_prefix("~/") {
        Some(rest) => home().join(rest),
        None if path == "~" => home(),
        None => PathBuf::from(path),
    }
}

fn source_tree() -> Option<PathBuf> {
    let exe = std::env::current_exe().ok()?;
    exe.ancestors().skip(1).take(6).find(|dir| dir.join("engine").join("Cargo.toml").is_file() && dir.join("skills").is_dir()).map(Path::to_path_buf)
}

fn portable() -> Option<PathBuf> {
    let exe = std::env::current_exe().ok()?;
    let own = exe.parent()?.to_path_buf();
    let marked = |dir: &Path| ["portable", "portable.txt"].iter().any(|name| dir.join(name).is_file());
    let near: Vec<PathBuf> = own.ancestors().take(3).map(Path::to_path_buf).collect();
    if let Some(dir) = near.iter().find(|dir| marked(dir)) {
        return Some(dir.join("FormStarterData"));
    }
    (var("FORMSTARTER_PORTABLE") == "1").then(|| own.join("FormStarterData"))
}

fn platform_data() -> PathBuf {
    if cfg!(target_os = "macos") {
        return home().join("Library").join("Application Support").join(APP_NAME);
    }
    if cfg!(windows) {
        let roaming = var("APPDATA");
        let base = if roaming.is_empty() { home().join("AppData").join("Roaming") } else { PathBuf::from(roaming) };
        return base.join(APP_NAME);
    }
    let base = PathBuf::from(var("XDG_DATA_HOME"));
    let base = if base.is_absolute() { base } else { home().join(".local").join("share") };
    base.join(APP_NAME)
}

fn packs(tree: Option<&Path>) -> PathBuf {
    if let Some(tree) = tree {
        return tree.join("skills");
    }
    let beside = std::env::current_exe().ok().and_then(|exe| exe.parent().map(Path::to_path_buf)).unwrap_or_default();
    beside.join("skills")
}

pub fn apply_switches(args: &[String]) {
    let valued = [("--user-data-dir", "FORMSTARTER_DATA_DIR"), ("--port", "FORMSTARTER_PORT"), ("--log-level", "FORMSTARTER_LOG_LEVEL")];
    let mut words = args.iter();
    while let Some(word) = words.next() {
        if word == "--portable" {
            std::env::set_var("FORMSTARTER_PORTABLE", "1");
            continue;
        }
        let (name, inline) = word.split_once('=').map_or((word.as_str(), None), |(n, v)| (n, Some(v.to_string())));
        if let Some((_, target)) = valued.iter().find(|(flag, _)| *flag == name) {
            let value = inline.or_else(|| words.next().cloned()).unwrap_or_default();
            if !value.is_empty() {
                std::env::set_var(target, value);
            }
        }
    }
}

impl Config {
    pub fn read() -> Config {
        let given = var("FORMSTARTER_DATA_DIR");
        let (data, source) = if !given.is_empty() {
            (expand(&given), "override")
        } else if let Some(dir) = portable() {
            (dir, "portable")
        } else {
            (platform_data(), "default")
        };
        let tree = source_tree();
        let dist = var("FORMSTARTER_DIST");
        let folder = if dist.is_empty() { tree.as_ref().map(|t| t.join("frontend").join("dist")) } else { Some(expand(&dist)) };
        let cors = var("FORMSTARTER_CORS_ORIGINS");
        let host = var("FORMSTARTER_HOST");
        let claim = var("FORMSTARTER_WINDOW_CLAIM");
        std::env::remove_var("FORMSTARTER_WINDOW_CLAIM");
        Config {
            data,
            source,
            host: if host.is_empty() { "127.0.0.1".into() } else { host },
            port: var("FORMSTARTER_PORT").parse().unwrap_or(0),
            desktop: var("FORMSTARTER_DESKTOP") == "1",
            pages: folder.filter(|f| f.join("index.html").is_file()).map(crate::files::folder_pages),
            packs: packs(tree.as_deref()),
            key_on_stdout: var("FORMSTARTER_WINDOW_KEY_STDOUT") == "1",
            claim,
            shell: var("FORMSTARTER_SHELL_PID").parse().unwrap_or(0),
            cors: if cors.is_empty() { Vec::new() } else { cors.split(',').map(|o| o.trim().to_string()).filter(|o| !o.is_empty()).collect() },
            source_tree: tree,
        }
    }

    pub fn ready(&self) -> std::io::Result<()> {
        std::fs::create_dir_all(&self.data)
    }

    pub fn mark(&self) -> String {
        let real = std::fs::canonicalize(&self.data).unwrap_or_else(|_| self.data.clone());
        let hash = Sha256::digest(real.to_string_lossy().as_bytes());
        hash.iter().take(8).map(|b| format!("{b:02x}")).collect()
    }

    pub fn origins(&self) -> Vec<String> {
        let mut out = if self.cors.is_empty() { local(WINDOW_PORT) } else { self.cors.clone() };
        out.extend(local(PREVIEW_PORT));
        out.extend([format!("http://127.0.0.1:{ENGINE_PORT}"), "tauri://localhost".into(), "http://tauri.localhost".into()]);
        out
    }

    pub fn cross_origins(&self) -> Vec<String> {
        if self.cors.is_empty() { local(WINDOW_PORT) } else { self.cors.clone() }
    }
}

fn local(port: u16) -> Vec<String> {
    vec![format!("http://localhost:{port}"), format!("http://127.0.0.1:{port}")]
}
