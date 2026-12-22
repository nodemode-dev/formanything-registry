const ENGINE: &str = if cfg!(windows) { "formstarter.exe" } else { "formstarter" };

pub fn name() -> &'static str {
    ENGINE
}
