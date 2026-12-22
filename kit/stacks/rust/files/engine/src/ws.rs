use std::io::{BufReader, Read, Write};
use std::net::{Shutdown, TcpStream};
use std::sync::{Arc, Mutex, PoisonError};

use base64::engine::general_purpose::STANDARD;
use base64::Engine as _;
use sha1::{Digest, Sha1};

use crate::http::Request;

const GUID: &str = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";
const MESSAGE_MAX: usize = 4 * 1024 * 1024;
const TEXT: u8 = 1;
const BINARY: u8 = 2;
const CLOSE: u8 = 8;
const PING: u8 = 9;
const PONG: u8 = 10;

#[derive(Clone)]
pub struct Sender(Arc<Mutex<TcpStream>>);

pub struct Receiver {
    reader: BufReader<TcpStream>,
    sender: Sender,
}

pub fn wanted(request: &Request) -> bool {
    request.method == "GET" && request.header("upgrade").eq_ignore_ascii_case("websocket")
}

pub fn accept(request: &Request, reader: BufReader<TcpStream>) -> std::io::Result<(Sender, Receiver)> {
    let mut stream = reader.get_ref().try_clone()?;
    let answer = STANDARD.encode(Sha1::digest(format!("{}{GUID}", request.header("sec-websocket-key"))));
    stream.write_all(format!("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: {answer}\r\n\r\n").as_bytes())?;
    stream.set_read_timeout(None)?;
    let sender = Sender(Arc::new(Mutex::new(stream)));
    Ok((sender.clone(), Receiver { reader, sender }))
}

impl Sender {
    fn frame(&self, kind: u8, body: &[u8]) -> bool {
        let mut out = Vec::with_capacity(body.len() + 10);
        out.push(0x80 | kind);
        match body.len() {
            n if n < 126 => out.push(n as u8),
            n if n <= 0xffff => {
                out.push(126);
                out.extend_from_slice(&(n as u16).to_be_bytes());
            }
            n => {
                out.push(127);
                out.extend_from_slice(&(n as u64).to_be_bytes());
            }
        }
        out.extend_from_slice(body);
        self.0.lock().unwrap_or_else(PoisonError::into_inner).write_all(&out).is_ok()
    }

    pub fn text(&self, text: &str) -> bool {
        self.frame(TEXT, text.as_bytes())
    }

    pub fn binary(&self, text: &str) -> bool {
        self.frame(BINARY, text.as_bytes())
    }

    pub fn close(&self) {
        self.frame(CLOSE, &1000u16.to_be_bytes());
        let _ = self.0.lock().unwrap_or_else(PoisonError::into_inner).shutdown(Shutdown::Both);
    }
}

impl Receiver {
    fn frame(&mut self) -> Option<(bool, u8, Vec<u8>)> {
        let mut head = [0u8; 2];
        self.reader.read_exact(&mut head).ok()?;
        if head[0] & 0x70 != 0 || head[1] & 0x80 == 0 {
            return None;
        }
        let length = match head[1] & 0x7f {
            126 => {
                let mut raw = [0u8; 2];
                self.reader.read_exact(&mut raw).ok()?;
                u64::from(u16::from_be_bytes(raw))
            }
            127 => {
                let mut raw = [0u8; 8];
                self.reader.read_exact(&mut raw).ok()?;
                u64::from_be_bytes(raw)
            }
            n => u64::from(n),
        };
        if length > MESSAGE_MAX as u64 {
            return None;
        }
        let mut mask = [0u8; 4];
        self.reader.read_exact(&mut mask).ok()?;
        let mut body = vec![0u8; length as usize];
        self.reader.read_exact(&mut body).ok()?;
        body.iter_mut().enumerate().for_each(|(i, b)| *b ^= mask[i % 4]);
        Some((head[0] & 0x80 != 0, head[0] & 0x0f, body))
    }

    pub fn message(&mut self) -> Option<String> {
        let mut whole: Vec<u8> = Vec::new();
        let mut open = false;
        loop {
            let (last, kind, body) = self.frame()?;
            match kind {
                PING => {
                    self.sender.frame(PONG, &body);
                    continue;
                }
                PONG => continue,
                CLOSE => {
                    self.sender.close();
                    return None;
                }
                TEXT | BINARY if !open => open = true,
                0 if open => {}
                _ => return None,
            }
            if whole.len() + body.len() > MESSAGE_MAX {
                return None;
            }
            whole.extend_from_slice(&body);
            if last {
                return String::from_utf8(whole).ok();
            }
        }
    }
}
