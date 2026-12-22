use std::collections::HashMap;
use std::io::{BufRead, BufReader, Read, Write};
use std::net::TcpStream;

use serde_json::{json, Map, Value};

const HEADERS_MAX: usize = 64 * 1024;
pub const BODY_MAX: usize = 8 * 1024 * 1024;

pub struct Request {
    pub method: String,
    pub path: String,
    pub query: String,
    pub headers: HashMap<String, String>,
    pub body: Vec<u8>,
}

pub struct Reply {
    pub status: u16,
    pub headers: Vec<(&'static str, String)>,
    pub body: Vec<u8>,
}

#[derive(Debug)]
pub struct Fail(pub u16, pub String);

pub type Answer = Result<Value, Fail>;

pub fn reason(status: u16) -> &'static str {
    match status {
        101 => "Switching Protocols",
        200 => "OK",
        202 => "Accepted",
        204 => "No Content",
        400 => "Bad Request",
        401 => "Unauthorized",
        403 => "Forbidden",
        404 => "Not Found",
        405 => "Method Not Allowed",
        409 => "Conflict",
        413 => "Payload Too Large",
        422 => "Unprocessable Entity",
        424 => "Failed Dependency",
        429 => "Too Many Requests",
        503 => "Service Unavailable",
        _ => "Internal Server Error",
    }
}

impl Reply {
    pub fn empty(status: u16) -> Reply {
        Reply { status, headers: Vec::new(), body: Vec::new() }
    }

    pub fn json(status: u16, value: &Value) -> Reply {
        Reply { status, headers: vec![("Content-Type", "application/json".into())], body: value.to_string().into_bytes() }
    }

    pub fn detail(status: u16, sentence: &str) -> Reply {
        Reply::json(status, &json!({ "detail": sentence }))
    }

    pub fn from(answer: Answer) -> Reply {
        match answer {
            Ok(value) => Reply::json(200, &value),
            Err(Fail(status, sentence)) => Reply::detail(status, &sentence),
        }
    }

    pub fn with(mut self, name: &'static str, value: impl Into<String>) -> Reply {
        self.headers.push((name, value.into()));
        self
    }

    pub fn send(&self, mut stream: &TcpStream, keep: bool, with_body: bool) -> std::io::Result<()> {
        let mut head = format!("HTTP/1.1 {} {}\r\nContent-Length: {}\r\nConnection: {}\r\n", self.status, reason(self.status), self.body.len(), if keep { "keep-alive" } else { "close" });
        for (name, value) in &self.headers {
            head.push_str(&format!("{name}: {}\r\n", value.replace(['\r', '\n'], " ")));
        }
        head.push_str("\r\n");
        let mut whole = head.into_bytes();
        if with_body {
            whole.extend_from_slice(&self.body);
        }
        stream.write_all(&whole)?;
        stream.flush()
    }
}

fn line(reader: &mut BufReader<TcpStream>, used: &mut usize) -> Result<Option<String>, u16> {
    let mut raw = Vec::new();
    let left = (HEADERS_MAX - *used) as u64 + 1;
    let n = reader.by_ref().take(left).read_until(b'\n', &mut raw).map_err(|_| 0u16)?;
    *used += n;
    if n == 0 {
        return Ok(None);
    }
    if *used > HEADERS_MAX || raw.last() != Some(&b'\n') {
        return Err(400);
    }
    let text = String::from_utf8(raw).map_err(|_| 400u16)?;
    Ok(Some(text.trim_end_matches(['\r', '\n']).to_string()))
}

fn chunks(reader: &mut BufReader<TcpStream>) -> Result<Vec<u8>, u16> {
    let mut body = Vec::new();
    let mut used = 0;
    loop {
        let size = line(reader, &mut used)?.ok_or(400u16)?;
        let size = usize::from_str_radix(size.split(';').next().unwrap_or_default().trim(), 16).map_err(|_| 400u16)?;
        if size == 0 {
            while line(reader, &mut used)?.is_some_and(|l| !l.is_empty()) {}
            return Ok(body);
        }
        if body.len().checked_add(size).is_none_or(|total| total > BODY_MAX) {
            return Err(413);
        }
        let at = body.len();
        body.resize(at + size, 0);
        reader.read_exact(&mut body[at..]).map_err(|_| 400u16)?;
        line(reader, &mut used)?;
        used = 0;
    }
}

