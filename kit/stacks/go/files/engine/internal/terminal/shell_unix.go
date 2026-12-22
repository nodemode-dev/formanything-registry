//go:build unix

package terminal

import "os"

func shellArgv() []string {
	shell := os.Getenv("SHELL")
	if shell == "" {
		shell = look("bash", "sh")
	}
	if shell == "" {
		shell = "/bin/sh"
	}
	return []string{shell, "-l"}
}
