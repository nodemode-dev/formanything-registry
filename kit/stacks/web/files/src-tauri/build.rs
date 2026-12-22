const APP_COMMANDS: &[&str] = &["app_ready", "set_window_title", "desktop_entry_status", "desktop_entry_set", "ui_scale_get", "ui_scale_set", "titlebar_get", "titlebar_set", "window_store_set"];
const ENGINE_COMMANDS: &[&str] = &["read_file", "write_files", "place", "listen", "answer", "secret_read", "secret_write", "secret_remove"];

fn main() {
    println!("cargo:rerun-if-changed=../frontend/src/engine/catalogue.json");
    tauri_build::try_build(
        tauri_build::Attributes::new()
            .app_manifest(tauri_build::AppManifest::new().commands(APP_COMMANDS))
            .plugin("engine", tauri_build::InlinedPlugin::new().commands(ENGINE_COMMANDS)),
    )
    .expect("failed to run the Tauri build step");
}
