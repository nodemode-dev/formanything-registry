use std::path::PathBuf;

const ENGINE: &str = if cfg!(windows) { "formstarter-engine.exe" } else { "formstarter-engine" };

pub fn engine_folder() -> Option<PathBuf> {
    let exe = std::env::current_exe().ok()?;
    let beside = exe.parent()?.join(ENGINE);
    beside.is_file().then_some(beside)
}

#[cfg(not(debug_assertions))]
pub fn dev_backend() -> Option<(PathBuf, PathBuf)> {
    None
}

#[cfg(debug_assertions)]
pub fn dev_backend() -> Option<(PathBuf, PathBuf)> {
    let exe = std::env::current_exe().ok()?;
    let mut dir = exe.parent()?.to_path_buf();
    for _ in 0..6 {
        let program = dir.join("engine").join("bin").join(ENGINE);
        if program.is_file() {
            return Some((program, PathBuf::from("--port=0")));
        }
        dir = dir.parent()?.to_path_buf();
    }
    None
}
