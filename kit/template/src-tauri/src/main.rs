#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use tauri::{Manager, RunEvent, WebviewUrl, WebviewWindowBuilder, WindowEvent};
use tauri_plugin_dialog::DialogExt;

#[cfg(target_os = "linux")]
mod desktop_entry;
mod engine;
mod engine_start;
mod packaged;
mod reveal;
#[cfg(target_os = "linux")]
mod system_wayland;
mod titlebar;
mod traffic_lights;
mod ui_scale;
#[cfg(windows)]
mod win_job;
mod window_state;
mod window_store;

const FALLBACK_SIZE: (f64, f64) = (1200.0, 800.0);
const MIN_SIZE: (f64, f64) = (720.0, 480.0);
const SCREEN_FRACTION: f64 = 0.8;
#[cfg(target_os = "linux")]
const DESKTOP: desktop_entry::Spec = desktop_entry::Spec {
    id: "ai.nodemode.formstarter",
    name: "FormStarter",
    comment: "The smallest real Form app: an engine, a window and a list of notes, ready to become a new app.",
    categories: "Utility;",
};

#[cfg(target_os = "linux")]
#[tauri::command]
fn desktop_entry_status(app: tauri::AppHandle, state: tauri::State<'_, desktop_entry::DesktopEntry>) -> desktop_entry::Status {
    desktop_entry::status(&app, &state, &DESKTOP)
}

#[cfg(target_os = "linux")]
#[tauri::command]
fn desktop_entry_set(app: tauri::AppHandle, on: bool) -> Result<desktop_entry::Outcome, String> {
    desktop_entry::set_enabled(&app, &DESKTOP, on)
}

#[cfg(not(target_os = "linux"))]
#[tauri::command]
fn desktop_entry_status() -> serde_json::Value {
    serde_json::json!({ "outcome": "none", "appimage": false, "enabled": false, "path": "" })
}

#[cfg(not(target_os = "linux"))]
#[tauri::command]
fn desktop_entry_set(on: bool) -> serde_json::Value {
    let _ = on;
    serde_json::json!({ "outcome": "none", "appimage": false, "enabled": false, "path": "" })
}

fn renderer_choice(handle: &tauri::AppHandle, choice: window_state::Choice) {
    match choice {
        window_state::Choice::Restart => {
            engine::stop(handle);
            handle.restart();
        }
        window_state::Choice::Quit => handle.exit(0),
    }
}

fn stays_home(target: &tauri::Url, home: &str) -> bool {
    match target.scheme() {
        "data" | "about" => true,
        "tauri" => target.host_str() == Some("localhost") && home == "tauri://localhost",
        _ => target.origin().ascii_serialization() == home,
    }
}

fn fail(handle: &tauri::AppHandle, message: &str) {
    if let Some(splash) = handle.get_webview_window("splash") {
        let _ = splash.hide();
    }
    let dialog = handle.dialog().message(message).title("FormStarter").kind(tauri_plugin_dialog::MessageDialogKind::Error);
    let handle = handle.clone();
    std::thread::spawn(move || {
        dialog.blocking_show();
        engine::stop(&handle);
        handle.exit(1);
    });
}

fn show_main_window(handle: &tauri::AppHandle) {
    if let Some(window) = handle.get_webview_window("main") {
        let _ = window.unminimize();
        let _ = window.show();
        let _ = window.set_focus();
    }
}

#[cfg(windows)]
fn portable_web_view_data() {
    let Ok(exe) = std::env::current_exe() else { return };
    let Some(dir) = exe.parent() else { return };
    if dir.join("portable").is_file() || dir.join("portable.txt").is_file() {
        std::env::set_var("WEBVIEW2_USER_DATA_FOLDER", dir.join("FormStarterData").join("WebView2"));
    }
}

fn single_instance() -> tauri::plugin::TauriPlugin<tauri::Wry> {
    let plugin = tauri_plugin_single_instance::Builder::<tauri::Wry>::new().callback(|app, _args, _cwd| {
        show_main_window(app);
    });
    #[cfg(target_os = "linux")]
    let plugin = {
        let hash = engine_start::data_folder().to_string_lossy().bytes().fold(0xcbf29ce484222325u64, |h, b| (h ^ u64::from(b)).wrapping_mul(0x100000001b3));
        plugin.dbus_id(format!("ai.nodemode.formstarter.d{hash:016x}"))
    };
    plugin.build()
}

