package terminal

import "os"

func shellArgv() []string {
	if shell := os.Getenv("COMSPEC"); shell != "" {
		if _, err := os.Stat(shell); err == nil {
			return []string{shell}
		}
	}
	if shell := look("powershell.exe"); shell != "" {
		return []string{shell, "-NoLogo"}
	}
	return []string{"cmd.exe"}
}
