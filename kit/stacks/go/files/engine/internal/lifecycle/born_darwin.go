package lifecycle

import "golang.org/x/sys/unix"

const zombieState = 5

func zombie(pid int) bool {
	found, err := unix.SysctlKinfoProc("kern.proc.pid", pid)
	return err == nil && found.Proc.P_stat == zombieState
}

func born(pid int) float64 {
	if pid <= 0 {
		return 0
	}
	found, err := unix.SysctlKinfoProc("kern.proc.pid", pid)
	if err != nil {
		return 0
	}
	return float64(found.Proc.P_starttime.Sec) + float64(found.Proc.P_starttime.Usec)/1e6
}