fn open_main(handle: &tauri::AppHandle, url: String, key: Option<String>) {
    let place = window_state::load(handle);
    let (width, height) = if place.width > 0.0 {
        (place.width, place.height)
    } else {
        handle
            .primary_monitor()
            .ok()
            .flatten()
            .map(|monitor| {
                let logical = monitor.size().to_logical::<f64>(monitor.scale_factor());
                (logical.width * SCREEN_FRACTION, logical.height * SCREEN_FRACTION)
            })
            .unwrap_or(FALLBACK_SIZE)
    };
    let builder = WebviewWindowBuilder::new(handle, "main", WebviewUrl::External(url.parse().unwrap()))
        .title("FormStarter")
        .visible(reveal::BUILD_VISIBLE)
        .background_color(reveal::BACKGROUND)
        .inner_size(width, height)
        .min_inner_size(MIN_SIZE.0, MIN_SIZE.1)
        .disable_drag_drop_handler()
        .initialization_script(window_store::script(handle, &url))
        .initialization_script(match &key {
            Some(value) => format!("if (window.location.origin === {url:?}) {{ window.__FORMSTARTER_TOKEN = {value:?}; }}"),
            None => String::new(),
        })
        .on_navigation({
            let handle = handle.clone();
            let home = url.clone();
            move |target| match window_state::shell_choice(target) {
                Some(choice) => {
                    renderer_choice(&handle, choice);
                    false
                }
                None => stays_home(target, &home),
            }
        });
    let builder = if place.width > 0.0 { builder.position(place.x, place.y) } else { builder.center() };
    #[cfg(target_os = "macos")]
    let builder = builder.title_bar_style(tauri::TitleBarStyle::Overlay).hidden_title(true);
    #[cfg(not(target_os = "macos"))]
    let builder = builder.decorations(titlebar::decorated(handle)).initialization_script(titlebar::script(handle));
    let builder = builder.on_page_load(|window, payload| {
        ui_scale::apply(window.as_ref());
        if matches!(payload.event(), tauri::webview::PageLoadEvent::Finished) {
            traffic_lights::place(&window.as_ref().window());
        }
    });
    match builder.build() {
        Ok(window) => {
            reveal::conceal(&window);
            traffic_lights::place(&window.as_ref().window());
            window_state::restore(&window, &place);
        }
        Err(_) => fail(handle, "The FormStarter window could not be opened. Please relaunch the app."),
    }
}

fn main() {
    #[cfg(target_os = "linux")]
    system_wayland::use_system_wayland();
    reveal::mark_launch();
    #[cfg(windows)]
    portable_web_view_data();
    let builder = tauri::Builder::default();
    #[cfg(target_os = "macos")]
    let builder = builder.on_web_content_process_terminate(window_state::on_renderer_stopped);
    let builder = builder.plugin(single_instance()).manage(window_state::Memory::default());
    #[cfg(target_os = "linux")]
    let builder = builder.manage(desktop_entry::DesktopEntry::default());
    let app = engine::manage(builder)
        .on_window_event(|window, event| {
            window_state::track(window, event);
            if window.label() == "main"
                && matches!(event, WindowEvent::Resized(_) | WindowEvent::Focused(_) | WindowEvent::ThemeChanged(_) | WindowEvent::ScaleFactorChanged { .. })
            {
                traffic_lights::place(window);
            }
        })
        .invoke_handler(tauri::generate_handler![traffic_lights::set_window_title, reveal::app_ready, desktop_entry_status, desktop_entry_set, ui_scale::ui_scale_get, ui_scale::ui_scale_set, titlebar::titlebar_get, titlebar::titlebar_set, window_store::window_store_set])
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .setup(|app| {
            let handle = app.handle().clone();
            #[cfg(target_os = "linux")]
            desktop_entry::sync(&handle, &DESKTOP);
            reveal::round_splash(&handle);
            engine::start(&handle, &std::env::args().collect::<Vec<_>>());
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building the FormStarter app");

    app.run(|handle, event| {
        if let RunEvent::Exit = event {
            window_state::flush(handle);
            engine::stop(handle);
        }
    });
}
