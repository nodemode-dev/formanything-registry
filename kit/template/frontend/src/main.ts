import './ui/boot-scale';
import { startApp } from './app';
import './ui/themes';
import './ui/interface-size';
import './ui/prefs';
import './ui/desktop-entry';
import './ui/topbar';
import './ui/menubar';
import './ui/home';
import './ui/notes-view';
import './ui/commands-page';
import './ui/help';
import './ui/status';
import './dock-adapter';
import { claimKey } from './io/api';

void claimKey().finally(startApp);
