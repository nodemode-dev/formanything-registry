package lifecycle

import (
	"errors"
	"os"
	"os/exec"
	"strconv"
	"syscall"

	"golang.org/x/sys/windows"
)

func Quiet(cmd *exec.Cmd) {
	cmd.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: windows.CREATE_NO_WINDOW}
}

func AskToStop(p *os.Process) { stopProcess(p.Pid, true) }

func KeepGoingWithoutReader() {}

func alive(pid int) bool {
	if pid <= 0 {
		return false
	}
	handle, err := windows.OpenProcess(windows.SYNCHRONIZE, false, uint32(pid))
	if err != nil {
		return errors.Is(err, windows.ERROR_ACCESS_DENIED)
	}
	defer func() { _ = windows.CloseHandle(handle) }()
	state, err := windows.WaitForSingleObject(handle, 0)
	return err == nil && state == uint32(windows.WAIT_TIMEOUT)
}

func born(pid int) float64 {
	if pid <= 0 {
		return 0
	}
	handle, err := windows.OpenProcess(windows.PROCESS_QUERY_LIMITED_INFORMATION, false, uint32(pid))
	if err != nil {
		return 0
	}
	defer func() { _ = windows.CloseHandle(handle) }()
	var made, gone, kernel, user windows.Filetime
	if windows.GetProcessTimes(handle, &made, &gone, &kernel, &user) != nil {
		return 0
	}
	return float64(made.Nanoseconds()) / 1e9
}

func stopProcess(pid int, _ bool) {
	cmd := exec.Command("taskkill", "/PID", strconv.Itoa(pid), "/T", "/F")
	Quiet(cmd)
	_ = cmd.Run()
}

func WatchShell(leave func()) {
	shell := ShellPID()
	if shell == 0 {
		return
	}
	handle, err := windows.OpenProcess(windows.SYNCHRONIZE, false, uint32(shell))
	if errors.Is(err, windows.ERROR_ACCESS_DENIED) {
		return
	}
	go func() {
		if err == nil {
			_, _ = windows.WaitForSingleObject(handle, windows.INFINITE)
		}
		leave()
	}()
}
