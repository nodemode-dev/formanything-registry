use std::io::Read;
use std::process::{Child, Command, Stdio};
use std::thread;
use std::time::{Duration, Instant};

use crate::config::Env;

const STEP: Duration = Duration::from_millis(50);
const END_WAIT: Duration = Duration::from_secs(5);

pub struct Said {
    pub code: Option<i32>,
    pub out: String,
    pub err: String,
}

pub fn quiet(command: &mut Command) -> &mut Command {
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        command.creation_flags(0x0800_0000);
    }
    #[cfg(unix)]
    {
        use std::os::unix::process::CommandExt;
        command.process_group(0);
    }
    command
}

pub fn end_group(child: &mut Child) {
    #[cfg(unix)]
    unsafe {
        libc::killpg(child.id() as i32, libc::SIGKILL);
    }
    let _ = child.kill();
    let _ = child.wait();
}

fn reader(pipe: Option<impl Read + Send + 'static>) -> std::sync::mpsc::Receiver<Vec<u8>> {
    let (tx, rx) = std::sync::mpsc::channel();
    thread::spawn(move || {
        let mut kept = Vec::new();
        if let Some(mut pipe) = pipe {
            let mut chunk = [0u8; 8192];
            while let Ok(n) = pipe.read(&mut chunk) {
                if n == 0 {
                    break;
                }
                if kept.len() < 4 * 1024 * 1024 {
                    kept.extend_from_slice(&chunk[..n]);
                }
            }
        }
        let _ = tx.send(kept);
    });
    rx
}

pub fn run(argv: &[String], env: &Env, timeout: Duration) -> Result<Said, String> {
    let mut command = Command::new(&argv[0]);
    command.args(&argv[1..]).env_clear().envs(env).stdin(Stdio::null()).stdout(Stdio::piped()).stderr(Stdio::piped());
    let mut child = quiet(&mut command).spawn().map_err(|e| e.to_string())?;
    let (out, err) = (reader(child.stdout.take()), reader(child.stderr.take()));
    let limit = Instant::now() + timeout;
    let status = loop {
        match child.try_wait() {
            Ok(Some(status)) => break status,
            Ok(None) if Instant::now() < limit => thread::sleep(STEP),
            Ok(None) => {
                end_group(&mut child);
                return Err(String::new());
            }
            Err(e) => return Err(e.to_string()),
        }
    };
    let text = |rx: std::sync::mpsc::Receiver<Vec<u8>>| String::from_utf8_lossy(&rx.recv_timeout(Duration::from_secs(2)).unwrap_or_default()).into_owned();
    Ok(Said { code: status.code(), out: text(out), err: text(err) })
}

#[cfg(unix)]
pub fn alive(pid: u32) -> bool {
    if pid == 0 || pid > i32::MAX as u32 {
        return false;
    }
    if unsafe { libc::kill(pid as i32, 0) } != 0 && std::io::Error::last_os_error().raw_os_error() != Some(libc::EPERM) {
        return false;
    }
    match std::fs::read_to_string(format!("/proc/{pid}/stat")) {
        Ok(stat) => stat.rsplit(')').next().and_then(|rest| rest.split_whitespace().next()) != Some("Z"),
        Err(_) => true,
    }
}

#[cfg(target_os = "linux")]
pub fn born(pid: u32) -> f64 {
    let ticks = || -> Option<f64> {
        let stat = std::fs::read_to_string(format!("/proc/{pid}/stat")).ok()?;
        let start: f64 = stat.rsplit(')').next()?.split_whitespace().nth(19)?.parse().ok()?;
        let boot: f64 = std::fs::read_to_string("/proc/stat").ok()?.lines().find_map(|l| l.strip_prefix("btime "))?.trim().parse().ok()?;
        Some(boot + start / unsafe { libc::sysconf(libc::_SC_CLK_TCK) } as f64)
    };
    ticks().unwrap_or(0.0)
}

