use std::sync::mpsc::{sync_channel, Receiver, SyncSender};
use std::sync::{Mutex, PoisonError};

use serde_json::Value;

const CLIENTS_MAX: usize = 32;
const QUEUE: usize = 1000;

#[derive(Default)]
pub struct Hub {
    clients: Mutex<Vec<SyncSender<String>>>,
}

impl Hub {
    pub fn join(&self, first: impl FnOnce() -> Value) -> Option<Receiver<String>> {
        let mut clients = self.clients.lock().unwrap_or_else(PoisonError::into_inner);
        clients.retain(|c| c.try_send(String::new()).is_ok());
        if clients.len() >= CLIENTS_MAX {
            return None;
        }
        let (tx, rx) = sync_channel(QUEUE);
        let _ = tx.try_send(first().to_string());
        clients.push(tx);
        Some(rx)
    }

    pub fn publish(&self, message: &Value) {
        let text = message.to_string();
        self.clients.lock().unwrap_or_else(PoisonError::into_inner).retain(|c| c.try_send(text.clone()).is_ok());
    }

    pub fn close(&self) {
        self.clients.lock().unwrap_or_else(PoisonError::into_inner).clear();
    }
}
