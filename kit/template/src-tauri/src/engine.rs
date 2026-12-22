use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::Duration;

use tauri::Manager;
use tauri_plugin_shell::process::{CommandChild, CommandEvent};
use tauri_plugin_shell::ShellExt;

use crate::{engine_start, fail, open_main, packaged};

const START_LIMIT: u64 = 90;

struct Backend(Mutex<Option<CommandChild>>);

pub fn manage(builder: tauri::Builder<tauri::Wry>) -> tauri::Builder<tauri::Wry> {
    builder.manage(Backend(Mutex::new(None)))
}

pub fn start(handle: &tauri::AppHandle, args: &[String]) {
    let handle = handle.clone();
    let engine = match (packaged::engine_folder(), packaged::dev_backend()) {
        (Some(program), _) => handle.shell().command(program),
        (None, Some((python, script))) => handle.shell().command(python).args([script]),
        (None, None) => return fail(&handle, "The FormStarter engine is missing. Reinstall the app."),
    };
    let mut engine = engine
        .env("FORMSTARTER_PORT", "0")
        .env("FORMSTARTER_DESKTOP", "1")
        .env("FORMSTARTER_WINDOW_KEY_STDOUT", "1")
        .env("FORMSTARTER_SHELL_PID", std::process::id().to_string());
    if let Some(dir) = engine_start::chosen_folder() {
        engine = engine.env("FORMSTARTER_DATA_DIR", dir);
    }
    if args.iter().any(|a| a == "--portable") {
        engine = engine.env("FORMSTARTER_PORTABLE", "1");
    }
    engine_start::mark_log();
    let (mut rx, child) = match engine.spawn() {
        Ok(pair) => pair,
        Err(reason) => {
            return fail(&handle, &format!("The FormStarter engine could not be started: {reason}. Start FormStarter again; if this happens each time, reinstall it."));
        }
    };
    #[cfg(windows)]
    crate::win_job::hold(child.pid());
    if let Ok(mut slot) = handle.state::<Backend>().0.lock() {
        *slot = Some(child);
    }

    let decided = Arc::new(AtomicBool::new(false));
    {
        let decided = decided.clone();
        let handle = handle.clone();
        std::thread::spawn(move || {
            std::thread::sleep(Duration::from_secs(START_LIMIT));
            if !decided.swap(true, Ordering::SeqCst) {
                failed(&handle, &format!("The FormStarter engine gave no answer within {START_LIMIT} seconds. Close any other FormStarter and start it again; if this happens each time, reinstall it."));
            }
        });
    }
    tauri::async_runtime::spawn(async move {
        let pattern = regex::Regex::new(r"http://127\.0\.0\.1:\d+").unwrap();
        let key_pattern = regex::Regex::new(r"formstarter-window-key: ([A-Za-z0-9_-]{32,})").unwrap();
        let refusal = regex::Regex::new(r"formstarter-start-error: ([^\r\n]+)").unwrap();
        let mut address: Option<String> = None;
        let mut key: Option<String> = None;
        let mut said: Option<String> = None;
        let mut exit: Option<i32> = None;
        while let Some(event) = rx.recv().await {
            let text = match event {
                CommandEvent::Stdout(bytes) | CommandEvent::Stderr(bytes) => String::from_utf8_lossy(&bytes).into_owned(),
                CommandEvent::Terminated(end) => {
                    exit = end.code;
                    break;
                }
                _ => continue,
            };
            if address.is_some() {
                continue;
            }
            engine_start::heard(&text);
            if key.is_none() {
                key = key_pattern.captures(&text).map(|c| c[1].to_string());
            }
            if said.is_none() {
                said = refusal.captures(&text).map(|c| c[1].trim().to_string());
            }
            address = pattern.find(&text).map(|found| found.as_str().to_string());
            if let Some(address) = &address {
                if !decided.swap(true, Ordering::SeqCst) {
                    open_main(&handle, address.clone(), key.clone());
                }
            }
        }
        if decided.swap(true, Ordering::SeqCst) {
            return;
        }
        match (said, exit) {
            (Some(reason), _) => fail(&handle, &reason),
            (None, Some(code)) => failed(&handle, &format!("The FormStarter engine stopped before it was ready (exit code {code}). Start FormStarter again; if this happens each time, reinstall it.")),
            (None, None) => failed(&handle, "The FormStarter engine stopped before it was ready. Start FormStarter again; if this happens each time, reinstall it."),
        }
    });
}

fn failed(handle: &tauri::AppHandle, sentence: &str) {
    let text = engine_start::message(sentence);
    eprintln!("formstarter: {text}");
    fail(handle, &text);
}

pub fn stop(handle: &tauri::AppHandle) {
    let state = handle.state::<Backend>();
    let child = state.0.lock().ok().and_then(|mut slot| slot.take());
    if let Some(child) = child {
        #[cfg(unix)]
        {
            let pid = child.pid().to_string();
            let signal = |sig: &str| {
                std::process::Command::new("kill")
                    .args([sig, pid.as_str()])
                    .stdout(std::process::Stdio::null())
                    .stderr(std::process::Stdio::null())
                    .status()
                    .is_ok_and(|s| s.success())
            };
            if signal("-TERM") {
                for _ in 0..30 {
                    std::thread::sleep(Duration::from_millis(50));
                    if !signal("-0") {
                        return;
                    }
                }
            }
        }
        #[cfg(windows)]
        crate::win_job::end();
        let _ = child.kill();
    }
}
