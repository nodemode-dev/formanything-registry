use std::collections::{BTreeMap, HashMap};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::mpsc::{sync_channel, SyncSender};
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};
use std::time::Duration;

use agent_core::link::{self, Door};
use agent_core::{cli, data, APP_ID, VERSION};
use serde_json::{json, Value};
use tauri::ipc::Channel;
use tauri::Manager;

use crate::{engine_start, fail, open_main, packaged};

const ADDRESS: &str = if cfg!(windows) { "http://tauri.localhost" } else { "tauri://localhost" };
const ANSWER_WAIT: Duration = Duration::from_secs(110);

#[derive(Default)]
struct Window {
    calls: Mutex<Option<Channel<Value>>>,
    waiting: Mutex<HashMap<u64, SyncSender<Value>>>,
    next: AtomicU64,
    door: Mutex<Option<Door>>,
}

type Shared = Arc<Window>;

fn held<T>(lock: &Mutex<T>) -> MutexGuard<'_, T> {
    lock.lock().unwrap_or_else(PoisonError::into_inner)
}

fn not_ready() -> Value {
    json!({ "data": { "ok": false, "error": "The FormStarter window is not ready yet. Try again in a moment.", "refused": true }, "failed": true })
}

fn hand_over(window: &Window, mut call: Value) -> Value {
    let id = window.next.fetch_add(1, Ordering::SeqCst);
    let (tx, rx) = sync_channel(1);
    held(&window.waiting).insert(id, tx);
    call["id"] = json!(id);
    let sent = held(&window.calls).as_ref().is_some_and(|calls| calls.send(call).is_ok());
    let reply = if sent { rx.recv_timeout(ANSWER_WAIT).ok() } else { None };
    held(&window.waiting).remove(&id);
    reply.unwrap_or_else(not_ready)
}

#[tauri::command(async)]
fn read_file(name: String) -> Result<Option<String>, String> {
    data::read(&engine_start::data_folder(), &name)
}

#[tauri::command(async)]
fn write_files(files: BTreeMap<String, String>) -> Result<(), String> {
    data::write(&engine_start::data_folder(), &files)
}

#[tauri::command]
fn place() -> Value {
    let platform = match std::env::consts::OS {
        "macos" => "darwin",
        "windows" => "win32",
        other => other,
    };
    let given = engine_start::chosen_folder().is_some() || std::env::var_os("FORMSTARTER_DATA_DIR").is_some();
    json!({ "version": VERSION, "platform": platform, "dataDir": engine_start::data_folder().to_string_lossy(), "dataDirSource": if given { "override" } else { "default" } })
}

#[tauri::command]
fn listen(window: tauri::State<'_, Shared>, calls: Channel<Value>) {
    *held(&window.calls) = Some(calls);
}

#[tauri::command]
fn answer(window: tauri::State<'_, Shared>, id: u64, reply: Value) {
    if let Some(tx) = held(&window.waiting).remove(&id) {
        let _ = tx.try_send(reply);
    }
}

fn secret(name: &str) -> Result<keyring::Entry, String> {
    keyring::Entry::new(APP_ID, name).map_err(no_store)
}

fn no_store(_: keyring::Error) -> String {
    "this computer's password store gave no answer; unlock it, then try again".into()
}

#[tauri::command(async)]
fn secret_read(name: String) -> Result<Option<String>, String> {
    match secret(&name)?.get_password() {
        Ok(value) => Ok(Some(value)),
        Err(keyring::Error::NoEntry) => Ok(None),
        Err(e) => Err(no_store(e)),
    }
}

#[tauri::command(async)]
fn secret_write(name: String, value: String) -> Result<(), String> {
    let entry = secret(&name)?;
    entry.set_password(&value).map_err(no_store)?;
    if entry.get_password().map_err(no_store)? == value { Ok(()) } else { Err("this computer's password store did not keep the key".into()) }
}

#[tauri::command(async)]
fn secret_remove(name: String) -> Result<(), String> {
    match secret(&name)?.delete_credential() {
        Ok(()) | Err(keyring::Error::NoEntry) => Ok(()),
        Err(e) => Err(no_store(e)),
    }
}

pub fn manage(builder: tauri::Builder<tauri::Wry>) -> tauri::Builder<tauri::Wry> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if cli::wanted(&args) {
        std::process::exit(cli::main(&args));
    }
    let commands = tauri::plugin::Builder::<tauri::Wry>::new("engine")
        .invoke_handler(tauri::generate_handler![read_file, write_files, place, listen, answer, secret_read, secret_write, secret_remove])
        .build();
    builder.manage(Shared::default()).plugin(commands)
}

pub fn start(handle: &tauri::AppHandle, _args: &[String]) {
    let folder = engine_start::data_folder();
    if let Err(e) = std::fs::create_dir_all(&folder) {
        return fail(handle, &format!("FormStarter cannot write its data folder {} ({e}). Make the folder writable, or start {} with --user-data-dir naming a folder you can write.", folder.display(), packaged::name()));
    }
    let window = Arc::clone(&handle.state::<Shared>());
    let calls = Arc::clone(&window);
    match link::open(&folder, move |call| hand_over(&calls, call)) {
        Ok(door) => *held(&window.door) = Some(door),
        Err(e) => eprintln!("formstarter: outside agents cannot reach the window: {e}"),
    }
    open_main(handle, ADDRESS.into(), None);
}

pub fn stop(handle: &tauri::AppHandle) {
    held(&handle.state::<Shared>().door).take();
}
