use std::path::Path;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex, PoisonError};
use std::time::Duration;

use engine_core::config::{apply_switches, Asset, Config, Pages};
use engine_core::server::{self, Engine};
use tauri::Manager;

use crate::{engine_start, fail, open_main, packaged};

const START_LIMIT: u64 = 90;

struct Running(Mutex<Option<Engine>>);

pub fn manage(builder: tauri::Builder<tauri::Wry>) -> tauri::Builder<tauri::Wry> {
    builder.manage(Running(Mutex::new(None)))
}

fn pages(handle: &tauri::AppHandle) -> Pages {
    let window = handle.asset_resolver();
    Arc::new(move |path| window.get(path.to_string()).map(|found| Asset { bytes: found.bytes, mime: found.mime_type }))
}

pub fn start(handle: &tauri::AppHandle, args: &[String]) {
    apply_switches(args.get(1..).unwrap_or_default());
    let mut config = Config::read();
    config.data = engine_start::data_folder();
    config.port = 0;
    config.desktop = true;
    config.key_on_stdout = true;
    config.shell = 0;
    config.pages = Some(pages(handle));
    if let Some(folder) = packaged::engine_folder().as_deref().and_then(Path::parent) {
        config.packs = folder.join("skills");
    }
    engine_start::mark_log();
    let decided = Arc::new(AtomicBool::new(false));
    {
        let (decided, handle) = (Arc::clone(&decided), handle.clone());
        std::thread::spawn(move || {
            std::thread::sleep(Duration::from_secs(START_LIMIT));
            if !decided.swap(true, Ordering::SeqCst) {
                failed(&handle, &format!("The FormStarter engine gave no answer within {START_LIMIT} seconds. Close any other FormStarter and start it again; if this happens each time, reinstall it."));
            }
        });
    }
    let handle = handle.clone();
    std::thread::spawn(move || {
        let started = server::start(config);
        if decided.swap(true, Ordering::SeqCst) {
            if let Ok(late) = started {
                late.end();
            }
            return;
        }
        match started {
            Ok(engine) => {
                let (address, key) = (engine.address(), engine.key.clone());
                *handle.state::<Running>().0.lock().unwrap_or_else(PoisonError::into_inner) = Some(engine);
                let window = handle.clone();
                if handle.run_on_main_thread(move || open_main(&window, address, Some(key))).is_err() {
                    failed(&handle, "The FormStarter window could not be opened. Please relaunch the app.");
                }
            }
            Err(refused) => {
                engine_start::heard(&refused.said);
                fail(&handle, &refused.said);
            }
        }
    });
}

fn failed(handle: &tauri::AppHandle, sentence: &str) {
    let text = engine_start::message(sentence);
    eprintln!("formstarter: {text}");
    fail(handle, &text);
}

pub fn stop(handle: &tauri::AppHandle) {
    let engine = handle.state::<Running>().0.lock().unwrap_or_else(PoisonError::into_inner).take();
    if let Some(engine) = engine {
        engine.end();
    }
}