pub fn read(reader: &mut BufReader<TcpStream>) -> Result<Option<Request>, u16> {
    let mut used = 0;
    let Some(first) = line(reader, &mut used)? else { return Ok(None) };
    let mut words = first.split(' ');
    let (Some(method), Some(target), Some(version)) = (words.next(), words.next(), words.next()) else { return Err(400) };
    if !version.starts_with("HTTP/1.") || !target.starts_with('/') {
        return Err(400);
    }
    let (path, query) = target.split_once('?').unwrap_or((target, ""));
    let mut headers: HashMap<String, String> = HashMap::new();
    loop {
        let text = line(reader, &mut used)?.ok_or(400u16)?;
        if text.is_empty() {
            break;
        }
        let (name, value) = text.split_once(':').ok_or(400u16)?;
        let name = name.to_ascii_lowercase();
        if matches!(name.as_str(), "host" | "content-length" | "origin" | "transfer-encoding") && headers.contains_key(&name) {
            return Err(400);
        }
        headers.insert(name, value.trim().to_string());
    }
    let mut request = Request { method: method.to_string(), path: decode(path).ok_or(400u16)?, query: query.to_string(), headers, body: Vec::new() };
    if let Some(coding) = request.headers.get("transfer-encoding") {
        if !coding.eq_ignore_ascii_case("chunked") || request.headers.contains_key("content-length") {
            return Err(400);
        }
        request.body = chunks(reader)?;
    } else if let Some(length) = request.headers.get("content-length") {
        let length: usize = length.parse().map_err(|_| 400u16)?;
        if length > BODY_MAX {
            return Err(413);
        }
        request.body = vec![0; length];
        reader.read_exact(&mut request.body).map_err(|_| 400u16)?;
    }
    Ok(Some(request))
}

pub fn decode(text: &str) -> Option<String> {
    let mut out = Vec::with_capacity(text.len());
    let mut bytes = text.bytes();
    while let Some(b) = bytes.next() {
        if b != b'%' {
            out.push(b);
            continue;
        }
        let pair = [bytes.next()?, bytes.next()?];
        out.push(u8::from_str_radix(std::str::from_utf8(&pair).ok()?, 16).ok()?);
    }
    String::from_utf8(out).ok()
}

impl Request {
    pub fn header(&self, name: &str) -> &str {
        self.headers.get(name).map(String::as_str).unwrap_or_default()
    }

    pub fn param(&self, name: &str) -> Option<String> {
        self.query.split('&').filter_map(|kv| kv.split_once('=')).find(|(k, _)| *k == name).and_then(|(_, v)| decode(&v.replace('+', " ")))
    }

    pub fn flag(&self, name: &str) -> bool {
        self.param(name).is_some_and(|v| matches!(v.to_ascii_lowercase().as_str(), "1" | "true" | "yes" | "on"))
    }

    pub fn fields(&self) -> Result<Fields, Fail> {
        if self.body.is_empty() {
            return Ok(Fields(Map::new()));
        }
        match serde_json::from_slice(&self.body) {
            Ok(Value::Object(map)) => Ok(Fields(map)),
            Ok(Value::Null) => Ok(Fields(Map::new())),
            _ => Err(Fail(422, "The request body is a JSON object.".into())),
        }
    }
}

pub struct Fields(pub Map<String, Value>);

impl Fields {
    pub fn text(&self, name: &str, longest: usize) -> Result<Option<String>, Fail> {
        match self.0.get(name) {
            None | Some(Value::Null) => Ok(None),
            Some(Value::String(text)) if text.chars().count() <= longest => Ok(Some(text.clone())),
            Some(Value::String(_)) => Err(Fail(422, format!("{name} is at most {longest} characters."))),
            Some(_) => Err(Fail(422, format!("{name} is a text."))),
        }
    }

    pub fn needed(&self, name: &str, longest: usize) -> Result<String, Fail> {
        self.text(name, longest)?.filter(|t| !t.is_empty()).ok_or_else(|| Fail(422, format!("{name} is needed.")))
    }

    pub fn number(&self, name: &str, missing: u64, range: std::ops::RangeInclusive<u64>) -> Result<u64, Fail> {
        match self.0.get(name) {
            None => Ok(missing),
            Some(value) => value.as_u64().filter(|n| range.contains(n)).ok_or_else(|| Fail(422, format!("{name} is a whole number from {} to {}.", range.start(), range.end()))),
        }
    }

    pub fn yes(&self, name: &str) -> Result<Option<bool>, Fail> {
        match self.0.get(name) {
            None => Ok(None),
            Some(Value::Bool(value)) => Ok(Some(*value)),
            Some(_) => Err(Fail(422, format!("{name} is true or false."))),
        }
    }
}
