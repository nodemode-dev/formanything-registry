//go:build unix && !linux && !darwin

package lifecycle

func zombie(pid int) bool { return false }

func born(pid int) float64 { return 0 }
