//go:build unix

package lifecycle

import (
	"errors"
	"os"
	"os/exec"
	"os/signal"
	"syscall"
	"time"
)

func Quiet(cmd *exec.Cmd) {}

func AskToStop(p *os.Process) { _ = p.Signal(syscall.SIGTERM) }

func KeepGoingWithoutReader() { signal.Ignore(syscall.SIGPIPE) }

func alive(pid int) bool {
	if pid <= 0 {
		return false
	}
	err := syscall.Kill(pid, 0)
	if errors.Is(err, syscall.EPERM) {
		return true
	}
	return err == nil && !zombie(pid)
}

func stopProcess(pid int, hard bool) {
	sig := syscall.SIGTERM
	if hard {
		sig = syscall.SIGKILL
	}
	_ = syscall.Kill(pid, sig)
}

func WatchShell(leave func()) {
	shell, parent := ShellPID(), os.Getppid()
	if shell == 0 && parent <= 1 {
		return
	}
	go func() {
		for shell > 0 && alive(shell) || shell == 0 && os.Getppid() == parent {
			time.Sleep(2 * time.Second)
		}
		leave()
	}()
}
