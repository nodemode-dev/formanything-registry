use std::io::Write;
use std::process::exit;
use std::sync::Arc;

use engine::config::{apply_switches, Config};
use engine::{cli, guard, process, server};

const START_FAILED: &str = "formstarter-start-error: ";

#[cfg(unix)]
fn on_signal(engine: Arc<server::Engine>) {
    use std::sync::atomic::{AtomicBool, Ordering};
    static ASKED: AtomicBool = AtomicBool::new(false);
    extern "C" fn asked(_signal: libc::c_int) {
        ASKED.store(true, Ordering::SeqCst);
    }
    let handler: extern "C" fn(libc::c_int) = asked;
    unsafe {
        libc::signal(libc::SIGTERM, handler as libc::sighandler_t);
        libc::signal(libc::SIGINT, handler as libc::sighandler_t);
        libc::signal(libc::SIGHUP, handler as libc::sighandler_t);
        libc::signal(libc::SIGPIPE, libc::SIG_IGN);
    }
    std::thread::spawn(move || loop {
        if ASKED.load(Ordering::SeqCst) {
            engine.end();
            exit(0);
        }
        std::thread::sleep(std::time::Duration::from_millis(100));
    });
}

#[cfg(not(unix))]
fn on_signal(_engine: Arc<server::Engine>) {}

fn serve(args: &[String]) -> i32 {
    apply_switches(args);
    let config = Config::read();
    let (shell, on_stdout) = (config.shell, config.key_on_stdout);
    let engine = match server::start(config) {
        Ok(engine) => Arc::new(engine),
        Err(refused) => {
            eprintln!("{START_FAILED}{}", refused.said.split_whitespace().collect::<Vec<_>>().join(" "));
            return refused.code;
        }
    };
    on_signal(Arc::clone(&engine));
    let mut said = std::io::stdout();
    if on_stdout {
        let _ = writeln!(said, "{}{}", guard::KEY_LINE, engine.key);
    }
    let _ = writeln!(said, "[formstarter] engine {} on {}", engine::VERSION, engine.address()).and_then(|()| said.flush());
    if shell > 0 {
        let ending = Arc::clone(&engine);
        std::thread::spawn(move || {
            process::wait_gone(shell);
            ending.end();
            exit(0);
        });
    }
    engine.wait();
    engine.end();
    0
}

fn main() {
    let mut args: Vec<String> = std::env::args().skip(1).collect();
    if args.first().is_some_and(|a| a == "--words") {
        args.drain(..args.len().min(2));
    }
    if args.iter().any(|a| a == "--selfcheck") {
        exit(cli::selfcheck());
    }
    let first = args.first().map(String::as_str).unwrap_or_default();
    let words = !first.is_empty() && !first.starts_with('-') || matches!(first, "--help" | "-h" | "--version" | "--mcp");
    exit(if words { cli::main(&args) } else { serve(&args) });
}
