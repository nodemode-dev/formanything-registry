use std::fs;
use std::io::{BufRead, BufReader, Read, Write};
use std::net::{Ipv4Addr, SocketAddr, TcpListener, TcpStream};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::thread;
use std::time::Duration;

use serde_json::{json, Value};

use crate::data::{token, write_private};
use crate::APP_ID;

const FILE: &str = "window.link";
const LINE_MAX: u64 = 1024 * 1024;
const CONNECT_WAIT: Duration = Duration::from_millis(1500);
const HELLO_WAIT: Duration = Duration::from_secs(5);
const ANSWER_WAIT: Duration = Duration::from_secs(120);

pub struct Door {
    path: PathBuf,
}

impl Drop for Door {
    fn drop(&mut self) {
        let _ = fs::remove_file(&self.path);
    }
}

fn same(a: &str, b: &str) -> bool {
    a.len() == b.len() && a.bytes().zip(b.bytes()).fold(0u8, |acc, (x, y)| acc | (x ^ y)) == 0
}

fn line(stream: &TcpStream, wait: Duration) -> Option<Value> {
    stream.set_read_timeout(Some(wait)).ok()?;
    let mut text = String::new();
    BufReader::new(stream.take(LINE_MAX)).read_line(&mut text).ok()?;
    serde_json::from_str(&text).ok()
}

pub fn open(folder: &Path, answer: impl Fn(Value) -> Value + Send + Sync + 'static) -> std::io::Result<Door> {
    let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0))?;
    let key = token()?;
    let path = folder.join(FILE);
    write_private(&path, &json!({ "app": APP_ID, "port": listener.local_addr()?.port(), "key": key }).to_string())?;
    let answer = Arc::new(answer);
    thread::spawn(move || {
        for stream in listener.incoming().flatten() {
            let (answer, key) = (Arc::clone(&answer), key.clone());
            thread::spawn(move || {
                let Some(asked) = line(&stream, HELLO_WAIT) else { return };
                if !same(asked["key"].as_str().unwrap_or_default(), &key) {
                    return;
                }
                let reply = if asked["call"].is_null() { json!({ "app": APP_ID }) } else { answer(asked["call"].clone()) };
                let _ = (&stream).write_all(format!("{reply}\n").as_bytes());
            });
        }
    });
    Ok(Door { path })
}

pub enum Reach {
    Closed,
    Lost,
}

fn send(folder: &Path, call: Value, wait: Duration) -> Result<Value, Reach> {
    let kept: Value = fs::read_to_string(folder.join(FILE)).ok().and_then(|text| serde_json::from_str(&text).ok()).ok_or(Reach::Closed)?;
    let port = kept["port"].as_u64().and_then(|p| u16::try_from(p).ok()).ok_or(Reach::Closed)?;
    let mut stream = TcpStream::connect_timeout(&SocketAddr::from((Ipv4Addr::LOCALHOST, port)), CONNECT_WAIT).map_err(|_| Reach::Closed)?;
    let hello = json!({ "key": kept["key"], "call": call });
    stream.write_all(format!("{hello}\n").as_bytes()).map_err(|_| Reach::Closed)?;
    line(&stream, wait).ok_or(Reach::Lost)
}

pub fn window_open(folder: &Path) -> bool {
    send(folder, Value::Null, CONNECT_WAIT).is_ok_and(|reply| reply["app"] == APP_ID)
}

pub fn ask(folder: &Path, call: Value) -> Result<Value, Reach> {
    if !window_open(folder) {
        return Err(Reach::Closed);
    }
    send(folder, call, ANSWER_WAIT)
}