#[cfg(all(unix, not(target_os = "linux")))]
pub fn born(pid: u32) -> f64 {
    let argv = ["/bin/ps", "-o", "etime=", "-p", &pid.to_string()].map(String::from);
    let Ok(said) = run(&argv, &crate::config::env(), END_WAIT) else { return 0.0 };
    let text = said.out.trim().to_string();
    let (days, clock) = text.split_once('-').unwrap_or(("0", &text));
    let parts: Option<Vec<f64>> = clock.split(':').map(|p| p.parse().ok()).collect();
    match (days.parse::<f64>(), parts) {
        (Ok(days), Some(parts)) if (2..=3).contains(&parts.len()) => crate::log::now() - parts.iter().fold(0.0, |sum, p| sum * 60.0 + p) - days * 86_400.0,
        _ => 0.0,
    }
}

#[cfg(windows)]
mod win {
    use windows_sys::Win32::Foundation::{CloseHandle, GetLastError, ERROR_ACCESS_DENIED, FILETIME, HANDLE, WAIT_TIMEOUT};
    use windows_sys::Win32::System::Threading::{GetProcessTimes, OpenProcess, WaitForSingleObject, INFINITE, PROCESS_QUERY_LIMITED_INFORMATION, PROCESS_SYNCHRONIZE};

    pub struct Held(HANDLE);

    impl Drop for Held {
        fn drop(&mut self) {
            unsafe { CloseHandle(self.0) };
        }
    }

    pub fn open(pid: u32, access: u32) -> Result<Held, bool> {
        let handle = unsafe { OpenProcess(access, 0, pid) };
        if handle.is_null() {
            return Err(unsafe { GetLastError() } == ERROR_ACCESS_DENIED);
        }
        Ok(Held(handle))
    }

    pub fn alive(pid: u32) -> bool {
        match open(pid, PROCESS_SYNCHRONIZE) {
            Ok(held) => unsafe { WaitForSingleObject(held.0, 0) == WAIT_TIMEOUT },
            Err(denied) => denied,
        }
    }

    pub fn wait(pid: u32) {
        if let Ok(held) = open(pid, PROCESS_SYNCHRONIZE) {
            unsafe { WaitForSingleObject(held.0, INFINITE) };
        }
    }

    pub fn born(pid: u32) -> f64 {
        let Ok(held) = open(pid, PROCESS_QUERY_LIMITED_INFORMATION) else { return 0.0 };
        let mut times = [FILETIME { dwLowDateTime: 0, dwHighDateTime: 0 }; 4];
        let [made, ended, kernel, user] = &mut times;
        if unsafe { GetProcessTimes(held.0, made, ended, kernel, user) } == 0 {
            return 0.0;
        }
        let raw = (u64::from(made.dwHighDateTime) << 32) | u64::from(made.dwLowDateTime);
        raw.saturating_sub(116_444_736_000_000_000) as f64 / 10_000_000.0
    }
}

#[cfg(windows)]
pub fn alive(pid: u32) -> bool {
    pid != 0 && win::alive(pid)
}

#[cfg(windows)]
pub fn born(pid: u32) -> f64 {
    if pid == 0 { 0.0 } else { win::born(pid) }
}

pub fn wait_gone(pid: u32) {
    #[cfg(windows)]
    win::wait(pid);
    while alive(pid) {
        thread::sleep(Duration::from_secs(2));
    }
}

fn gone_within(pid: u32, limit: Duration) -> bool {
    let until = Instant::now() + limit;
    while alive(pid) {
        if Instant::now() >= until {
            return false;
        }
        thread::sleep(STEP);
    }
    true
}

pub fn end(pid: u32) -> bool {
    #[cfg(unix)]
    {
        unsafe { libc::kill(pid as i32, libc::SIGTERM) };
        if gone_within(pid, END_WAIT) {
            return true;
        }
        unsafe { libc::kill(pid as i32, libc::SIGKILL) };
    }
    #[cfg(windows)]
    {
        let argv = ["taskkill", "/PID", &pid.to_string(), "/T", "/F"].map(String::from);
        let _ = run(&argv, &crate::config::env(), END_WAIT * 2);
    }
    gone_within(pid, END_WAIT)
}
