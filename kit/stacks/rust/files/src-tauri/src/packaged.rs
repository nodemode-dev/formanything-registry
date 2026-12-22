use std::path::PathBuf;

const ENGINE: &str = if cfg!(windows) { "formstarter-engine.exe" } else { "formstarter-engine" };

pub fn engine_folder() -> Option<PathBuf> {
    let exe = std::env::current_exe().ok()?;
    let dir = exe.parent()?;
    [dir.join("../Resources/engine"), dir.join("engine"), dir.join("resources/engine"), dir.join("../lib/FormStarter/engine"), dir.join("../lib/formstarter/engine")]
        .into_iter()
        .map(|folder| folder.join(ENGINE))
        .find(|program| program.is_file())
}
