use crate::registry::Command;

mod notes;

pub const MODULES: &[&[Command]] = &[notes::COMMANDS];
