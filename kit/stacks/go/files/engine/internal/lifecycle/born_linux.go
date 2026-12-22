package lifecycle

import (
	"os"
	"strconv"
	"strings"
)

const ticksPerSecond = 100

func statOf(pid int) []string {
	raw, err := os.ReadFile("/proc/" + strconv.Itoa(pid) + "/stat")
	if err != nil {
		return nil
	}
	text := string(raw)
	return strings.Fields(text[strings.LastIndex(text, ")")+1:])
}

func zombie(pid int) bool {
	fields := statOf(pid)
	return len(fields) > 0 && fields[0] == "Z"
}

func born(pid int) float64 {
	fields := statOf(pid)
	if pid <= 0 || len(fields) < 20 {
		return 0
	}
	ticks, err := strconv.ParseFloat(fields[19], 64)
	if err != nil {
		return 0
	}
	raw, err := os.ReadFile("/proc/stat")
	if err != nil {
		return 0
	}
	for _, line := range strings.Split(string(raw), "\n") {
		if rest, ok := strings.CutPrefix(line, "btime "); ok {
			boot, err := strconv.ParseFloat(strings.TrimSpace(rest), 64)
			if err != nil {
				return 0
			}
			return boot + ticks/ticksPerSecond
		}
	}
	return 0
}
