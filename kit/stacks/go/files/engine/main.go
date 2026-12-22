package main

import (
	"context"
	"errors"
	"fmt"
	"io/fs"
	"log/slog"
	"net"
	"net/http"
	"os"
	"os/signal"
	"runtime"
	"strings"
	"syscall"
	"time"

	"formstarter-engine/internal/cli"
	"formstarter-engine/internal/command"
	"formstarter-engine/internal/config"
	"formstarter-engine/internal/guard"
	"formstarter-engine/internal/jsonx"
	"formstarter-engine/internal/lifecycle"
	"formstarter-engine/internal/mcp"
	"formstarter-engine/internal/server"
	"formstarter-engine/internal/terminal"
)

const (
	alreadyRunning = 2
	portTaken      = 3
	notWritable    = 4
)

const startFailed = "formstarter-start-error: "

func main() {
	config.Prepare(bundled())
	args := os.Args[1:]
	switch {
	case cli.Served(args):
		os.Exit(cli.Run(args, os.Stdin, os.Stdout, os.Stderr))
	case len(args) > 0 && args[0] == "--notices":
		fmt.Print(notices)
		return
	case len(args) > 0 && args[0] == "--selfcheck":
		os.Exit(selfcheck())
	}
	os.Exit(serve(args))
}

func selfcheck() int {
	said := map[string]any{"go": strings.TrimPrefix(runtime.Version(), "go"), "formstarter": config.Version, "commands": len(command.All()), "tools": len(mcp.Tools()), "terminal": terminal.Available()}
	code := 0
	if config.EngineFolder() == "" {
		said["window"], said["packs"] = "ok", "ok"
		if config.WindowFiles() == nil {
			said["window"], code = "missing: the window was not packed into the engine", 1
		}
		if config.SkillFiles() == nil {
			said["packs"], code = "missing: the skill packs were not packed into the engine", 1
		}
	}
	fmt.Println(jsonx.Text(said))
	return code
}

func switches(args []string) {
	valued := map[string]string{"--user-data-dir": "FORMSTARTER_DATA_DIR", "--port": "FORMSTARTER_PORT", "--log-level": "FORMSTARTER_LOG_LEVEL"}
	for i := 0; i < len(args); i++ {
		name, value, inline := strings.Cut(args[i], "=")
		if args[i] == "--portable" {
			_ = os.Setenv("FORMSTARTER_PORTABLE", "1")
			continue
		}
		variable, known := valued[name]
		if !known {
			continue
		}
		if !inline && i+1 < len(args) {
			i++
			value = args[i]
		}
		if value != "" {
			_ = os.Setenv(variable, value)
		}
	}
}

func cannotStart(code int, format string, a ...any) int {
	fmt.Fprintln(os.Stderr, startFailed+strings.Join(strings.Fields(fmt.Sprintf(format, a...)), " "))
	return code
}

func reason(err error) string {
	var at *fs.PathError
	if errors.As(err, &at) {
		return at.Err.Error()
	}
	return err.Error()
}

func listen(folder string) (net.Listener, bool, error) {
	host := config.ListenHost()
	port, err := config.Port()
	if err != nil {
		return nil, false, fmt.Errorf("%w. Set it to a free port, or unset it to let the engine choose.", err)
	}
	if port != 0 {
		listener, err := net.Listen("tcp", config.Address(host, port))
		if err != nil {
			return nil, false, fmt.Errorf("Port %d on %s is held by another program, perhaps another FormStarter. Close it, or set FORMSTARTER_PORT to a free port (0 lets the engine choose).", port, host)
		}
		return listener, false, nil
	}
	if kept := lifecycle.KeptPort(folder); kept != 0 {
		if listener, err := net.Listen("tcp", config.Address(host, kept)); err == nil {
			return listener, true, nil
		}
	}
	listener, err := net.Listen("tcp", config.Address(host, 0))
	return listener, true, err
}

func serve(args []string) int {
	switches(args)
	folder, from := config.DataFolder()
	cannotWrite := func(err error) int {
		return cannotStart(notWritable, "FormStarter cannot write its data folder %s (%s). Make the folder writable, or start FormStarter with --user-data-dir naming a folder you can write.", folder, reason(err))
	}
	if err := lifecycle.Writable(folder); err != nil {
		return cannotWrite(err)
	}
	log, file, err := lifecycle.StartLog(folder)
	if err != nil {
		return cannotWrite(err)
	}
	defer func() { _ = file.Close() }()
	slog.SetDefault(log)
	log.Info("engine started", "pid", os.Getpid(), "version", config.Version, "data folder", folder)
	if err := lifecycle.Claim(folder, log); err != nil {
		var running *lifecycle.Running
		if errors.As(err, &running) {
			log.Warn("not started", "reason", err)
			return cannotStart(alreadyRunning, "%v Close that copy first, or start this one with --user-data-dir naming another folder.", err)
		}
		return cannotWrite(err)
	}
	defer lifecycle.Release(folder)
	listener, keep, err := listen(folder)
	if err != nil {
		log.Error("not started", "reason", err)
		return cannotStart(portTaken, "%v", err)
	}
	port := listener.Addr().(*net.TCPAddr).Port
	engine := server.New(folder, from, log)
	engine.SetPort(port)
	if err := engine.Guard().WriteAgentKey(folder); err != nil {
		return cannotWrite(err)
	}
	defer engine.Guard().DropAgentKey(folder)

	leave, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	lifecycle.KeepGoingWithoutReader()
	lifecycle.WatchShell(stop)
	if key := engine.Guard().ShellKey(); key != "" {
		fmt.Println(guard.KeyLine + key)
	}
	if host := config.ListenHost(); !guard.Loopback(host) {
		fmt.Fprintf(os.Stderr, "[formstarter] warning: FORMSTARTER_HOST=%s makes the engine listen beyond this computer; it answers only requests whose Host is 127.0.0.1 or localhost\n", host)
	}
	web := &http.Server{Handler: engine.Handler(), ReadHeaderTimeout: 10 * time.Second, IdleTimeout: 2 * time.Minute, ErrorLog: slog.NewLogLogger(log.Handler(), slog.LevelWarn)}
	ended := make(chan error, 1)
	go func() { ended <- web.Serve(listener) }()
	if err := lifecycle.AnnouncePort(folder, port, keep); err != nil {
		log.Warn("the port file was not written", "reason", err)
	}
	log.Info("engine ready", "port", port, "took", time.Since(lifecycle.Started).Round(time.Millisecond))
	fmt.Printf("[formstarter] engine ready on http://127.0.0.1:%d\n", port)
	select {
	case err := <-ended:
		log.Error("the engine stopped", "reason", err)
		return 1
	case <-leave.Done():
	}
	engine.Close()
	last, done := context.WithTimeout(context.Background(), time.Second)
	defer done()
	if web.Shutdown(last) != nil {
		_ = web.Close()
	}
	log.Info("engine stopped", "port", port)
	return 0
}
