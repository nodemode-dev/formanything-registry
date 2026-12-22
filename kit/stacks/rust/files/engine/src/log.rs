use std::fs::{self, File, OpenOptions};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::{Mutex, OnceLock, PoisonError};
use std::time::{SystemTime, UNIX_EPOCH};

use regex::Regex;

const NAME: &str = "formstarter-engine.log";
const BYTES: u64 = 1_048_576;
const KEEP: usize = 3;

struct Log {
    path: PathBuf,
    file: Option<File>,
    size: u64,
    limit: u64,
}

static LOG: Mutex<Option<Log>> = Mutex::new(None);

pub fn now() -> f64 {
    SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs_f64()).unwrap_or(0.0)
}

pub fn civil(seconds: i64) -> (i64, u32, u32, u32, u32, u32) {
    let days = seconds.div_euclid(86_400);
    let rest = seconds.rem_euclid(86_400) as u32;
    let z = days + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z.rem_euclid(146_097);
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let day = (doy - (153 * mp + 2) / 5 + 1) as u32;
    let month = if mp < 10 { mp + 3 } else { mp - 9 } as u32;
    let year = yoe + era * 400 + i64::from(month <= 2);
    (year, month, day, rest / 3600, rest % 3600 / 60, rest % 60)
}

pub fn path_in(data: &Path) -> PathBuf {
    data.join("Logs").join(NAME)
}

pub fn start(data: &Path) {
    let path = path_in(data);
    let _ = fs::create_dir_all(data.join("Logs"));
    let limit = std::env::var("FORMSTARTER_LOG_BYTES").ok().and_then(|v| v.parse().ok()).unwrap_or(BYTES).max(1024);
    let file = OpenOptions::new().create(true).append(true).open(&path).ok();
    let size = file.as_ref().and_then(|f| f.metadata().ok()).map_or(0, |m| m.len());
    *LOG.lock().unwrap_or_else(PoisonError::into_inner) = Some(Log { path, file, size, limit });
    info(&format!("engine started, pid {}, data folder {}", std::process::id(), data.display()));
}

pub fn stop() {
    *LOG.lock().unwrap_or_else(PoisonError::into_inner) = None;
}

fn hidden(text: &str) -> String {
    static SECRET: OnceLock<Regex> = OnceLock::new();
    SECRET.get_or_init(|| Regex::new(r#"(token=)[^&\s"']+"#).expect("a fixed pattern")).replace_all(text, "${1}[hidden]").into_owned()
}

fn turn(log: &mut Log) {
    log.file = None;
    let numbered = |n: usize| log.path.with_file_name(format!("{NAME}.{n}"));
    for n in (1..KEEP).rev() {
        let _ = fs::rename(numbered(n), numbered(n + 1));
    }
    let _ = fs::rename(&log.path, numbered(1));
    log.file = OpenOptions::new().create(true).append(true).open(&log.path).ok();
    log.size = 0;
}

fn write(level: &str, text: &str) {
    let mut held = LOG.lock().unwrap_or_else(PoisonError::into_inner);
    let Some(log) = held.as_mut() else { return };
    let (y, mo, d, h, mi, s) = civil(now() as i64);
    let line = format!("{y:04}-{mo:02}-{d:02}T{h:02}:{mi:02}:{s:02}Z {level} {}\n", hidden(text).replace(['\n', '\r'], " "));
    if log.size + line.len() as u64 > log.limit {
        turn(log);
    }
    if let Some(file) = log.file.as_mut() {
        if file.write_all(line.as_bytes()).is_ok() {
            log.size += line.len() as u64;
        }
    }
}

pub fn info(text: &str) {
    if !matches!(crate::config::var("FORMSTARTER_LOG_LEVEL").to_ascii_uppercase().as_str(), "WARNING" | "ERROR") {
        write("INFO", text);
    }
}

pub fn warn(text: &str) {
    write("WARNING", text);
}
